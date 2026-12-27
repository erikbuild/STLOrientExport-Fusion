# ABOUTME: Turns the triangles in the STL and 3MF files Fusion writes, leaving everything else in them as
# ABOUTME: it is, and saves the result without risking the file it replaces.
import io
import os
import re
import struct
import zipfile

from .messages import ExportError, message
from .turning import turned_direction, turned_point

STL_HEADER_BYTES = 84
FACET = struct.Struct('<12fH')  # the normal, three corners and an attribute

MODEL_FILE = '3D/3dmodel.model'
NUMBER = rb'(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)'
VERTEX = re.compile(rb'<vertex x="' + NUMBER + rb'" y="' + NUMBER + rb'" z="' + NUMBER + rb'"')
UNIT = re.compile(rb'<model\b[^>]*\sunit="(\w+)"')
MILLIMETRES_IN = {b'millimeter': 1, b'centimeter': 10, b'meter': 1000, b'inch': 25.4, b'foot': 304.8}
PLACED_SEPARATELY = re.compile(rb'<item\b[^>]*\stransform=|<components\b')


def turned_stl(data, turn):
    """The binary STL data with its facets turned."""
    count = int.from_bytes(data[80:STL_HEADER_BYTES], 'little')
    if count == 0 or len(data) != STL_HEADER_BYTES + count * FACET.size:
        raise ExportError(message('unexpected_export'))
    turned = bytearray(data)
    offsets = range(STL_HEADER_BYTES, len(data), FACET.size)
    for offset, facet in zip(offsets, FACET.iter_unpack(data[STL_HEADER_BYTES:])):
        FACET.pack_into(turned, offset, *turned_direction(turn, facet[0:3]), *turned_point(turn, facet[3:6]),
                        *turned_point(turn, facet[6:9]), *turned_point(turn, facet[9:12]), facet[12])
    return bytes(turned)


def turned_3mf(data, turn):
    """The 3MF data with its vertices turned. The turn goes into the coordinates, so there is no
    separate rotation that a slicer could reset."""
    turned = io.BytesIO()
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(turned, 'w') as target:
            model = turned_model(source.read(MODEL_FILE), turn)
            for member in source.infolist():
                content = model if member.filename == MODEL_FILE else source.read(member)
                member.extra = b''  # Fusion repeats the member's old size and position here
                target.writestr(member, content)
    except (zipfile.BadZipFile, KeyError) as error:  # not a zip file, or one without a model
        raise ExportError(message('unexpected_export')) from error
    return turned.getvalue()


def turned_model(model, turn):
    """The model text of a 3MF with its vertices turned, in the design's units as Fusion wrote it.
    Refuses a layout in which that would not put the part where the turn says: an unknown unit, parts
    placed separately, or unknown vertices."""
    unit = UNIT.search(model)
    if not unit or unit[1] not in MILLIMETRES_IN or PLACED_SEPARATELY.search(model):
        raise ExportError(message('unexpected_export'))
    turn = turn._replace(lift=turn.lift / MILLIMETRES_IN[unit[1]])
    turned, count = VERTEX.subn(
        lambda vertex: b'<vertex x="%.6f" y="%.6f" z="%.6f"' % turned_point(turn, map(float, vertex.groups())), model)
    if count == 0 or count != model.count(b'<vertex '):
        raise ExportError(message('unexpected_export'))
    return turned


def save_turned(source, target, turn):
    """Saves the STL or 3MF at source, turned, as target. If anything goes wrong, a file that is
    already there stays as it was."""
    with open(source, 'rb') as file:
        data = file.read()
    turned = turned_stl(data, turn) if source.endswith('.stl') else turned_3mf(data, turn)
    unfinished = target + '.part'
    try:
        with open(unfinished, 'wb') as file:
            file.write(turned)
        os.replace(unfinished, target)
    except OSError as error:
        if os.path.exists(unfinished):
            os.remove(unfinished)
        raise ExportError(message('save_failed', name=os.path.basename(target), reason=error.strerror)) from error
