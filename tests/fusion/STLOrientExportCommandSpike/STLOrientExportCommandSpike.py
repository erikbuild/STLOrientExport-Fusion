# ABOUTME: Fusion script with a throwaway command that exports the picked face's part to its output
# ABOUTME: folder and opens the Save dialog, logging what comes out and whether the design changed.
import importlib
import os
import sys
import traceback

import adsk
import adsk.core
import adsk.fusion

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import support  # noqa: E402
importlib.reload(support)

TAG = 'STLOrientExportCommandSpike'
CMD_ID = 'STLOrientExportSpikeCmd'

_handlers = []
_state = {'terminated': None}


def app_ui():
    app = adsk.core.Application.get()
    return app, app.userInterface


def log(line):
    support.log(TAG, line)


def finding(number, action):
    support.finding(TAG, number, action)


def document_state():
    app, ui = app_ui()
    undo = ui.commandDefinitions.itemById('UndoCommand').controlDefinition
    return 'isModified {}, Undo enabled {}, timeline {}'.format(
        app.activeDocument.isModified, undo.isEnabled if undo else 'unknown', timeline_count())


def timeline_count():
    design = adsk.fusion.Design.cast(app_ui()[0].activeProduct)
    return design.timeline.count if design.designType == adsk.fusion.DesignTypes.ParametricDesignType else 'off'


def names(face):
    component = face.body.parentComponent
    design = component.parentDesign
    occurrence = face.assemblyContext
    return 'names: body {!r}, component {!r}, its document {!r} (isSaved {}), is that document\'s root {}, linked {}'.format(
        face.body.name, component.name, design.parentDocument.name, design.parentDocument.isSaved,
        component == design.rootComponent, occurrence.isReferencedComponent if occurrence else 'no occurrence')


def export_sources(face):
    """What to export, by which design's export manager."""
    own_face = face.nativeObject or face
    component = own_face.body.parentComponent
    active, own = adsk.fusion.Design.cast(app_ui()[0].activeProduct), component.parentDesign
    sources = [('the component\'s own body', active, own_face.body),
               ('the picked body', active, face.body),
               ('the component', active, component),
               ('the component\'s own body, by its own design', own, own_face.body),
               ('the component, by its own design', own, component)]
    if face.assemblyContext:
        sources.append(('the occurrence', active, face.assemblyContext))
    return sources


def export_findings(face):
    body = (face.nativeObject or face).body
    finding(6, lambda: 'in the component, its {!r} spans {}, and everything in it {}'.format(body.name, *(
        support.spans(support.extents_mm(part.preciseBoundingBox)) for part in (body, body.parentComponent))))
    for label, design, geometry in export_sources(face):
        for extension in ('.stl', '.3mf'):
            name = label + extension
            finding(6, lambda: '{}: {}'.format(name, support.describe(
                support.export_with_fusion(design, geometry, support.output_path(TAG, name),
                                           adsk.fusion.MeshRefinementSettings.MeshRefinementMedium), extension)))


def save_dialog():
    _, ui = app_ui()
    dialog = ui.createFileDialog()
    dialog.title = 'Command spike: press Save. Nothing is written.'
    dialog.filter = 'STL files (*.stl)'
    dialog.initialFilename = 'spike test.stl'
    accepted = dialog.showSave() == adsk.core.DialogResults.DialogOK
    return 'the Save dialog returned {!r}'.format(dialog.filename if accepted else 'Cancel')


def guarded(notify):
    """Logs an exception in a handler, which Fusion would otherwise swallow."""
    def run_notify(self, args):
        try:
            notify(self, args)
        except Exception:
            log('{} RAISED:\n{}'.format(type(self).__name__, traceback.format_exc()))
    return run_notify


class CreatedHandler(adsk.core.CommandCreatedEventHandler):
    @guarded
    def notify(self, args):
        args.command.okButtonText = 'Export'
        args.command.isExecutedWhenPreEmpted = False
        face = args.command.commandInputs.addSelectionInput('face', 'Face', 'Pick a flat face on a linked part.')
        face.addSelectionFilter('PlanarFaces')
        face.setSelectionLimits(1, 1)
        execute = ExecuteHandler()
        args.command.execute.add(execute)
        _handlers.append(execute)


class ExecuteHandler(adsk.core.CommandEventHandler):
    @guarded
    def notify(self, args):
        face = args.command.commandInputs.itemById('face').selection(0).entity
        finding(7, lambda: 'before exporting: {}'.format(document_state()))
        finding(6, lambda: names(face))
        export_findings(face)
        finding(7, lambda: 'after exporting: {}'.format(document_state()))
        finding(7, save_dialog)
        finding(7, lambda: 'after the Save dialog: {}'.format(document_state()))


class TerminatedHandler(adsk.core.ApplicationCommandEventHandler):
    @guarded
    def notify(self, args):
        if args.commandId == CMD_ID:
            finding(7, lambda: 'after the command ended: {}'.format(document_state()))
            log('==== spike done ====')
            adsk.terminate()


def remove_command():
    _, ui = app_ui()
    if _state['terminated']:
        ui.commandTerminated.remove(_state['terminated'])
        _state['terminated'] = None
    definition = ui.commandDefinitions.itemById(CMD_ID)
    if definition:
        definition.deleteMe()
    _handlers.clear()


def run(context):
    app, ui = app_ui()
    try:
        remove_command()
        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design or not app.activeDocument.isSaved:
            ui.messageBox('Open a saved design that has a linked component, then run this script again.')
            return
        support.begin(TAG)
        finding(7, lambda: 'before the command: {}'.format(document_state()))
        definition = ui.commandDefinitions.addButtonDefinition(
            CMD_ID, 'Command spike', 'Checks exporting and saving from inside a command. Saves nothing.')
        created = CreatedHandler()
        definition.commandCreated.add(created)
        terminated = TerminatedHandler()
        ui.commandTerminated.add(terminated)
        _state['terminated'] = terminated
        _handlers.append(created)
        adsk.autoTerminate(False)
        definition.execute()
    except Exception:
        log('SPIKE FAILED:\n{}'.format(traceback.format_exc()))
        remove_command()
        adsk.autoTerminate(True)


def stop(context):
    try:
        remove_command()
    except Exception:
        log('stop RAISED:\n{}'.format(traceback.format_exc()))
