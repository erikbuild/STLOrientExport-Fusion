# ABOUTME: End-to-end Fusion test for the running STLOrientExport add-in: finds its button, works the Export Face Down
# ABOUTME: dialog while a person answers its three Save dialogs, and checks the note, the saved files and one Undo.
import importlib
import os
import sys
import traceback

import adsk
import adsk.core
import adsk.fusion

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
import support  # noqa: E402
importlib.reload(support)
from support import check, close, mesh_reading  # noqa: E402

TAG = 'STLOrientExportCommandTest'
CMD_ID = 'erikbuild_STLOrientExport_exportFaceDown'
INSTRUCTIONS = ('Three Save dialogs will open in this folder:\n{}\n\n'
                'Press Save in the first two and Cancel in the third. If one opens anywhere else, press Cancel.')
BELOW_FACE = '{} mm of this part is below the face you picked, so it won\'t rest on that face.'

driver = support.DialogDriver(TAG, CMD_ID)
_settings_before = []


def note():
    """The text under the settings, or None while it is hidden."""
    text_box = driver.input('note')
    return text_box.text if text_box.isVisible else None


def faces_picked():
    return driver.input('bottom_face').selectionCount


def choose(input_id, name):
    for item in driver.input(input_id).listItems:
        if item.name == name:
            item.isSelected = True


def chosen_settings():
    return tuple(driver.input(input_id).selectedItem.name for input_id in ('include', 'format', 'refinement'))


def files_in(folder):
    return sorted(name for name in os.listdir(folder) if name != '.DS_Store')


def check_saved(path, below, own_export):
    """Checks that a saved part lies on slope, reaches as far below it as expected, and has as many
    triangles as Fusion's own export of it."""
    extension = os.path.splitext(path)[1]
    with open(path, 'rb') as file:
        triangles = support.triangles_in(file.read(), extension)
    area, expected = mesh_reading.resting_area(triangles), support.BLOCK_FACES['slope'].area
    lowest = mesh_reading.extents(triangles)[2][0]
    check(close(area, expected, expected / 1000) and close(lowest, -below, 0.001),
          '{} lies on its slope: {:.3f} mm2 rest on Z=0 (expected {}), lowest Z {:.4f} mm (expected -{})'.format(
              os.path.basename(path), area, expected, lowest, below))
    own_count = len(support.triangles_in(own_export, extension))
    check(len(triangles) == own_count, 'it has {} triangles, and Fusion\'s own export {}'.format(len(triangles), own_count))


