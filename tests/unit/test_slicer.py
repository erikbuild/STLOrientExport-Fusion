# ABOUTME: Exercise the real HTTP client with a disposable loopback server. Never read credentials,
# ABOUTME: launch a program, or add a model to someone's open project during the tests.
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import plistlib
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from STLOrientExport import slicer
from STLOrientExport.messages import ExportError, message
from STLOrientExport.prusa_mcp import DEFAULT_PORT, MIN_VERSION, PROTOCOL, version_number

KEY = 'test-key'
READY = {'printer_groups': [{'beds': [{'is_selected': True}]}], 'open_modal_dialog': None}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append((self.path, self.headers, request))
        if self.server.auth and self.headers.get('Authorization') != 'Bearer ' + KEY:
            self.send_response(401)
            self.send_header('WWW-Authenticate', 'Bearer')
            self.end_headers()
            return
        if request['method'] == 'notifications/initialized':
            self.send_response(202)
            self.end_headers()
            return
        reply = dict(jsonrpc='2.0', id=request['id'])
        if request['method'] == 'initialize':
            reply['result'] = dict(serverInfo=self.server.info, protocolVersion=PROTOCOL, capabilities={'tools': {}})
        else:
            answer = self.server.answers.pop(0) if self.server.answers else None
            if answer is None:  # Lost connection after dispatch
                return
            if isinstance(answer, str):
                reply['result'] = dict(isError=True, content=[dict(type='text', text=answer)])
            else:
                reply['result'] = dict(content=[dict(type='text', text=json.dumps(answer))])
        self.send_response(200)
        self.send_header('Content-Type', self.server.content_type)
        self.end_headers()
        body = json.dumps(reply).encode()
        if self.server.content_type == 'text/event-stream':
            body = b'data: {"method":"notifications/progress"}\n\ndata: ' + body + b'\n\n'
        self.wfile.write(body)


