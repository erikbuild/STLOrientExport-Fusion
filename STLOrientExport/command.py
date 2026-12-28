# ABOUTME: The Export Face Down command: a dialog that takes a flat face and the export settings, says when the
# ABOUTME: part won't rest on that face, and saves the part or sends it to PrusaSlicer.
import json
import os
import tempfile
import threading
import traceback
import uuid

import adsk.core
import adsk.fusion

from .export import depth_below, export_face_down, suggested_file_name
from .file_names import confirmed_path
from .messages import ExportError, message
from .slicer import send_model

CMD_ID = 'erikbuild_STLOrientExport_exportFaceDown'
RESOURCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources')
INCLUDES = (message('this_body'), message('whole_component'))
DESTINATIONS = (message('save_to_file'), message('prusaslicer'))
EXTENSIONS = {message('stl'): '.stl', message('3mf'): '.3mf'}
REFINEMENTS = {message('high'): adsk.fusion.MeshRefinementSettings.MeshRefinementHigh,
               message('medium'): adsk.fusion.MeshRefinementSettings.MeshRefinementMedium,
               message('low'): adsk.fusion.MeshRefinementSettings.MeshRefinementLow}
SETTINGS = ('include', 'format', 'refinement')
NOTED_DEPTH_MM = 0.005  # Anything less would read 0.00 mm.

# What the dialogs start with: the settings and the folder used last, until Fusion closes.
DEFAULTS = {'include': message('this_body'), 'format': message('3mf'), 'refinement': message('high'),
            'destination': message('save_to_file'), 'folder': ''}
remembered = DEFAULTS.copy()

_handlers = []
_command_handlers = []
_config = {}
_delivery = None
_connected = False


def create_definition(ui, config):
    """Registers the Export Face Down button definition and its commandCreated handler."""
    global _config
    delete_definition(ui)
    _config = config
    definition = ui.commandDefinitions.addButtonDefinition(
        CMD_ID, message('command_name'), message('command_tooltip'), RESOURCES)
    created = CommandCreatedHandler()
    definition.commandCreated.add(created)
    _handlers.append(created)
    return definition


def delete_definition(ui):
    if _delivery:
        _delivery.stop()
    definition = ui.commandDefinitions.itemById(CMD_ID)
    if definition:
        definition.deleteMe()
    _handlers.clear()
    _command_handlers.clear()


def show_unexpected_error():
    adsk.core.Application.get().userInterface.messageBox(
        message('unexpected_error', details=traceback.format_exc()))


def add_inputs(inputs):
    face = inputs.addSelectionInput('bottom_face', message('face_label'), message('pick_face'))
    face.addSelectionFilter('PlanarFaces')
    face.setSelectionLimits(1, 1)
    add_dropdown(inputs, 'include', INCLUDES).tooltip = message('include_tooltip')
    add_dropdown(inputs, 'format', EXTENSIONS)
    add_dropdown(inputs, 'refinement', REFINEMENTS).tooltip = message('refinement_tooltip')
    row = inputs.addBrowserCommandInput('destination', message('destination_label'),
                                        os.path.join(RESOURCES, 'destination.html'), 28, 28)
    row.maximumHeight = row.minimumHeight
    row.isEnabled = False
    row.tooltip = message('destination_tooltip')
    setup = inputs.addGroupCommandInput('slicer_setup', message('slicer_setup'))
    setup.isEnabledCheckBoxDisplayed = False
    setup.isExpanded = not _connected
    setup.children.addTextBoxCommandInput('slicer_help', '', message('slicer_help'), 4, True)
    key = setup.children.addStringValueInput('api_key', message('api_key'), '')
    key.isPassword = True
    key.tooltip = message('api_key_tooltip')
    setup.isVisible = remembered['destination'] == message('prusaslicer')
    inputs.addTextBoxCommandInput('note', '', '', 3, True).isVisible = False


def add_dropdown(inputs, setting, choices):
    dropdown = inputs.addDropDownCommandInput(
        setting, message(setting + '_label'), adsk.core.DropDownStyles.TextListDropDownStyle)
    for choice in choices:
        dropdown.listItems.add(choice, choice == remembered[setting])
    return dropdown


