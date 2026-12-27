# ABOUTME: In-Fusion integration test for STLOrientExport: builds the test part, exports it with the
# ABOUTME: add-in code, reads the saved files back, and logs PASS/FAIL lines.
import importlib
import os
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
    foot = bracket.component.occurrences.item(0).createForAssemblyContext(bracket.second)
    for face, whole_component, extension, expected in (
            (slope, False, '.stl', 'Block.stl'),
            (foot.bRepBodies.item(0).faces.item(0), False, '.stl', 'Foot.stl'),
            (slope, True, '.3mf', 'Bracket.3mf'),
            (base_underside(bracket), False, '.stl', design.parentDocument.name + '.stl')):
        name = export.suggested_file_name(face, whole_component, extension)
        check(name == expected, 'suggested name {!r} (expected {!r})'.format(name, expected))


def check_missing_folder_is_refused(export, messages, bracket):
    path = os.path.join(support.output_path(TAG, 'no such folder'), 'lid.stl')
    try:
        export.export_face_down(bracket.face('slope', bracket.second), False, '.stl', HIGH, path)
    except messages.ExportError as error:
        check(True, 'a folder that does not exist is refused: {}'.format(error))
    else:
        check(False, 'a folder that does not exist is refused')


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

        design = support.new_design(app)
        bracket = support.build_bracket(design)
        before = design_state(design)
        support.attempt(check_faces_lie_down, export, bracket, 'with history')
        support.attempt(check_depths, export, bracket)
        support.attempt(check_every_copy_gives_the_same_file, export, bracket)
        support.attempt(check_whole_component, export, design, bracket)
        support.attempt(check_whole_design, export, bracket)
        support.attempt(check_refinement, export, bracket)
        support.attempt(check_suggested_names, export, design, bracket)
        support.attempt(check_missing_folder_is_refused, export, messages, bracket)
        check(design_state(design) == before, 'no body, placement or timeline entry changed')

        inches = support.new_design(app)
        inches.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.InchDistanceUnits
        support.attempt(check_faces_lie_down, export, support.build_bracket(inches), 'in inches')

        without_history = support.new_design(app)
        support.build_bracket(without_history)
        without_history.designType = adsk.fusion.DesignTypes.DirectDesignType
        support.attempt(check_faces_lie_down, export, support.Bracket(without_history), 'without history')
    except Exception:
        check(False, 'test run raised:\n{}'.format(traceback.format_exc()))
    support.report(TAG)