def steps(design, bracket, surface, modules, folder):
    ui = adsk.core.Application.get().userInterface
    timeline = design.timeline.count
    slope = bracket.face('slope', bracket.second)
    below_slope = support.BLOCK_FACES['slope']
    block_stl = support.export_with_fusion(design, bracket.body('Block'), support.output_path(TAG, 'Block.stl'))
    low_3mf = support.export_with_fusion(design, bracket.component, support.output_path(TAG, 'Bracket.3mf'),
                                         adsk.fusion.MeshRefinementSettings.MeshRefinementLow)

    pinned = support.panels_pinning(CMD_ID)
    check(len(pinned) == 1, 'the button is pinned in one panel on the Solid tab: {}'.format(pinned))
    driver.open(surface.faces.item(0))
    check((yield lambda: driver.is_open), 'Export Face Down opens')
    yield support.pause(1)  # Fusion hands over an earlier selection after the dialog opens.
    check(faces_picked() == 0 and note() is None, 'a face of a surface body selected first isn\'t used: {} picked, '
                                                  'the note is {!r}'.format(faces_picked(), note()))
    driver.pick('bottom_face', bracket.face('underside', bracket.second))
    check((yield lambda: note() == BELOW_FACE.format('3.00')), 'with a recessed face picked, the note is {!r}'.format(note()))
    driver.pick('bottom_face', slope)
    yield support.pause(1)
    check(faces_picked() == 1 and note() is None, 'with nothing below the picked face, the note is {!r}'.format(note()))
    check(driver.press_ok(), 'Export pressed, then Save')
    yield CMD_ID
    check(files_in(folder) == ['Block.stl'], 'the folder holds {}'.format(files_in(folder)))
    support.attempt(check_saved, os.path.join(folder, 'Block.stl'), below_slope.below_body, block_stl)

    driver.open(slope)
    check((yield lambda: driver.is_open and faces_picked() == 1), 'the face selected before the dialog opens is used')
    yield support.pause(1)
    choose('include', 'Whole component')
    check((yield lambda: note() == BELOW_FACE.format('18.03')), 'with the whole component, the note is {!r}'.format(note()))
    choose('format', '3MF')
    choose('refinement', 'Low')
    check(driver.press_ok(), 'Export pressed, then Save')
    yield CMD_ID
    check(files_in(folder) == ['Block.stl', 'Bracket.3mf'], 'the folder holds {}'.format(files_in(folder)))
    support.attempt(check_saved, os.path.join(folder, 'Bracket.3mf'), below_slope.below_component, low_3mf)

    driver.open(slope)
    check((yield lambda: driver.is_open and faces_picked() == 1), 'the dialog opens a third time, with a face picked')
    check(chosen_settings() == ('Whole component', '3MF', 'Low'), 'it kept the last settings: {}'.format(chosen_settings()))
    choose('format', 'STL')
    check(driver.press_ok(), 'Export pressed, then Cancel')
    yield CMD_ID
    check(files_in(folder) == ['Block.stl', 'Bracket.3mf'], 'cancelling saves nothing: {}'.format(files_in(folder)))

    driver.open(slope)
    check((yield lambda: driver.is_open and faces_picked() == 1), 'the dialog opens a fourth time, with a face picked')
    check(chosen_settings() == ('Whole component', 'STL', 'Low'), 'cancelling kept the settings: {}'.format(chosen_settings()))
    choose('refinement', 'High')
    ui.commandDefinitions.itemById('Extrude').execute()
    reason = yield CMD_ID
    check(reason != adsk.core.CommandTerminationReason.CompletedTerminationReason,
          'starting Extrude ends it without exporting (reason {})'.format(reason))
    extruding = yield lambda: ui.activeCommand == 'Extrude'
    check(extruding, 'the running command is {}'.format(ui.activeCommand))
    if extruding:
        ui.terminateActiveCommand()
        yield 'Extrude'
    check(files_in(folder) == ['Block.stl', 'Bracket.3mf'], 'being interrupted saves nothing: {}'.format(files_in(folder)))
    refinements = [module.remembered['refinement'] for module in modules]
    check(set(refinements) == {'Low'}, 'being interrupted changes no settings: refinement {}'.format(refinements))

    check(design.timeline.count == timeline, 'exporting leaves the timeline at {} (now {})'.format(
        timeline, design.timeline.count))
    ui.commandDefinitions.itemById('UndoCommand').execute()
    yield 'UndoCommand'
    check(design.timeline.count == timeline - 1, 'one Undo takes back the last modelling step, so exporting left nothing '
                                                 'to undo ({} -> {})'.format(timeline, design.timeline.count))


def start_with_settings(modules, folder):
    """Gives the running add-in the settings of a fresh start, and folder to save in."""
    for module in modules:
        _settings_before.append((module, dict(module.remembered)))
        module.remembered.update(include='This body', format='STL', refinement='High', folder=folder)


def run(context):
    app = adsk.core.Application.get()
    try:
        support.begin(TAG)
        modules = support.loaded_modules('STLOrientExport', 'command.py')
        if app.userInterface.commandDefinitions.itemById(CMD_ID) is None or not modules:
            check(False, 'command definition {} not found: is the STLOrientExport add-in running?'.format(CMD_ID))
            support.report(TAG)
            return
        folder = support.output_path(TAG, 'saved')
        os.makedirs(folder)
        design = support.new_design(app)
        bracket = support.build_bracket(design)
        surface = support.sheet(design.rootComponent, 30, -35, 10)
        app.userInterface.messageBox(INSTRUCTIONS.format(folder), 'STLOrientExport end-to-end test')
        start_with_settings(modules, folder)
        driver.start(steps(design, bracket, surface, modules, folder))
    except Exception:
        check(False, 'test run raised:\n{}'.format(traceback.format_exc()))
        support.report(TAG)
        adsk.autoTerminate(True)


def stop(context):
    try:
        driver.stop()
        for module, settings in _settings_before:
            module.remembered.update(settings)
        _settings_before.clear()
    except Exception:
        support.log(TAG, 'stop raised:\n{}'.format(traceback.format_exc()))
