# ABOUTME: In-Fusion integration test for STLOrientExport: builds the test part, exports it with the add-in code,
# ABOUTME: reads the saved files back, checks where the add-in puts its button, and logs PASS/FAIL lines.
import contextlib
import importlib
import json
import os
import shutil
import sys
import traceback

import adsk.core
import adsk.fusion

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
import support  # noqa: E402
importlib.reload(support)
from support import check, close, mesh_reading, triangles_in  # noqa: E402

TAG = 'STLOrientExportIntegrationTest'
EXTENSIONS = ('.stl', '.3mf')
HIGH = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
MEDIUM = adsk.fusion.MeshRefinementSettings.MeshRefinementMedium
LOW = adsk.fusion.MeshRefinementSettings.MeshRefinementLow


def saved(export, face, whole_component, name, refinement=HIGH):
    """The bytes the add-in saves for this face, as a file called name in the output folder."""
    path = support.output_path(TAG, name)
    export.export_face_down(face, whole_component, os.path.splitext(name)[1], refinement, path)
    with open(path, 'rb') as file:
        return file.read()


def names_and_colours(data):
    return [(solid.name, solid.colour) for solid in mesh_reading.solids_in_3mf(data)]


def base_underside(bracket):
    return support.flat_face_at(bracket.base, (5, -35, 0))


def foot_side(bracket):
    """A side of the body in Foot, a component inside Bracket, picked through second."""
    foot = bracket.component.occurrences.item(0).createForAssemblyContext(bracket.second)
    return support.flat_face_at(foot.component.bRepBodies.item(0), (2, 0, 2)).createForAssemblyContext(foot)


def points_down(face):
    """Whether face already points down in its component's own coordinates."""
    own_face = face.nativeObject
    _, normal = own_face.evaluator.getNormalAtPoint(own_face.pointOnFace)
    return normal.z < -0.999


def linked_face(design):
    """The largest flat face, not pointing down yet, on a visible part that design links to, or None."""
    for occurrence in design.rootComponent.allOccurrences:
        if occurrence.component.parentDesign == design:
            continue
        faces = [face for body in occurrence.bRepBodies if body.isSolid and body.isVisible for face in body.faces
                 if adsk.core.Plane.cast(face.geometry) and not points_down(face)]
        if faces:
            return max(faces, key=lambda face: face.area)
    return None


def check_faces_lie_down(export, bracket, design_label):
    for name, expected in support.BLOCK_FACES.items():
        for extension in EXTENSIONS:
            file_name = '{}, {}{}'.format(name, design_label, extension)
            data = saved(export, bracket.face(name, bracket.second), False, file_name)
            triangles = triangles_in(data, extension)
            area, volume = mesh_reading.resting_area(triangles), mesh_reading.volume(triangles)
            lowest = mesh_reading.extents(triangles)[2][0]
            check(close(area, expected.area, expected.area / 1000) and close(lowest, -expected.below_body, 0.001)
                  and close(volume, support.BLOCK_VOLUME, support.BLOCK_VOLUME / 1000),
                  '{}: {:.3f} mm2 rest on Z=0 (expected {}), lowest Z {:.4f} mm (expected -{}), {:.2f} mm3'.format(
                      file_name, area, expected.area, lowest, expected.below_body, volume))


def check_depths(export, bracket):
    for name, expected in support.BLOCK_FACES.items():
        face = bracket.face(name, bracket.second)
        depths = (export.depth_below(face, False), export.depth_below(face, True))
        check(close(depths, (expected.below_body, expected.below_component), 0.01),
              'below {}: {:.3f} mm of Block (expected {}), {:.3f} mm of Bracket (expected {})'.format(
                  name, depths[0], expected.below_body, depths[1], expected.below_component))
    depth = export.depth_below(base_underside(bracket), True)
    check(close(depth, 3, 0.01), 'below the top-level body: {:.3f} mm of the whole design (expected 3)'.format(depth))


def check_component_inside_another(export, bracket):
    side = foot_side(bracket)
    for whole_component, name in ((False, 'Foot, this body.stl'), (True, 'Foot, whole component.stl')):
        triangles = triangles_in(saved(export, side, whole_component, name), '.stl')
        area, volume = mesh_reading.resting_area(triangles), mesh_reading.volume(triangles)
        lowest = mesh_reading.extents(triangles)[2][0]
        check(close(area, 25, 0.025) and close(lowest, 0, 0.001) and close(volume, 125, 0.125),
              '{}: {:.3f} mm2 rest on Z=0 (expected 25), lowest Z {:.4f} mm (expected 0), {:.2f} mm3 (expected 125)'.format(
                  name, area, lowest, volume))


