# ABOUTME: Drive the command with a stand-in for Fusion. Check which thread does each job,
# ABOUTME: which file reaches the slicer, and what survives failure and add-in shutdown.
import importlib.util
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
    core = SimpleNamespace(Application=SimpleNamespace(get=lambda: app), CustomEventHandler=object,
                           CommandCreatedEventHandler=object, SelectionEventHandler=object,
                           InputChangedEventHandler=object, CommandEventHandler=object,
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
        self.values = dict(destination='Save to file', include='Whole component', format='3MF', refinement='Low')
        self.key = SimpleNamespace(value='  example-key  ')
        self.setup = SimpleNamespace(children=SimpleNamespace(itemById=lambda name: self.key), isVisible=False)
        self.inputs = SimpleNamespace(itemById=self.input)
        self.writes = []

        def write(part, path, refinement):
            self.writes.append((threading.current_thread(), part, refinement))
            shutil.copyfile(FIXTURE, path)

        slope = face_down((0, 10 / math.sqrt(325), 15 / math.sqrt(325)), (0, 30, 0))
        self.enterContext(patch.dict(self.command.export_face_down.__globals__,
                                     write_with_fusion=write, turn_onto=lambda face: slope))

    def input(self, name):
        if name == 'slicer_setup':
            return self.setup
        return SimpleNamespace(id=name, selectedItem=SimpleNamespace(name=self.values[name]))

    def select(self, name):
        self.values['destination'] = name
        self.command.InputChangedHandler().notify(SimpleNamespace(input=self.input('destination'), inputs=self.inputs))

    def finish(self):
        self.assertTrue(self.queued.wait(3))
        delivery = self.command._delivery
        delivery.notify(None)
        self.app.unregisterCustomEvent.assert_called_once_with(delivery.event_id)
        self.assertIsNone(self.command._delivery)

    def test_save_is_default_and_cancel_never_sends(self):
        self.assertEqual(self.command.remembered['destination'], 'Save to file')
        self.select('PrusaSlicer')
        self.assertTrue(self.setup.isVisible)
        self.select('Save to file')
        self.assertFalse(self.setup.isVisible)
        self.command.export_from_dialog(self.inputs)
        self.command.ask_where_to_save.assert_called_once_with('Cover Ø6.3mf', '.3mf')
        self.assertFalse(self.writes)
        self.command.send_model.assert_not_called()

    def test_slicer_gets_turned_file_in_worker_and_folder_is_cleaned(self):
        received = []

        def receive(path, config, key, stopped):
            model = solids_in_3mf(Path(path).read_bytes())
            received.append((threading.current_thread(), Path(path), key, resting_area(model[0].triangles)))

        self.command.send_model.side_effect = receive
        self.select('PrusaSlicer')
        self.command.export_from_dialog(self.inputs)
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
        self.assertEqual(self.command.remembered['destination'], 'PrusaSlicer')
        self.assertNotIn(key, str(self.command.remembered))
        self.app.userInterface.messageBox.assert_not_called()

    def test_failed_handoff_cleans_up_and_reports_on_main_thread(self):
        self.command.send_model.side_effect = ExportError('No bed selected')
        self.select('PrusaSlicer')
        self.command.export_from_dialog(self.inputs)
        self.assertTrue(self.queued.wait(3))
        self.app.userInterface.messageBox.assert_not_called()
        self.finish()
        self.app.userInterface.messageBox.assert_called_once_with('No bed selected', message('command_name'))
        self.assertFalse(Path(self.command.send_model.call_args.args[0]).parent.exists())

    def test_failure_in_fusion_cleans_up_without_starting_a_worker(self):
        self.command.export_face_down = Mock(side_effect=ExportError('Mesh failed'))
        self.select('PrusaSlicer')
        with self.assertRaisesRegex(ExportError, 'Mesh failed'):
            self.command.export_from_dialog(self.inputs)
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
        self.select('PrusaSlicer')
        self.command.export_from_dialog(self.inputs)
        self.assertTrue(started.wait(3))
        delivery = self.command._delivery
        with self.assertRaisesRegex(ExportError, 'in progress'):
            self.command.export_from_dialog(self.inputs)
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
            self.select('PrusaSlicer')
            self.command.export_from_dialog(self.inputs)
            work = thread.call_args.kwargs
            work['target'](*work['args'])
        self.command.CommandCreatedHandler().notify(Mock())
        self.assertIsNone(self.command._delivery)
        self.app.userInterface.messageBox.assert_called_once_with('No bed selected', message('command_name'))
