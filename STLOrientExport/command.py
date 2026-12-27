# ABOUTME: The Export Face Down command: a dialog that takes a flat face and the export settings, says when the
# ABOUTME: part won't rest on that face, and asks where to save the file when Export is pressed.
import os
import traceback

import adsk.core
import adsk.fusion

from .export import depth_below, export_face_down, suggested_file_name
from .file_names import confirmed_path
from .messages import ExportError, message

CMD_ID = 'erikbuild_STLOrientExport_exportFaceDown'
RESOURCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources')
INCLUDES = (message('this_body'), message('whole_component'))
EXTENSIONS = {message('stl'): '.stl', message('3mf'): '.3mf'}
REFINEMENTS = {message('high'): adsk.fusion.MeshRefinementSettings.MeshRefinementHigh,
               message('medium'): adsk.fusion.MeshRefinementSettings.MeshRefinementMedium,
               message('low'): adsk.fusion.MeshRefinementSettings.MeshRefinementLow}
SETTINGS = ('include', 'format', 'refinement')
NOTED_DEPTH_MM = 0.005  # Anything less would read 0.00 mm.

# What the dialogs start with: the settings and the folder used last, until Fusion closes.
remembered = {'include': message('this_body'), 'format': message('stl'), 'refinement': message('high'), 'folder': ''}

_handlers = []
_command_handlers = []


def create_definition(ui):
    """Registers the Export Face Down button definition and its commandCreated handler."""
    delete_definition(ui)
    definition = ui.commandDefinitions.addButtonDefinition(
        CMD_ID, message('command_name'), message('command_tooltip'), RESOURCES)
    created = CommandCreatedHandler()
    definition.commandCreated.add(created)
    _handlers.append(created)
    return definition


def delete_definition(ui):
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


def export_from_dialog(inputs):
    """Remembers the dialog's settings, asks where to save and exports. Saves nothing when cancelled."""
    for setting in SETTINGS:
        remembered[setting] = chosen(inputs, setting)
    face, whole_component = picked_face(inputs), includes_whole_component(inputs)
    extension = EXTENSIONS[remembered['format']]
    chosen_path = ask_where_to_save(suggested_file_name(face, whole_component, extension), extension)
    path = confirmed_path(chosen_path, extension, ask_replace) if chosen_path else None
    if path:
        export_face_down(face, whole_component, extension, REFINEMENTS[remembered['refinement']], path)
        remembered['folder'] = os.path.dirname(path)


class CommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        try:
            command = args.command
            command.okButtonText = message('export_button')
            command.isExecutedWhenPreEmpted = False  # Otherwise starting another command would export.
            add_inputs(command.commandInputs)
            _command_handlers.clear()
            for event, handler in ((command.preSelect, PreSelectHandler()),
                                   (command.inputChanged, InputChangedHandler()),
                                   (command.execute, ExecuteHandler())):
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


class ExecuteHandler(adsk.core.CommandEventHandler):
    """Exports when Export is pressed."""

    def notify(self, args):
        try:
            export_from_dialog(args.command.commandInputs)
        except ExportError as error:
            args.executeFailed = True
            args.executeFailedMessage = str(error)
        except Exception:
            args.executeFailed = True
            show_unexpected_error()
