# ABOUTME: One-shot Fusion script that checks how Fusion exports bodies and components and how a script can
# ABOUTME: work a dialog, logging one FINDING line per answer. Saves the test part as the unit tests' fixtures.
import importlib
import itertools
import os
import sys
import time
import traceback

import adsk
import adsk.core
import adsk.fusion

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
import support  # noqa: E402
importlib.reload(support)

TAG = 'STLOrientExportSpike'
CMD_ID = 'STLOrientExportSpikeDialog'
EXTENSIONS = ('.stl', '.3mf')

driver = support.DialogDriver(TAG, CMD_ID)
dialog_events = []
_handlers = []


def names(design, bracket):
    foot = bracket.component.occurrences.item(0).component
    return 'names: top-level body {!r}, Foot\'s body {!r}, root component {!r}, document {!r}, isSaved {}'.format(
        bracket.base.name, foot.bRepBodies.item(0).name, design.rootComponent.name,
        design.parentDocument.name, design.parentDocument.isSaved)


def visibility(bracket):
    hidden = bracket.body('Hidden')
    return 'Hidden is visible: itself {}, through first {}, through second {}'.format(
        hidden.isVisible, *(hidden.createForAssemblyContext(occurrence).isVisible
                            for occurrence in (bracket.first, bracket.second)))


def export_findings(design, bracket, units):
    """Findings 1 to 3 with the design in these units."""
    block = bracket.body('Block')
    sources = [
        (1, 'Block itself', block),
        (1, 'Block through first', block.createForAssemblyContext(bracket.first)),
        (1, 'Block through second', block.createForAssemblyContext(bracket.second)),
        (2, 'the Bracket component', bracket.component),
        (2, 'the first occurrence', bracket.first),
        (2, 'the second occurrence', bracket.second),
        (2, 'the root component', design.rootComponent),
    ]
    for number, label, geometry in sources:
        for extension in EXTENSIONS:
            name = '{} ({}){}'.format(label, units, extension)
            support.finding(TAG, number, lambda: '{}: {}'.format(name, support.describe(
                support.export_with_fusion(design, geometry, support.output_path(TAG, name)), extension)))


def save_fixtures(design, bracket, *names):
    os.makedirs(support.FIXTURES_DIR, exist_ok=True)
    sizes = [len(support.export_with_fusion(design, bracket.component, os.path.join(support.FIXTURES_DIR, name)))
             for name in names]
    return 'fixtures {} saved to {}: {} bytes'.format(names, support.FIXTURES_DIR, sizes)


def depth_below(body, face):
    """How far body reaches past face, from Fusion's box around body square to face."""
    _, outward = face.evaluator.getNormalAtPoint(face.pointOnFace)
    plane = adsk.core.Plane.cast(face.geometry)
    around = adsk.core.Application.get().measureManager.getOrientedBoundingBox(
        body, plane.uDirection, plane.vDirection)
    to_centre = face.pointOnFace.vectorTo(around.centerPoint)
    return '{:.4f} mm (box height along the normal: {:.9f})'.format(
        10 * (to_centre.dotProduct(outward) + around.height / 2), abs(around.heightDirection.dotProduct(outward)))


def depths(bracket, occurrence):
    def through(entity):
        return entity.createForAssemblyContext(occurrence) if occurrence else entity

    block, post = through(bracket.body('Block')), through(bracket.body('Pfosten Ø6'))
    underside, slope = bracket.face('underside', occurrence), bracket.face('slope', occurrence)
    return ('below underside, Block {} (expected 3); below slope, Block {} (expected 0) and '
            'Pfosten Ø6 {} (expected 13.867)').format(
        depth_below(block, underside), depth_below(block, slope), depth_below(post, slope))


def outward_normals(body):
    """How many of body's faces give a normal that leaves the material."""
    outward = 0
    for face in body.faces:
        _, normal = face.evaluator.getNormalAtPoint(face.pointOnFace)
        x, y, z = (p + n * support.cm(0.1) for p, n in zip(face.pointOnFace.asArray(), normal.asArray()))
        outward += (body.pointContainment(adsk.core.Point3D.create(x, y, z))
                    == adsk.fusion.PointContainment.PointOutsidePointContainment)
    return '{} of {} normals point out of Block'.format(outward, body.faces.count)


def running_command():
    return 'loaded copies of SolidInserts\' command module, with their CMD_ID and handler count: {}'.format(
        [(module.__name__, module.CMD_ID, len(module._handlers))
         for module in support.loaded_modules('SolidInserts', 'command.py')])


def events_so_far():
    """What the dialog's handlers have seen since the last call, with repeats counted."""
    seen = ['{} x{}'.format(event, len(list(repeats))) for event, repeats in itertools.groupby(dialog_events)]
    dialog_events.clear()
    return seen


def dialog_created(args):
    """A stand-in for Export Face Down's dialog, with a handler on each event it relies on."""
    command = args.command
    command.isExecutedWhenPreEmpted = False
    face = command.commandInputs.addSelectionInput('bottom_face', 'Bottom face', 'The script picks the faces.')
    face.addSelectionFilter('PlanarFaces')
    face.setSelectionLimits(1, 1)
    command.commandInputs.addTextBoxCommandInput('note', '', '', 3, True).isVisible = False
    for event, base, action in ((command.preSelect, adsk.core.SelectionEventHandler, face_offered),
                                (command.inputChanged, adsk.core.InputChangedEventHandler, input_changed),
                                (command.validateInputs, adsk.core.ValidateInputsEventHandler, inputs_validated),
                                (command.execute, adsk.core.CommandEventHandler, ok_pressed)):
        listener = support.handler(base, action)
        event.add(listener)
        _handlers.append(listener)


