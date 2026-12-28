# ABOUTME: Talks to PrusaSlicer's local MCP server. Checks the selected bed and waits for the
# ABOUTME: import to finish so the temporary file can be removed without racing the slicer.
import http.client
import json
import re
import time

from .messages import ExportError, message

PROTOCOL = '2025-11-25'
DEFAULT_PORT = 16193
MAX_REPLY = 4 * 1024 * 1024
IMPORT_SECONDS = 300


def version_number(version):
    """A sortable PrusaSlicer version, or None for an unrecognised version."""
    match = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)(\d+))?(?:\+.+)?', version)
    if not match:
        return None
    major, minor, patch, stage, number = match.groups()
    return (int(major), int(minor), int(patch), ('alpha', 'beta', 'rc', None).index(stage), int(number or 0))


MIN_VERSION = version_number('3.0.0-beta1')


class KeyRequired(ExportError):
    def __init__(self):
        super().__init__(message('slicer_key'))


class PrusaSlicer:
    def __init__(self, port):
        self.port = port
        self.key = ''
        self.request_id = 0

    def _post(self, method, params, timeout=5):
        # A direct loopback connection keeps the key away from proxies and never follows redirects.
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
        if self.key:
            headers['Authorization'] = 'Bearer ' + self.key
        if method != 'initialize':
            headers['MCP-Protocol-Version'] = PROTOCOL
        request = {'jsonrpc': '2.0', 'method': method, 'params': params}
        notification = method == 'notifications/initialized'
        if not notification:
            self.request_id += 1
            request['id'] = self.request_id

        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=timeout)
        try:
            connection.request('POST', '/mcp', json.dumps(request).encode(), headers)
            with connection.getresponse() as response:
                if response.status == 401 and response.getheader('WWW-Authenticate', '').lower().startswith('bearer'):
                    raise KeyRequired()
                if notification and response.status == 202:
                    return
                if response.status != 200:
                    raise ValueError('MCP HTTP error')
                body = response.read(MAX_REPLY + 1)
                if len(body) > MAX_REPLY:
                    raise ValueError('MCP response too large')
                if response.getheader('Content-Type', '').startswith('text/event-stream'):
                    # PrusaSlicer sends one data line per message, finishing with the JSON-RPC reply.
                    body = next(line[5:] for line in reversed(body.splitlines()) if line.startswith(b'data:'))
        finally:
            connection.close()
        reply = json.loads(body)
        if reply.get('jsonrpc') != '2.0' or reply.get('id') != self.request_id:
            raise ValueError('Unexpected MCP response')
        if 'error' in reply:
            self._error(reply['error']['message'])
        return reply['result']

    def _redacted(self, reason):
        return (reason.replace(self.key, '***') if self.key else reason)[:500]

    def _error(self, reason):
        raise ExportError(message('slicer_error', reason=self._redacted(reason)))

    def initialize(self):
        result = self._post('initialize', {
            'protocolVersion': PROTOCOL, 'capabilities': {},
            'clientInfo': {'name': 'STLOrientExport', 'version': '1.1.0'},
        })
        server = result['serverInfo']
        version = version_number(server['version'])
        if server['name'] != 'prusaslicer' or not version or version < MIN_VERSION:
            raise ExportError(message('slicer_version'))
        if result['protocolVersion'] != PROTOCOL:
            raise ExportError(message('slicer_protocol'))
        self._post('notifications/initialized', {})

    def _call(self, name, timeout, **arguments):
        result = self._post('tools/call', {'name': name, 'arguments': arguments}, timeout)
        text = result['content'][0]['text']
        if result.get('isError'):
            self._error(text)
        return json.loads(text)

    def bed_ready(self):
        state = self._call('get_state', 10)
        dialog = state['open_modal_dialog']
        if dialog == 'LoadingProgress':
            return False
        if dialog is not None:
            raise ExportError(message('slicer_dialog'))
        if not any(bed['is_selected'] for group in state['printer_groups'] for bed in group['beds']):
            raise ExportError(message('slicer_bed'))
        return True

    def import_model(self, path):
        # Once dispatched, never repeat import_models, even if the response was lost.
        deadline = time.monotonic() + IMPORT_SECONDS
        result = self._call('import_models', 110, paths=[path], convert_units=False)
        while result.get('status') == 'running':
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError()
            result = self._call('get_operation_status', min(110, remaining), operation_id=result['operation_id'])
        if not isinstance(result.get('object_ids'), list) or not result['object_ids']:
            raise ExportError(message('slicer_unconfirmed'))
        # The MCP server records dialogs instead of showing them. Unit guesses were
        # declined above, but a partially loaded mesh still deserves a warning.
        warnings = [item['text'] for item in result.get('messages', [])
                    if item['kind'] in ('warning', 'error')]
        if warnings:
            return message('slicer_warning', reason=self._redacted('\n'.join(warnings)))