class SlicerTest(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(('127.0.0.1', 0), Handler)
        self.server.auth = True
        self.server.content_type = 'application/json'
        self.server.info = dict(name='prusaslicer', version='3.0.0-beta1')
        self.server.requests = []
        self.server.answers = [READY, {'object_ids': [19]}]
        worker = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_port
        self.config = {'prusaslicer_port': self.port}
        self.stop = threading.Event()
        self.store = self.enterContext(patch.object(slicer, 'saved_key', return_value=KEY))
        self.launch = self.enterContext(patch.object(slicer, 'launch'))
        self.model = str(Path(self.enterContext(tempfile.TemporaryDirectory())) / 'Block Ø6.3mf')

    def send(self, key=''):
        return slicer.send_model(self.model, self.config, key, self.stop)

    def calls(self):
        return [req['params'] for _, _, req in self.server.requests if req['method'] == 'tools/call']

    def test_authenticated_import_keeps_original_units_and_uses_selected_bed(self):
        self.assertIsNone(self.send(KEY))
        self.launch.assert_not_called()
        self.store.assert_called_once_with(self.port, KEY)
        self.assertEqual(self.calls(), [
            {'name': 'get_state', 'arguments': {}},
            {'name': 'import_models', 'arguments': {'paths': [self.model], 'convert_units': False}},
        ])
        self.assertEqual([req['method'] for _, _, req in self.server.requests],
                         ['initialize', 'initialize', 'notifications/initialized', 'tools/call', 'tools/call'])
        for path, headers, req in self.server.requests[1:]:
            self.assertEqual(path, '/mcp')
            self.assertEqual(headers['Authorization'], 'Bearer ' + KEY)
            self.assertNotIn(KEY, str(req))
            if req['method'] != 'initialize':
                self.assertEqual(headers['MCP-Protocol-Version'], PROTOCOL)
            if req['method'] == 'notifications/initialized':
                self.assertNotIn('id', req)

    def test_client_identifies_the_installed_add_in(self):
        manifest = Path(slicer.__file__).with_name('STLOrientExport.manifest')
        metadata = json.loads(manifest.read_text())
        self.send(KEY)
        clients = [request['params']['clientInfo'] for _, _, request in self.server.requests
                   if request['method'] == 'initialize']
        self.assertTrue(clients)
        for client in clients:
            self.assertEqual(client, {'name': metadata['id'], 'version': metadata['version']})

    def test_saved_key_is_only_read_for_the_configured_port(self):
        self.send()
        self.store.assert_called_once_with(self.port)

    def test_streamed_reply_uses_the_result_after_progress(self):
        self.server.content_type = 'text/event-stream'
        self.assertIsNone(self.send())
        self.assertEqual(len(self.calls()), 2)

    def test_read_failure_can_be_bypassed_by_pasting_the_key(self):
        self.store.side_effect = OSError('cannot read')
        with self.assertRaises(ExportError) as error:
            self.send()
        self.assertEqual(str(error.exception), message('key_read_failed'))
        self.assertFalse(self.calls())
        self.store.side_effect = None
        self.send(KEY)
        self.store.assert_called_with(self.port, KEY)

    def test_no_key_goes_to_a_server_that_does_not_require_one(self):
        self.server.auth = False
        self.send(KEY)
        self.store.assert_not_called()
        self.assertTrue(all('Authorization' not in h for _, h, _ in self.server.requests))

    def test_bad_key_is_never_saved_or_shown(self):
        for value in ('wrong', 'invalid\r\nheader'):
            with self.assertRaises(ExportError) as error:
                self.send(value)
            self.assertEqual(str(error.exception), message('slicer_key'))
        self.store.assert_not_called()
        self.assertEqual(self.calls(), [])

    def test_no_import_if_key_is_missing(self):
        self.store.return_value = ''
        with self.assertRaisesRegex(ExportError, 'API key'):
            self.send()
        self.assertEqual(self.calls(), [])

    def test_store_failure_after_success_is_a_warning(self):
        self.store.side_effect = OSError('unavailable')
        self.assertEqual(self.send(KEY), message('key_save_failed'))
        self.assertEqual(len(self.calls()), 2)

    def test_wrong_app_or_version_stops_before_tools(self):
        for name, version in [('another', '3.0.0-beta1'), ('prusaslicer', '3.0.0-alpha15'),
                              ('prusaslicer', '2.9.8'), ('prusaslicer', 'unknown')]:
            self.server.info.update(name=name, version=version)
            with self.assertRaisesRegex(ExportError, '3.0.0-beta1'):
                self.send(KEY)
        self.store.assert_not_called()
        self.assertEqual(self.calls(), [])

    def test_open_dialog_or_no_bed_stops_before_import(self):
        for state, key in [(dict(READY, open_modal_dialog='Preferences'), 'slicer_dialog'),
                           (dict(READY, printer_groups=[]), 'slicer_bed')]:
            self.server.answers = [state]
            with self.assertRaises(ExportError) as error:
                self.send(KEY)
            self.assertEqual(str(error.exception), message(key))
        self.assertEqual([call['name'] for call in self.calls()], ['get_state', 'get_state'])
        self.store.assert_not_called()

    def test_waits_for_loading_and_follows_operation_without_a_second_import(self):
        self.server.answers = [dict(READY, open_modal_dialog='LoadingProgress'), READY,
                               {'status': 'running', 'operation_id': 27}, {'object_ids': [1, 2]}]
        self.send()
        self.assertEqual([call['name'] for call in self.calls()],
                         ['get_state', 'get_state', 'import_models', 'get_operation_status'])
        self.assertEqual(self.calls()[-1]['arguments'], {'operation_id': 27})

    def test_dropped_or_inconclusive_import_is_not_repeated(self):
        for answer in (None, {}, {'object_ids': []}):
            self.server.answers = [READY, answer]
            with self.assertRaises(ExportError) as error:
                self.send(KEY)
            self.assertEqual(str(error.exception), message('slicer_unconfirmed'))
        self.assertEqual(sum(call['name'] == 'import_models' for call in self.calls()), 3)
        self.store.assert_not_called()
        self.launch.assert_not_called()

    def test_tool_error_does_not_echo_the_key(self):
        self.server.answers = [READY, 'Invalid model ' + KEY]
        with self.assertRaisesRegex(ExportError, 'Invalid model') as error:
            self.send()
        self.assertNotIn(KEY, str(error.exception))

    def test_partial_import_surfaces_the_warning_without_resending(self):
        self.server.answers = [READY, {'object_ids': [22], 'messages': [
            {'kind': 'question', 'text': 'Convert units?'},
            {'kind': 'warning', 'text': 'Skipped one mesh ' + KEY},
        ]}]
        self.assertEqual(self.send(KEY), message('slicer_warning', reason='Skipped one mesh ***'))
        self.store.assert_called_once_with(self.port, KEY)
        self.assertEqual(len(self.calls()), 2)

    def test_loading_timeout_stops_before_import(self):
        self.server.answers = [dict(READY, open_modal_dialog='LoadingProgress')]
        with patch.object(slicer, 'STARTUP_SECONDS', 0), self.assertRaises(ExportError) as error:
            self.send(KEY)
        self.assertEqual(str(error.exception), message('slicer_loading'))
        self.assertEqual(len(self.calls()), 1)
        self.store.assert_not_called()

    def test_invalid_port_does_not_access_server_or_credentials(self):
        for port in (0, -1, 65536, 'remote.example', True):
            self.config['prusaslicer_port'] = port
            with self.assertRaisesRegex(ExportError, 'port'):
                self.send()
        self.assertFalse(self.server.requests)
        self.store.assert_not_called()


class StartupTest(unittest.TestCase):
    def test_macos_opens_newest_supported_app_without_a_document(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for version in ('3.0.0-alpha9', '3.0.0-beta1', '3.0.0-beta2'):
            app = root / f'PrusaSlicer-{version}.app'
            (app / 'Contents').mkdir(parents=True)
            info = dict(CFBundleVersion='PrusaSlicer-' + version, CFBundleExecutable='PrusaSlicer')
            (app / 'Contents/Info.plist').write_bytes(plistlib.dumps(info))
        with patch.object(slicer.sys, 'platform', 'darwin'), patch.object(slicer.subprocess, 'run') as run, \
                patch.object(Path, 'glob', return_value=list(root.iterdir())):
            slicer.launch('')
        run.assert_called_once_with(['/usr/bin/open', '-a', str(app)], check=True, timeout=10)

    def test_windows_finds_portable_version_or_uses_configured_path(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        app = root / 'Programs' / 'PrusaSlicer-3.0.0-beta1' / 'PrusaSlicer.exe'
        app.parent.mkdir(parents=True)
        app.touch()
        custom = root / 'Custom Folder' / 'PrusaSlicer.exe'
        custom.parent.mkdir()
        custom.touch()
        with patch.object(slicer.sys, 'platform', 'win32'), patch.object(os, 'startfile', create=True) as start, \
                patch.dict(os.environ, LOCALAPPDATA=str(root), ProgramFiles=str(root / 'empty')):
            slicer.launch('')
            start.assert_called_once_with(str(app), arguments='--single-instance')
            slicer.launch(str(custom))
            start.assert_called_with(str(custom), arguments='--single-instance')
            with self.assertRaisesRegex(ExportError, 'prusaslicer_path'):
                slicer.launch('relative.exe')
            self.assertEqual(start.call_count, 2)

    def test_launches_once_without_a_model_and_waits_until_ready(self):
        client = Mock()
        client.initialize.side_effect = [ConnectionRefusedError, ConnectionRefusedError, None]
        client.bed_ready.return_value = True
        stopped = Mock()
        stopped.is_set.return_value = False
        with patch.object(slicer, 'PrusaSlicer', return_value=client), patch.object(slicer, 'launch') as launch:
            slicer.send_model('part.stl', {'prusaslicer_path': '/some/app'}, '', stopped)
        launch.assert_called_once_with('/some/app')
        client.import_model.assert_called_once_with('part.stl')
        self.assertEqual(stopped.wait.call_count, 2)

    def test_offline_or_stopped_addin_does_not_import(self):
        client = Mock(port=DEFAULT_PORT)
        client.initialize.side_effect = ConnectionRefusedError
        with patch.object(slicer, 'PrusaSlicer', return_value=client), patch.object(slicer, 'launch') as launch, \
                patch.object(slicer, 'STARTUP_SECONDS', 0):
            stopped = threading.Event()
            with self.assertRaisesRegex(ExportError, str(DEFAULT_PORT)):
                slicer.send_model('part.stl', {}, '', stopped)
            stopped.set()
            slicer.send_model('part.stl', {}, '', stopped)
        launch.assert_called_once()
        client.import_model.assert_not_called()

    def test_beta1_and_newer(self):
        for version in ('3.0.0-beta1+mac', '3.0.0-beta10', '3.0.0-rc1', '3.0.0', '3.10.0', '4.0.0'):
            self.assertGreaterEqual(version_number(version), MIN_VERSION)
        for version in ('2.9.8', '3.0.0-alpha15', '3.0.0-beta0'):
            self.assertLess(version_number(version), MIN_VERSION)
