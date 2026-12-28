# ABOUTME: All the text people read in Export Face Down, and the error that carries it to them when an
# ABOUTME: export fails.
TEMPLATES = {
    'command_name': 'Export Face Down',
    'command_tooltip': 'Lay a part on the face you pick and save it or send it to PrusaSlicer.',
    'export_button': 'Export',
    'face_label': 'Bottom face',
    'pick_face': 'Pick a flat face on a solid body. The part will lie on it.',
    'include_label': 'Include',
    'include_tooltip': 'Whole component takes everything visible in it. '
                       'For a body at the top level, that is the whole design.',
    'this_body': 'This body',
    'whole_component': 'Whole component',
    'format_label': 'Format',
    'stl': 'STL',
    '3mf': '3MF',
    'destination_label': 'Destination',
    'save_to_file': 'File',
    'prusaslicer': 'PrusaSlicer3',
    'destination_unavailable': 'Choose File or PrusaSlicer3 in Destination before exporting. '
                               'If the buttons are missing, check that destination.html is installed.',
    'destination_tooltip': 'PrusaSlicer adds the part to the selected bed and keeps the current print settings.',
    'slicer_setup': 'PrusaSlicer setup',
    'slicer_help': 'In PrusaSlicer, enable MCP in Preferences › Services. '
                   'Paste the key once, then leave it blank.',
    'api_key': 'API key',
    'api_key_tooltip': 'The key is saved in macOS Keychain or Windows Credential Manager after a successful import. '
                       'Paste a new key here to replace it.',
    'sending': 'Sending {name} to PrusaSlicer…',
    'sent': 'Added {name} to PrusaSlicer.',
    'slicer_busy': 'Another export to PrusaSlicer is in progress. Please wait for it to finish.',
    'slicer_loading': 'PrusaSlicer is still loading. Wait for it to finish and export again.',
    'slicer_version': 'This destination needs PrusaSlicer 3.0.0-beta1 or newer.',
    'slicer_port': 'Set prusaslicer_port in config.json to the MCP port in PrusaSlicer Preferences (1024–65535).',
    'slicer_start': 'Couldn’t start PrusaSlicer 3. Open it yourself or set prusaslicer_path in config.json.',
    'slicer_offline': 'Can’t connect to PrusaSlicer on port {port}. In Preferences, enable the MCP server '
                      'and check its port. Close any startup dialogs and try again.',
    'slicer_key': 'Check the API key in PrusaSlicer Preferences. Paste it into PrusaSlicer setup and export again.',
    'key_read_failed': 'Couldn’t read the saved API key. Paste the key into PrusaSlicer setup and try again.',
    'key_save_failed': 'The part was imported, but the API key couldn’t be saved. '
                       'Paste it again the next time you export.',
    'slicer_protocol': 'PrusaSlicer didn’t return a valid MCP response. Check the MCP port and slicer version.',
    'slicer_dialog': 'Finish the open dialog in PrusaSlicer and export again.',
    'slicer_bed': 'Select a print bed in PrusaSlicer and export again.',
    'slicer_error': 'PrusaSlicer couldn’t complete the request. {reason}',
    'slicer_warning': 'PrusaSlicer imported the part with a warning.\n{reason}',
    'slicer_unconfirmed': 'PrusaSlicer didn’t confirm the import. Check the bed before exporting again.',
    'slicer_failed': 'Couldn’t send the part to PrusaSlicer. Check PrusaSlicer setup or select File.',
    'file_type': '{format} files (*{extension})',
    'refinement_label': 'Refinement',
    'refinement_tooltip': 'How closely the triangles follow curves, as in Fusion\'s own export.',
    'high': 'High',
    'medium': 'Medium',
    'low': 'Low',
    'below_face': '{depth:.2f} mm of this part is below the face you picked, so it won\'t rest on that face.',
    'replace_file': '{name} already exists. Replace it?',
    'export_failed': 'Fusion couldn\'t export this part. Nothing was saved.',
    'unexpected_export': 'Fusion wrote a file this add-in can\'t turn. Nothing was saved.',
    'save_failed': '{name} couldn\'t be saved: {reason}.',
    'unexpected_error': 'Export Face Down stopped because of an unexpected error:\n{details}',
}


class ExportError(Exception):
    """An export that failed for a reason worth telling. Its text is ready to show."""


def message(key, **values):
    return TEMPLATES[key].format(**values)