def face_offered(args):
    args.isSelectable = args.selection.entity.body.isSolid
    dialog_events.append('preSelect, solid {}'.format(args.isSelectable))


def input_changed(args):
    face, note = args.inputs.itemById('bottom_face'), args.inputs.itemById('note')
    dialog_events.append('inputChanged {}, {} selected'.format(args.input.id, face.selectionCount))
    note.isVisible = face.selectionCount == 1
    if note.isVisible:
        note.text = 'a face of {}'.format(face.selection(0).entity.body.name)


def inputs_validated(args):
    dialog_events.append('validateInputs, {} selected'.format(args.inputs.itemById('bottom_face').selectionCount))


def ok_pressed(args):
    dialog_events.append('execute, {}'.format(support.ask_where_to_save('Press Save. Nothing is written.', 'spike test.stl')))


def pause(seconds):
    end = time.monotonic() + seconds
    return lambda: time.monotonic() >= end


def dialog_state():
    note = driver.input('note')
    return '{} selected, note visible {} reading {!r}; events {}'.format(
        driver.input('bottom_face').selectionCount, note.isVisible, note.text, events_so_far())


def dialog_findings(design, bracket, surface):
    """Finding 8: what Fusion does when a script works a dialog, and what one Undo takes back after it."""
    commands = adsk.core.Application.get().userInterface.commandDefinitions
    timeline = design.timeline.count

    driver.open(surface.faces.item(0))
    opened = yield lambda: driver.is_open
    yield pause(1)
    support.finding(TAG, 8, lambda: 'opened {} with a face of a surface body selected: {}'.format(opened, dialog_state()))
    driver.pick('bottom_face', bracket.face('underside', bracket.second))
    yield pause(1)
    support.finding(TAG, 8, lambda: 'underside picked by the script: {}'.format(dialog_state()))
    pressed = driver.press_ok()
    reason = yield CMD_ID
    support.finding(TAG, 8, lambda: 'OK pressed by the script {}, ended with reason {}, timeline {} -> {}; events {}'.format(
        pressed, reason, timeline, design.timeline.count, events_so_far()))

    driver.open(bracket.face('slope', bracket.second))
    opened = yield lambda: driver.is_open
    yield pause(1)
    support.finding(TAG, 8, lambda: 'opened {} with slope selected: {}'.format(opened, dialog_state()))
    commands.itemById('SelectCommand').execute()
    reason = yield CMD_ID
    support.finding(TAG, 8, lambda: 'interrupted by another command, ended with reason {} (4 is pre-empted); events {}'.format(
        reason, events_so_far()))

    commands.itemById('UndoCommand').execute()
    yield 'UndoCommand'
    support.finding(TAG, 8, lambda: 'one Undo: timeline {} -> {} (one less means the dialogs left nothing to undo)'.format(
        timeline, design.timeline.count))


def start_dialog_findings(design, bracket):
    surface = support.sheet(design.rootComponent, 30, -35, 10)
    ui = adsk.core.Application.get().userInterface
    remove_command(ui)
    definition = ui.commandDefinitions.addButtonDefinition(CMD_ID, 'Dialog spike', 'Checks how a script can work a dialog.')
    created = support.handler(adsk.core.CommandCreatedEventHandler, dialog_created)
    definition.commandCreated.add(created)
    _handlers.append(created)
    driver.start(dialog_findings(design, bracket, surface))


def remove_command(ui):
    definition = ui.commandDefinitions.itemById(CMD_ID)
    if definition:
        definition.deleteMe()


def run(context):
    app = adsk.core.Application.get()
    try:
        support.begin(TAG)
        design = support.new_design(app)
        bracket = support.build_bracket(design)
        support.finding(TAG, 0, lambda: names(design, bracket))
        support.finding(TAG, 0, lambda: visibility(bracket))
        export_findings(design, bracket, 'mm')
        support.finding(TAG, 3, lambda: save_fixtures(design, bracket, 'bracket.stl', 'bracket.3mf'))
        design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.InchDistanceUnits
        export_findings(design, bracket, 'inch')
        support.finding(TAG, 3, lambda: save_fixtures(design, bracket, 'bracket_inch.3mf'))
        block = bracket.body('Block')
        for label, occurrence in (('itself', None), ('through first', bracket.first), ('through second', bracket.second)):
            placed = block.createForAssemblyContext(occurrence) if occurrence else block
            support.finding(TAG, 4, lambda: '({}) {}'.format(label, depths(bracket, occurrence)))
            support.finding(TAG, 4, lambda: '({}) {}'.format(label, outward_normals(placed)))
        support.finding(TAG, 5, running_command)
        start_dialog_findings(design, bracket)
    except Exception:
        support.check(False, 'spike raised:\n{}'.format(traceback.format_exc()))
        support.report(TAG)
        adsk.autoTerminate(True)


def stop(context):
    try:
        driver.stop()
        remove_command(adsk.core.Application.get().userInterface)
        _handlers.clear()
    except Exception:
        support.log(TAG, 'stop raised:\n{}'.format(traceback.format_exc()))
