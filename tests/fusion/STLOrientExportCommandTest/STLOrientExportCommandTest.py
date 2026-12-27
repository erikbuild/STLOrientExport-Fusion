# ABOUTME: End-to-end Fusion test for the running STLOrientExport add-in: works the Export Face Down dialog
# ABOUTME: while a person answers its two Save dialogs, and checks the note, the saved files and one Undo.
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
INSTRUCTIONS = 'Two Save dialogs will open. Press Save in the first and Cancel in the second.'
SOLID_BODY_ONLY = 'Pick a flat face on a solid body.'
BELOW_FACE = '3.00 mm of this part is below the face you picked, so it won\'t rest on that face.'

driver = support.DialogDriver(TAG, CMD_ID)
_settings_before = []


def note():
    """The text under the settings, or None while it is hidden."""
    text_box = driver.input('note')
    return text_box.text if text_box.isVisible else None


def choose(input_id, name):
    for item in driver.input(input_id).listItems:
        if item.name == name:
            item.isSelected = True


def chosen_settings():
    return tuple(driver.input(input_id).selectedItem.name for input_id in ('include', 'format', 'refinement'))


def files_in(folder):
    return sorted(name for name in os.listdir(folder) if name != '.DS_Store')


def check_saved_on_slope(path):
    with open(path, 'rb') as file:
        triangles = support.triangles_in(file.read(), '.stl')
    area, expected = mesh_reading.resting_area(triangles), support.BLOCK_FACES['slope'].area
    lowest = mesh_reading.extents(triangles)[2][0]
    check(close(area, expected, expected / 1000) and close(lowest, 0, 0.001),
          'the saved part lies on its slope: {:.3f} mm2 rest on Z=0 (expected {}), lowest Z {:.4f} mm'.format(
              area, expected, lowest))


def steps(design, bracket, surface, folder):
    commands = adsk.core.Application.get().userInterface.commandDefinitions
    timeline = design.timeline.count
    slope = bracket.face('slope', bracket.second)

    driver.open(surface.faces.item(0))
    check((yield lambda: driver.is_open), 'Export Face Down opens')
    check((yield lambda: note() == SOLID_BODY_ONLY), 'with a surface body selected first, the note is {!r}'.format(note()))
    driver.pick('bottom_face', bracket.face('underside', bracket.second))
    check((yield lambda: note() == BELOW_FACE), 'with a recessed face picked, the note is {!r}'.format(note()))
    driver.pick('bottom_face', slope)
    check((yield lambda: note() is None), 'with nothing below the picked face, the note is {!r}'.format(note()))
    check(driver.press_ok(), 'Export pressed, then Save')
    yield CMD_ID
    check(files_in(folder) == ['Block.stl'], 'the folder holds {}'.format(files_in(folder)))
    check_saved_on_slope(os.path.join(folder, 'Block.stl'))

    driver.open(slope)
    check((yield lambda: driver.is_open and driver.input('bottom_face').selectionCount == 1),
          'the face selected before the dialog opens is used')
    choose('include', 'Whole component')
    choose('format', '3MF')
    check(driver.press_ok(), 'Export pressed, then Cancel')
    yield CMD_ID
    check(files_in(folder) == ['Block.stl'], 'cancelling saves nothing: {}'.format(files_in(folder)))

    driver.open(slope)
    check((yield lambda: driver.is_open), 'the dialog opens a third time')
    check(chosen_settings() == ('Whole component', '3MF', 'High'), 'it remembers the settings: {}'.format(chosen_settings()))
    commands.itemById('SelectCommand').execute()
    reason = yield CMD_ID
    check(reason == adsk.core.CommandTerminationReason.PreEmptedTerminationReason,
          'another command interrupts it (reason {})'.format(reason))
    check(files_in(folder) == ['Block.stl'], 'being interrupted saves nothing: {}'.format(files_in(folder)))

    check(design.timeline.count == timeline, 'exporting leaves the timeline at {} (now {})'.format(
        timeline, design.timeline.count))
    commands.itemById('UndoCommand').execute()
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
        app.userInterface.messageBox(INSTRUCTIONS, 'STLOrientExport end-to-end test')
        start_with_settings(modules, folder)
        driver.start(steps(design, bracket, surface, folder))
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
