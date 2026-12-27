# ABOUTME: Reads saved STL and 3MF files for the tests and measures the part inside, using none of the
# ABOUTME: add-in's own code, so that a mistake there cannot hide itself. Lengths are millimetres.
import io
import struct
import zipfile
from typing import NamedTuple
from xml.etree import ElementTree

STL_HEADER_BYTES = 84
MODEL_FILE = '3D/3dmodel.model'
CORE = '{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
MATERIAL = '{http://schemas.microsoft.com/3dmanufacturing/material/2015/02}'
MILLIMETRES_IN = {'millimeter': 1, 'centimeter': 10, 'meter': 1000, 'inch': 25.4, 'foot': 304.8}
RESTING_TOLERANCE_MM = 0.001


class Facet(NamedTuple):
    normal: tuple
    corners: tuple
    attribute: int


class Solid(NamedTuple):
    name: str
    colour: str
    triangles: list


def stl_facets(data):
    """The facets of a binary STL."""
    return [Facet(values[0:3], (values[3:6], values[6:9], values[9:12]), values[12])
            for values in struct.iter_unpack('<12fH', data[STL_HEADER_BYTES:])]


def solids_in_3mf(data):
    """One Solid per object in a 3MF, in file order."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        model = ElementTree.fromstring(archive.read(MODEL_FILE))
    unit = MILLIMETRES_IN[model.get('unit')]
    colours = {group.get('id'): [colour.get('color') for colour in group]
               for group in model.iter(MATERIAL + 'colorgroup')}
    solids = []
    for item in model.iter(CORE + 'object'):
        points = [tuple(unit * float(vertex.get(axis)) for axis in 'xyz') for vertex in item.iter(CORE + 'vertex')]
        triangles = [tuple(points[int(triangle.get(corner))] for corner in ('v1', 'v2', 'v3'))
                     for triangle in item.iter(CORE + 'triangle')]
        solids.append(Solid(item.get('name'), colours[item.get('pid')][int(item.get('pindex'))], triangles))
    return solids


def extents(triangles):
    """((min x, max x), (min y, max y), (min z, max z))"""
    return tuple((min(values), max(values)) for values in zip(*(point for triangle in triangles for point in triangle)))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def volume(triangles):
    """Enclosed volume in mm³. A mirrored part, whose triangles face inwards, gives a negative one."""
    return sum(sum(p * q for p, q in zip(a, cross(b, c))) for a, b, c in triangles) / 6


def resting_area(triangles):
    """Area in mm² of the triangles that point down and lie at Z=0."""
    total = 0
    for a, b, c in triangles:
        doubled_area = cross([q - p for p, q in zip(a, b)], [q - p for p, q in zip(a, c)])
        if doubled_area[2] < 0 and all(abs(point[2]) <= RESTING_TOLERANCE_MM for point in (a, b, c)):
            total -= doubled_area[2] / 2
    return total