def check_linked_part(export, design):
    """A part that the design open before the test links to. A script can't make one without saving designs."""
    face = linked_face(design) if design else None
    if face is None:
        check(False, 'no linked part found: open a saved design that shows a linked component, then run this test again')
        return
    document, body, component = design.parentDocument, face.body, face.body.parentComponent
    was_modified = document.isModified
    for whole_component, part in ((False, 'this body'), (True, 'whole component')):
        depth = export.depth_below(face, whole_component)
        for extension in EXTENSIONS:
            file_name = 'linked part, {}{}'.format(part, extension)
            triangles = triangles_in(saved(export, face, whole_component, file_name), extension)
            area, lowest = mesh_reading.resting_area(triangles), mesh_reading.extents(triangles)[2][0]
            # The triangles cut across curved edges, and stop short of a curved underside.
            check(area >= 0.99 * 100 * face.area and close(lowest, -depth, 0.5),
                  '{}, {!r}: {:.2f} mm2 rest on Z=0 (the face has {:.2f}), lowest Z {:.3f} mm (expected about -{:.3f})'.format(
                      file_name, body.name, area, 100 * face.area, lowest, depth))
            if not whole_component:
                volume, expected = mesh_reading.volume(triangles), 1000 * body.volume
                check(close(volume, expected, expected / 50), '{}, {!r}: {:.1f} mm3 (the body has {:.1f})'.format(
                    file_name, body.name, volume, expected))
    own_design = component.parentDesign
    expected = own_design.parentDocument.dataFile.name if component == own_design.rootComponent else component.name
    name = export.suggested_file_name(face, True, '.stl')
    check(name == expected + '.stl', 'suggested name for the linked component {!r} (its name is {!r})'.format(name, expected))
    check(document.isModified == was_modified, 'unsaved changes in the open design: {} before, {} after'.format(
        was_modified, document.isModified))


def check_every_copy_gives_the_same_file(export, bracket):
    first, second = (triangles_in(saved(export, bracket.face('slope', occurrence), False, name), '.stl')
                     for occurrence, name in ((bracket.first, 'through first.stl'), (bracket.second, 'through second.stl')))
    check(close(first, second, 0.0001), 'first and second give the same {} triangles'.format(len(first)))


def check_whole_component(export, design, bracket):
    slope = bracket.face('slope', bracket.second)
    as_modelled = support.export_with_fusion(design, bracket.component, support.output_path(TAG, 'as modelled.3mf'))
    data = saved(export, slope, True, 'whole component.3mf')
    bodies, triangles = names_and_colours(data), triangles_in(data, '.3mf')
    check(bodies == names_and_colours(as_modelled) and len(bodies) == 3 and len({colour for _, colour in bodies}) > 1,
          'the bodies of Bracket keep the names and colours Fusion gives them: {}'.format(bodies))
    area, volume = mesh_reading.resting_area(triangles), mesh_reading.volume(triangles)
    check(close(volume, support.BRACKET_VOLUME, 5), 'Bracket without Hidden: {:.2f} mm3 (expected {})'.format(
        volume, support.BRACKET_VOLUME))
    expected = support.BLOCK_FACES['slope'].area
    check(close(area, expected, expected / 1000), 'Bracket on its slope: {:.3f} mm2 rest on Z=0 (expected {})'.format(
        area, expected))


def check_whole_design(export, bracket):
    triangles = triangles_in(saved(export, base_underside(bracket), True, 'whole design.stl'), '.stl')
    volume = mesh_reading.volume(triangles)
    check(close(volume, support.DESIGN_VOLUME, 11), 'the whole design: {:.2f} mm3 (expected {})'.format(
        volume, support.DESIGN_VOLUME))


def check_refinement(export, bracket):
    slope = bracket.face('slope', bracket.second)
    counts = [len(triangles_in(saved(export, slope, True, name + '.stl', refinement), '.stl'))
              for name, refinement in (('high', HIGH), ('medium', MEDIUM), ('low', LOW))]
    check(counts[0] > counts[1] > counts[2], 'High, Medium and Low give {} triangles'.format(counts))


def check_suggested_names(export, design, bracket):
    slope = bracket.face('slope', bracket.second)
    for face, whole_component, extension, expected in (
            (slope, False, '.stl', 'Block.stl'),
            (foot_side(bracket), False, '.stl', 'Foot.stl'),
            (slope, True, '.3mf', 'Bracket.3mf'),
            (base_underside(bracket), False, '.stl', design.parentDocument.name + '.stl')):
        name = export.suggested_file_name(face, whole_component, extension)
        check(name == expected, 'suggested name {!r} (expected {!r})'.format(name, expected))
    block = bracket.body('Block')
    block.name = 'M3 x 10/12'
    name = export.suggested_file_name(block.faces.item(0), False, '.stl')
    check(name == 'M3 x 10_12.stl', 'suggested name {!r} for a body called {!r}'.format(name, block.name))


def check_missing_folder_is_refused(export, messages, bracket):
    path = os.path.join(support.output_path(TAG, 'no such folder'), 'lid.stl')
    try:
        export.export_face_down(bracket.face('slope', bracket.second), False, '.stl', HIGH, path)
    except messages.ExportError as error:
        check(True, 'a folder that does not exist is refused: {}'.format(error))
    else:
        check(False, 'a folder that does not exist is refused')


def addin_with(**settings):
    """A copy of the add-in in the output folder, with these settings as its config.json."""
    folder = support.output_path(TAG, 'addin')
    shutil.copytree(support.ADDIN_DIR, folder, ignore=shutil.ignore_patterns('__pycache__'))
    with open(os.path.join(folder, 'config.json'), 'w') as file:
        json.dump(settings, file)
    return folder