def chosen(inputs, setting):
    return adsk.core.DropDownCommandInput.cast(inputs.itemById(setting)).selectedItem.name


def picked_face(inputs):
    """The face in the dialog, or None while there is none."""
    selection = adsk.core.SelectionCommandInput.cast(inputs.itemById('bottom_face'))
    return adsk.fusion.BRepFace.cast(selection.selection(0).entity) if selection.selectionCount else None


def includes_whole_component(inputs):
    return chosen(inputs, 'include') == message('whole_component')


def refresh_note(inputs):
    """Shows how far the part reaches below the picked face, when it does."""
    face = picked_face(inputs)
    depth = depth_below(face, includes_whole_component(inputs)) if face else 0.0
    note = adsk.core.TextBoxCommandInput.cast(inputs.itemById('note'))
    note.text = message('below_face', depth=depth)
    note.isVisible = depth >= NOTED_DEPTH_MM


def ask_where_to_save(file_name, extension):
    """The path chosen in the Save dialog, or None when it was cancelled."""
    dialog = adsk.core.Application.get().userInterface.createFileDialog()
    dialog.title = message('command_name')
    dialog.filter = message('file_type', format=remembered['format'], extension=extension)
    dialog.initialFilename = file_name
    if remembered['folder']:
        dialog.initialDirectory = remembered['folder']
    return dialog.filename if dialog.showSave() == adsk.core.DialogResults.DialogOK else None


def ask_replace(name):
    answer = adsk.core.Application.get().userInterface.messageBox(
        message('replace_file', name=name), message('command_name'),
        adsk.core.MessageBoxButtonTypes.YesNoButtonType, adsk.core.MessageBoxIconTypes.QuestionIconType)
    return answer == adsk.core.DialogResults.DialogYes


def export_from_dialog(inputs, destination):
    """Use the same turned mesh for either destination. Only file exports change the Save folder."""
    if destination not in DESTINATIONS:
        raise ExportError(message('destination_unavailable'))
    remembered['destination'] = destination
    for setting in SETTINGS:
        remembered[setting] = chosen(inputs, setting)
    face, whole_component = picked_face(inputs), includes_whole_component(inputs)
    extension = EXTENSIONS[remembered['format']]
    refinement = REFINEMENTS[remembered['refinement']]
    name = suggested_file_name(face, whole_component, extension)
    if destination == message('prusaslicer'):
        setup = adsk.core.GroupCommandInput.cast(inputs.itemById('slicer_setup'))
        key = adsk.core.StringValueCommandInput.cast(setup.children.itemById('api_key')).value.strip()
        export_to_slicer(face, whole_component, extension, refinement, name, key)
        return
    chosen_path = ask_where_to_save(name, extension)
    path = confirmed_path(chosen_path, extension, ask_replace) if chosen_path else None
    if path:
        export_face_down(face, whole_component, extension, refinement, path)
        remembered['folder'] = os.path.dirname(path)


def export_to_slicer(face, whole_component, extension, refinement, name, key):
    """Finish all design work on the main thread, then give the file to the worker."""
    global _delivery
    if _delivery:
        raise ExportError(message('slicer_busy'))
    folder = tempfile.TemporaryDirectory(prefix='STLOrientExport-')
    try:
        path = os.path.join(folder.name, name)
        export_face_down(face, whole_component, extension, refinement, path)
        _delivery = SlicerDelivery(name)
        _delivery.start(folder, path, key)
    except Exception:
        if _delivery:
            _delivery.stop()
        folder.cleanup()
        raise


