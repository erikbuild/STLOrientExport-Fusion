# ABOUTME: Drive the command with a stand-in for Fusion. Check which thread does each job,
# ABOUTME: which file reaches the slicer, and what survives failure and add-in shutdown.
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from STLOrientExport.messages import ExportError, message
from STLOrientExport.turning import face_down
from tests.mesh_reading import resting_area, solids_in_3mf

FIXTURE = Path(__file__).parent / 'fixtures' / 'bracket.3mf'


def load_command(app):
    cast = SimpleNamespace(cast=lambda value: value)
    core = SimpleNamespace(Application=SimpleNamespace(get=lambda: app), CustomEventHandler=object, HTMLEventHandler=object,
                           CommandCreatedEventHandler=object, SelectionEventHandler=object,
                           InputChangedEventHandler=object, CommandEventHandler=object, ValidateInputsEventHandler=object,
                           DropDownCommandInput=cast, GroupCommandInput=cast, StringValueCommandInput=cast)
    refinement = SimpleNamespace(MeshRefinementHigh=1, MeshRefinementMedium=2, MeshRefinementLow=3)
    fusion = SimpleNamespace(MeshRefinementSettings=refinement)
    modules = {'adsk': SimpleNamespace(core=core, fusion=fusion), 'adsk.core': core, 'adsk.fusion': fusion}
    with patch.dict(sys.modules, modules):
        spec = importlib.util.find_spec('STLOrientExport.command')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.app = Mock()
        self.queued = threading.Event()
        self.app.fireCustomEvent.side_effect = lambda event_id: self.queued.set() or True
        self.command = load_command(self.app)
        self.command.picked_face = Mock(return_value=SimpleNamespace(body=object(), assemblyContext='occurrence'))
        self.command.suggested_file_name = Mock(return_value='Cover Ø6.3mf')
        self.command.ask_where_to_save = Mock(return_value=None)
        self.command.send_model = Mock(return_value=None)
        self.command.remembered['folder'] = 'previous'
        self.values = dict(include='Whole component', format=self.command.remembered['format'], refinement='Low')
        self.key = SimpleNamespace(value='  example-key  ')
        self.setup = SimpleNamespace(children=SimpleNamespace(itemById=lambda name: self.key), isVisible=False)
        self.row = SimpleNamespace(isEnabled=False)
        self.inputs = SimpleNamespace(itemById=self.input)
        self.destination = self.command.DestinationHandler(self.setup)
        self.writes = []

        def write(part, path, refinement):
            self.writes.append((threading.current_thread(), part, refinement))
            shutil.copyfile(FIXTURE, path)

        slope = face_down((0, 10 / math.sqrt(325), 15 / math.sqrt(325)), (0, 30, 0))
        self.enterContext(patch.dict(self.command.export_face_down.__globals__,
                                     write_with_fusion=write, turn_onto=lambda face: slope))

    def input(self, name):
        if name == 'destination':
            return self.row
        if name == 'slicer_setup':
            return self.setup
        return SimpleNamespace(id=name, selectedItem=SimpleNamespace(name=self.values[name]))

    def select(self, name):
        args = SimpleNamespace(action='destination', data=name, browserCommandInput=self.row)
        self.destination.notify(args)
        return json.loads(args.returnData)

    def finish(self):
        self.assertTrue(self.queued.wait(3))
        delivery = self.command._delivery
        delivery.notify(None)
        self.app.unregisterCustomEvent.assert_called_once_with(delivery.event_id)
        self.assertIsNone(self.command._delivery)

    def test_first_export_defaults_to_3mf_for_both_destinations(self):
        for destination in ('File', 'PrusaSlicer3'):
            self.select(destination)
            self.assertEqual(self.command.remembered['format'], '3MF')
            self.assertEqual(self.command.EXTENSIONS[self.command.remembered['format']], '.3mf')

    def test_destination_only_changes_the_open_dialog_until_export(self):
        self.assertEqual(self.select(''), {'choices': ['File', 'PrusaSlicer3'], 'selected': 'File'})
        self.assertFalse(self.setup.isVisible)
        self.assertEqual(self.select('PrusaSlicer3')['selected'], 'PrusaSlicer3')
        self.assertTrue(self.setup.isVisible)
        self.assertEqual(self.select('PrusaSlicer3')['selected'], 'PrusaSlicer3')
        self.assertEqual(self.command.remembered['destination'], 'File')
        self.assertFalse(self.writes)
        self.command.ask_where_to_save.assert_not_called()
        self.command.send_model.assert_not_called()

    def test_reloading_the_row_retains_the_choice_until_cancel(self):
        self.select('PrusaSlicer3')
        self.assertEqual(self.select('')['selected'], 'PrusaSlicer3')
        self.destination = self.command.DestinationHandler(self.setup)
        self.assertEqual(self.select('')['selected'], 'File')
        self.assertFalse(self.setup.isVisible)
        self.assertFalse(self.writes)

    def test_an_unavailable_selector_cannot_silently_send_a_part(self):
        self.command.remembered['destination'] = 'PrusaSlicer3'
        with self.assertRaisesRegex(ExportError, 'Destination'):
            self.command.export_from_dialog(self.inputs, None)
        self.assertFalse(self.writes)
        self.command.ask_where_to_save.assert_not_called()
        self.command.send_model.assert_not_called()

    def test_export_waits_for_a_destination_even_with_a_face_preselected(self):
        validation = self.command.ValidateInputsHandler()
        args = SimpleNamespace(inputs=self.inputs)
        validation.notify(args)
        self.assertFalse(args.areInputsValid)
        self.select('')
        validation.notify(args)
        self.assertTrue(args.areInputsValid)

    def test_save_is_default_and_cancel_never_sends(self):
        self.assertEqual(self.command.remembered['destination'], 'File')
        self.select('PrusaSlicer3')
        self.assertTrue(self.setup.isVisible)
        self.select('File')
        self.assertFalse(self.setup.isVisible)
        self.command.export_from_dialog(self.inputs, self.destination.selected)
        self.command.ask_where_to_save.assert_called_once_with('Cover Ø6.3mf', '.3mf')
        self.assertFalse(self.writes)
        self.command.send_model.assert_not_called()

    def test_slicer_gets_turned_file_in_worker_and_folder_is_cleaned(self):
        received = []

        def receive(path, config, key, stopped):
            model = solids_in_3mf(Path(path).read_bytes())
            received.append((threading.current_thread(), Path(path), key, resting_area(model[0].triangles)))

        self.command.send_model.side_effect = receive
        self.select('PrusaSlicer3')
        self.command.export_from_dialog(self.inputs, self.destination.selected)
        self.finish()
        self.assertEqual(self.writes, [(threading.current_thread(), 'occurrence', 3)])
        thread, path, key, area = received[0]
        self.assertIsNot(thread, threading.current_thread())
        self.assertEqual(key, 'example-key')
        self.assertEqual(path.name, 'Cover Ø6.3mf')
        self.assertAlmostEqual(area, 360.555, places=2)
        self.assertFalse(path.parent.exists())
        self.command.ask_where_to_save.assert_not_called()
        self.assertEqual(self.command.remembered['folder'], 'previous')
        self.assertEqual(self.command.remembered['destination'], 'PrusaSlicer3')
        self.destination = self.command.DestinationHandler(self.setup)
        self.assertEqual(self.select('')['selected'], 'PrusaSlicer3')
        self.assertTrue(self.setup.isVisible)
        self.assertTrue(self.command._connected)
        self.assertNotIn(key, str(self.command.remembered))
        self.app.userInterface.messageBox.assert_not_called()

    def test_failed_handoff_cleans_up_and_reports_on_main_thread(self):
        self.command.send_model.side_effect = ExportError('No bed selected')
        self.select('PrusaSlicer3')
        self.command.export_from_dialog(self.inputs, self.destination.selected)
        self.assertTrue(self.queued.wait(3))
        self.app.userInterface.messageBox.assert_not_called()
        self.finish()
        self.app.userInterface.messageBox.assert_called_once_with('No bed selected', message('command_name'))
        self.assertFalse(Path(self.command.send_model.call_args.args[0]).parent.exists())

    def test_subsequent_error_does_not_expand_setup_after_a_success(self):
        self.command._connected = True
        self.command.send_model.side_effect = ExportError('No bed selected')
        self.select('PrusaSlicer3')
        self.command.export_from_dialog(self.inputs, self.destination.selected)
        self.finish()
        self.assertTrue(self.command._connected)
        self.app.userInterface.messageBox.assert_called_once_with('No bed selected', message('command_name'))

    def test_failure_in_fusion_cleans_up_without_starting_a_worker(self):
        self.command.export_face_down = Mock(side_effect=ExportError('Mesh failed'))
        self.select('PrusaSlicer3')
        with self.assertRaisesRegex(ExportError, 'Mesh failed'):
            self.command.export_from_dialog(self.inputs, self.destination.selected)
        self.assertFalse(Path(self.command.export_face_down.call_args.args[-1]).parent.exists())
        self.command.send_model.assert_not_called()
        self.assertIsNone(self.command._delivery)

    def test_stop_during_startup_and_guard_against_double_export(self):
        started = threading.Event()
        workers = []

        def wait_for_stop(path, config, key, stopped):
            workers.append(threading.current_thread())
            started.set()
            stopped.wait(3)

        self.command.send_model.side_effect = wait_for_stop
        self.select('PrusaSlicer3')
        self.command.export_from_dialog(self.inputs, self.destination.selected)
        self.assertTrue(started.wait(3))
        delivery = self.command._delivery
        with self.assertRaisesRegex(ExportError, 'in progress'):
            self.command.export_from_dialog(self.inputs, self.destination.selected)
        self.command.delete_definition(self.app.userInterface)
        workers[0].join(3)
        self.assertFalse(workers[0].is_alive())
        self.assertFalse(Path(self.command.send_model.call_args.args[0]).parent.exists())
        self.app.fireCustomEvent.assert_not_called()
        self.assertTrue(delivery.stopped.is_set())
        self.assertIsNone(self.command._delivery)
        self.assertEqual(len(self.writes), 1)

    def test_reopens_after_fusion_could_not_queue_result(self):
        self.app.fireCustomEvent.side_effect = None
        self.app.fireCustomEvent.return_value = False
        self.command.send_model.side_effect = ExportError('No bed selected')
        self.command.add_inputs = Mock()
        with patch.object(self.command.threading, 'Thread') as thread:
            self.select('PrusaSlicer3')
            self.command.export_from_dialog(self.inputs, self.destination.selected)
            work = thread.call_args.kwargs
            work['target'](*work['args'])
        self.command.CommandCreatedHandler().notify(Mock())
        self.assertIsNone(self.command._delivery)
        self.app.userInterface.messageBox.assert_called_once_with('No bed selected', message('command_name'))