def controls_on_solid_tab():
    return {panel.id: [control.id for control in panel.controls] for panel in support.solid_tab_panels()}


def addin_in(folder, button_id):
    """The add-in in folder, imported fresh and with another command id, so that a running copy keeps its button."""
    support.load_addin_package(folder)
    addin = support.addin_module('STLOrientExport')
    addin.command.CMD_ID = button_id
    return addin


@contextlib.contextmanager
def panel_with_another_button(panel_id):
    """The test's own panel, with another pinned button in it. Fusion always keeps one button pinned in a panel, so the
    test button can only be unpinned beside another one."""
    ui = adsk.core.Application.get().userInterface
    definition = ui.commandDefinitions.addButtonDefinition(panel_id + '_neighbor', 'Neighbor', '')
    tab = ui.workspaces.itemById('FusionSolidEnvironment').toolbarTabs.itemById('SolidTab')
    panel = tab.toolbarPanels.add(panel_id, 'TEST')
    neighbor = panel.controls.addCommand(definition)
    neighbor.isPromoted = True
    try:
        yield panel
    finally:
        neighbor.isPromoted = False  # It has no icon, so Fusion lets it be and forgets the panel's pins.
        support.let_fusion_take_note()
        neighbor.deleteMe()
        panel.deleteMe()
        definition.deleteMe()


def check_pin_is_kept(folder, button_id, panel_id):
    """Unpins the button as someone does by hand in the toolbar, pins it again, and looks for it after the next start
    each time."""
    with panel_with_another_button(panel_id) as panel:
        for pinned in (False, True, False):
            addin = addin_in(folder, button_id)
            addin.run({})
            panel.controls.itemById(button_id).isPromoted = pinned
            addin.stop({})
            addin = addin_in(folder, button_id)
            addin.run({})
            remembered = support.panels_remembering_pin(button_id)
            placed = panel.controls.itemById(button_id) is not None
            addin.stop({})
            check(placed and remembered == ([panel_id] if pinned else []),
                  '{} by hand, the button is in its panel ({}) and pinned in {} after the next start'.format(
                      'pinned' if pinned else 'unpinned', placed, remembered))


def check_where_the_button_goes():
    """Starts and stops the add-in itself."""
    button_id, own_panel = TAG + '_button', TAG + '_panel'
    own = addin_with(use_custom_panel=True, panel_id=own_panel, panel_name='TEST')
    for folder, expected, case in (
            (support.ADDIN_DIR, 'SelectPanel', 'as shipped'),
            (own, own_panel, 'with use_custom_panel on')):
        addin = addin_in(folder, button_id)
        before = controls_on_solid_tab()
        addin.run({})
        pinned, remembered = support.panels_pinning(button_id), support.panels_remembering_pin(button_id)
        addin.stop({})
        check(pinned == [expected], '{}, the button is pinned on the Solid tab in {} (expected {})'.format(
            case, pinned, expected))
        check(remembered == [expected], '{}, Fusion remembers the pin in {} (expected {})'.format(
            case, remembered, expected))
        check(controls_on_solid_tab() == before, '{}, stopping the add-in leaves the Solid tab as it was'.format(case))
    check_pin_is_kept(own, button_id, own_panel)


def design_state(design):
    """What an export must leave alone."""
    return ([body.revisionId for component in design.allComponents for body in component.bRepBodies],
            [occurrence.transform2.asArray() for occurrence in design.rootComponent.allOccurrences],
            design.timeline.count)


def run(context):
    app = adsk.core.Application.get()
    try:
        support.begin(TAG)
        support.load_addin_package()
        export, messages = support.addin_module('export'), support.addin_module('messages')
        support.attempt(check_linked_part, export, adsk.fusion.Design.cast(app.activeProduct))

        design = support.new_design(app)
        bracket = support.build_bracket(design)
        before = design_state(design)
        support.attempt(check_faces_lie_down, export, bracket, 'with history')
        support.attempt(check_depths, export, bracket)
        support.attempt(check_component_inside_another, export, bracket)
        support.attempt(check_every_copy_gives_the_same_file, export, bracket)
        support.attempt(check_whole_component, export, design, bracket)
        support.attempt(check_whole_design, export, bracket)
        support.attempt(check_refinement, export, bracket)
        support.attempt(check_missing_folder_is_refused, export, messages, bracket)
        check(design_state(design) == before, 'no body, placement or timeline entry changed')
        support.attempt(check_suggested_names, export, design, bracket)  # Renames a body, so it comes last.

        inches = support.new_design(app)
        inches.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.InchDistanceUnits
        support.attempt(check_faces_lie_down, export, support.build_bracket(inches), 'in inches')

        without_history = support.new_design(app)
        support.build_bracket(without_history)
        without_history.designType = adsk.fusion.DesignTypes.DirectDesignType
        support.attempt(check_faces_lie_down, export, support.Bracket(without_history), 'without history')

        support.attempt(check_where_the_button_goes)
    except Exception:
        check(False, 'test run raised:\n{}'.format(traceback.format_exc()))
    support.report(TAG)
