# ABOUTME: Unit tests for the reader the other tests trust: it must measure a hand-made tetrahedron
# ABOUTME: correctly, and read its triangles, name and colour back from STL and 3MF bytes.
import io
import struct
import unittest
import zipfile

from tests.mesh_reading import Facet, Solid, extents, resting_area, solids_in_3mf, stl_facets, volume

# Corners (0,0,0), (6,0,0), (0,6,0) and (0,0,6): 36 mm³, standing on a base of 18 mm².
BASE = ((0, 0, 0), (0, 6, 0), (6, 0, 0))
SLANT = ((6, 0, 0), (0, 6, 0), (0, 0, 6))
TETRAHEDRON = [BASE, ((0, 0, 0), (0, 0, 6), (0, 6, 0)), ((0, 0, 0), (6, 0, 0), (0, 0, 6)), SLANT]

MODEL = '''<?xml version="1.0" encoding="utf-8"?>
<model xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" unit="millimeter"
 xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02">
<resources>
<m:colorgroup id="1"><m:color color="#C01010FF" /></m:colorgroup>
<m:colorgroup id="2"><m:color color="#000000FF" /><m:color color="#1010C0FF" /></m:colorgroup>
<object id="3" name="Lid" type="model" pid="1" pindex="0"><mesh><vertices>
<vertex x="0" y="0" z="0" /><vertex x="0" y="6.000000" z="0" /><vertex x="6.000000" y="0" z="0" />
</vertices><triangles><triangle v1="0" v2="1" v3="2" /></triangles></mesh></object>
<object id="4" name="Pfosten Ø6" type="model" pid="2" pindex="1"><mesh><vertices>
<vertex x="-1.500000" y="0" z="0.250000" /><vertex x="1" y="0" z="0" /><vertex x="0" y="1" z="0" />
</vertices><triangles><triangle v1="1" v2="2" v3="0" /></triangles></mesh></object>
</resources><build><item objectid="3" /><item objectid="4" /></build></model>'''


def three_mf(model):
    file = io.BytesIO()
    with zipfile.ZipFile(file, 'w') as archive:
        archive.writestr('3D/3dmodel.model', model)
    return file.getvalue()


def raised(triangles, height):
    return [tuple((x, y, z + height) for x, y, z in triangle) for triangle in triangles]


class MeshReadingTest(unittest.TestCase):
    def test_measures_the_tetrahedron(self):
        self.assertEqual(extents(TETRAHEDRON), ((0, 6), (0, 6), (0, 6)))
        self.assertAlmostEqual(volume(TETRAHEDRON), 36)
        self.assertAlmostEqual(resting_area(TETRAHEDRON), 18)

    def test_mirrored_part_has_negative_volume(self):
        mirrored = [tuple((-x, y, z) for x, y, z in triangle) for triangle in TETRAHEDRON]
        self.assertAlmostEqual(volume(mirrored), -36)

    def test_only_a_face_pointing_down_at_zero_rests(self):
        self.assertAlmostEqual(resting_area(raised(TETRAHEDRON, 0.0009)), 18)
        self.assertEqual(resting_area(raised(TETRAHEDRON, 0.0011)), 0)
        self.assertEqual(resting_area(raised(TETRAHEDRON, -0.0011)), 0)
        self.assertEqual(resting_area([BASE[::-1]]), 0)

    def test_reads_stl_facets(self):
        data = (b'header'.ljust(80) + struct.pack('<I', 2)
                + struct.pack('<12fH', 0, 0, -1, *BASE[0], *BASE[1], *BASE[2], 7)
                + struct.pack('<12fH', 0.5, 0.5, 0.25, *SLANT[0], *SLANT[1], *SLANT[2], 9))
        self.assertEqual(stl_facets(data), [Facet((0, 0, -1), BASE, 7), Facet((0.5, 0.5, 0.25), SLANT, 9)])

    def test_reads_names_colours_and_triangles_from_a_3mf(self):
        self.assertEqual(solids_in_3mf(three_mf(MODEL)), [
            Solid('Lid', '#C01010FF', [BASE]),
            Solid('Pfosten Ø6', '#1010C0FF', [((1, 0, 0), (0, 1, 0), (-1.5, 0, 0.25))])])

    def test_reads_a_3mf_in_millimetres_whatever_its_unit(self):
        for unit, length in (('millimeter', 6), ('inch', 152.4)):
            lid = solids_in_3mf(three_mf(MODEL.replace('"millimeter"', '"{}"'.format(unit))))[0]
            with self.subTest(unit):
                self.assertAlmostEqual(lid.triangles[0][1][1], length)