class SlicerDelivery(adsk.core.CustomEventHandler):
    """One import. A queued event from an old add-in run must never reach a new one."""

    def __init__(self, name):
        super().__init__()
        self.app = adsk.core.Application.get()
        self.name = name
        self.event_id = CMD_ID + '_' + uuid.uuid4().hex
        self.stopped = threading.Event()
        self.event = None
        self.queue_failed = False
        self.failure = None
        self.warning = None

    def start(self, folder, path, key):
        self.event = self.app.registerCustomEvent(self.event_id)
        if not self.event or not self.event.add(self):
            raise ExportError(message('slicer_failed'))
        self.app.userInterface.statusMessage = message('sending', name=self.name)
        threading.Thread(target=self.deliver, args=(folder, path, _config, key), daemon=True).start()

    def deliver(self, folder, path, config, key):
        """The only Fusion call allowed on this thread is fireCustomEvent."""
        try:
            with folder:
                self.warning = send_model(path, config, key, self.stopped)
        except ExportError as error:
            self.failure = str(error)
        except Exception:
            self.failure = message('slicer_unconfirmed')
        if not self.stopped.is_set():
            try:
                self.queue_failed = not self.app.fireCustomEvent(self.event_id)
            except RuntimeError:  # Fusion may have unregistered the event during shutdown.
                self.queue_failed = True

    def notify(self, args):
        global _connected
        if self.stopped.is_set():
            return
        self.stop()
        if not self.failure:
            _connected = True
        ui = self.app.userInterface
        if self.failure or self.warning:
            ui.messageBox(self.failure or self.warning, message('command_name'))
        else:
            ui.statusMessage = message('sent', name=self.name)

    def stop(self):
        global _delivery
        self.stopped.set()
        _delivery = None
        if self.event:
            self.event.remove(self)
            self.app.unregisterCustomEvent(self.event_id)
            self.event = None
        if self.app.userInterface.statusMessage == message('sending', name=self.name):
            self.app.userInterface.statusMessage = ''


class CommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        try:
            # Recover on the main thread if Fusion couldn't queue the previous result.
            if _delivery and _delivery.queue_failed:
                _delivery.notify(None)
            command = args.command
            command.okButtonText = message('export_button')
            command.isExecutedWhenPreEmpted = False  # Otherwise starting another command would export.
            add_inputs(command.commandInputs)
            command.setDialogSize(270, 0)  # Fit the visible inputs so the destination row stays one line high.
            _command_handlers.clear()
            destination = DestinationHandler(command.commandInputs.itemById('slicer_setup'))
            for event, handler in ((command.preSelect, PreSelectHandler()),
                                   (command.inputChanged, InputChangedHandler()),
                                   (command.incomingFromHTML, destination),
                                   (command.validateInputs, ValidateInputsHandler()),
                                   (command.execute, ExecuteHandler(destination))):
                event.add(handler)
                _command_handlers.append(handler)
        except Exception:
            show_unexpected_error()


class PreSelectHandler(adsk.core.SelectionEventHandler):
    """Lets only faces of solid bodies be picked. The selection filter also passes surface bodies."""

    def notify(self, args):
        try:
            face = adsk.fusion.BRepFace.cast(args.selection.entity)
            args.isSelectable = bool(face and face.body.isSolid)
        except Exception:
            show_unexpected_error()


class InputChangedHandler(adsk.core.InputChangedEventHandler):
    def notify(self, args):
        try:
            if args.input.id in ('bottom_face', 'include'):
                refresh_note(args.inputs)
        except Exception:
            show_unexpected_error()


class DestinationHandler(adsk.core.HTMLEventHandler):
    """Keep the choice local to this dialog until Export is pressed."""

    def __init__(self, setup):
        super().__init__()
        self.setup = setup
        self.selected = None

    def notify(self, args):
        if args.action != 'destination':
            return
        try:
            if args.data in DESTINATIONS:
                self.selected = args.data
            elif not self.selected:
                self.selected = remembered['destination']
            self.setup.isVisible = self.selected == message('prusaslicer')
            args.returnData = json.dumps({'choices': DESTINATIONS, 'selected': self.selected})
            args.browserCommandInput.isEnabled = True
        except Exception:
            show_unexpected_error()


class ValidateInputsHandler(adsk.core.ValidateInputsEventHandler):
    def notify(self, args):
        args.areInputsValid = args.inputs.itemById('destination').isEnabled


class ExecuteHandler(adsk.core.CommandEventHandler):
    """Exports when Export is pressed."""

    def __init__(self, destination):
        super().__init__()
        self.destination = destination

    def notify(self, args):
        try:
            export_from_dialog(args.command.commandInputs, self.destination.selected)
        except ExportError as error:
            args.executeFailed = True
            args.executeFailedMessage = str(error)
        except Exception:
            args.executeFailed = True
            show_unexpected_error()
