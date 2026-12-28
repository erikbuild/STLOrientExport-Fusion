# ABOUTME: Unit tests for the add-in's copy: every label and message reads exactly as agreed, and an
# ABOUTME: unknown key is an error.
import unittest

from STLOrientExport.messages import message

COPY = {
    'command_name': 'Export Face Down',
    'export_button': 'Export',
    'face_label': 'Bottom face',
    'include_label': 'Include',
    'format_label': 'Format',
    'refinement_label': 'Refinement',
    'destination_label': 'Destination',
    'save_to_file': 'File',
    'prusaslicer': 'PrusaSlicer3',
    'slicer_setup': 'PrusaSlicer setup',
    'slicer_help': 'In PrusaSlicer, enable MCP in Preferences › Services. '
                   'Paste the key once, then leave it blank.',
    'slicer_failed': 'Couldn’t send the part to PrusaSlicer. Check PrusaSlicer setup or select File.',
    'api_key': 'API key',
    'this_body': 'This body',
    'whole_component': 'Whole component',
    'stl': 'STL',
    '3mf': '3MF',
    'high': 'High',
    'medium': 'Medium',
    'low': 'Low',
    'command_tooltip': 'Lay a part on the face you pick and save it or send it to PrusaSlicer.',
    'pick_face': 'Pick a flat face on a solid body. The part will lie on it.',
    'include_tooltip': 'Whole component takes everything visible in it. '
                       'For a body at the top level, that is the whole design.',
    'refinement_tooltip': 'How closely the triangles follow curves, as in Fusion\'s own export.',
    'export_failed': 'Fusion couldn\'t export this part. Nothing was saved.',
    'unexpected_export': 'Fusion wrote a file this add-in can\'t turn. Nothing was saved.',
}


class MessagesTest(unittest.TestCase):
    def test_labels_and_fixed_messages(self):
        for key, copy in COPY.items():
            with self.subTest(key):
                self.assertEqual(message(key), copy)

    def test_messages_that_name_something(self):
        self.assertEqual(message('below_face', depth=3),
                         '3.00 mm of this part is below the face you picked, so it won\'t rest on that face.')
        self.assertEqual(message('file_type', format='STL', extension='.stl'), 'STL files (*.stl)')
        self.assertEqual(message('replace_file', name='lid.stl'), 'lid.stl already exists. Replace it?')
        self.assertEqual(message('save_failed', name='lid.stl', reason='Permission denied'),
                         'lid.stl couldn\'t be saved: Permission denied.')
        self.assertEqual(message('unexpected_error', details='Traceback'),
                         'Export Face Down stopped because of an unexpected error:\nTraceback')

    def test_unknown_key_is_an_error(self):
        with self.assertRaises(KeyError):
            message('no_such_message')
