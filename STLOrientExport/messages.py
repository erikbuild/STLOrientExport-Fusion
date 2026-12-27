# ABOUTME: All the text people read in Export Face Down, and the error that carries it to them when an
# ABOUTME: export fails.
TEMPLATES = {
    'command_name': 'Export Face Down',
    'command_tooltip': 'Save an STL or 3MF of a part, lying on the face you pick.',
    'export_button': 'Export',
    'face_label': 'Bottom face',
    'pick_face': 'Pick the flat face the part should lie on.',
    'include_label': 'Include',
    'include_tooltip': 'Whole component takes everything visible in it. '
                       'For a body at the top level, that is the whole design.',
    'this_body': 'This body',
    'whole_component': 'Whole component',
    'format_label': 'Format',
    'stl': 'STL',
    '3mf': '3MF',
    'file_type': '{format} files (*{extension})',
    'refinement_label': 'Refinement',
    'refinement_tooltip': 'How closely the triangles follow curves, as in Fusion\'s own export.',
    'high': 'High',
    'medium': 'Medium',
    'low': 'Low',
    'below_face': '{depth:.2f} mm of this part is below the face you picked, so it won\'t rest on that face.',
    'solid_body_only': 'Pick a flat face on a solid body.',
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
