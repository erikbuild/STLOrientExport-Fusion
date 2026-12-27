# ABOUTME: Unit tests for turning saved files: triangles move with the turn and nothing else changes,
# ABOUTME: unfamiliar files are refused, and a failed save leaves the old file as it was.
import io
import math
import os
import re
import struct
import tempfile
import time
import unittest
import zipfile

from STLOrientExport.mesh_files import save_turned, turned_3mf, turned_stl
from STLOrientExport.messages import ExportError, message
from STLOrientExport.turning import face_down, turned_direction, turned_point
from tests.mesh_reading import MODEL_FILE, resting_area, solids_in_3mf, stl_facets, volume

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures')
SLOPE = face_down((0, 10 / math.sqrt(325), 15 / math.sqrt(325)), (0, 30, 0))  # lays Block's slope down


def contents(path):
    with open(path, 'rb') as file:
        return file.read()


STL = contents(os.path.join(FIXTURES, 'bracket.stl'))
THREE_MF = contents(os.path.join(FIXTURES, 'bracket.3mf'))
INCH_3MF = contents(os.path.join(FIXTURES, 'bracket_inch.3mf'))


def stl_triangles(data):
    return [facet.corners for facet in stl_facets(data)]


def triangles_in_3mf(data):
    return [triangle for solid in solids_in_3mf(data) for triangle in solid.triangles]


def members(data):
    """The name and content of each file inside a 3MF, in order."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return [(name, archive.read(name)) for name in archive.namelist()]


def without_vertices(data):
    return [(name, re.sub(rb'<vertex [^>]*>', b'', content)) for name, content in members(data)]


def archive_of(files):
    file = io.BytesIO()
    with zipfile.ZipFile(file, 'w') as archive:
        for name, content in files:
            archive.writestr(name, content)
    return file.getvalue()


def with_model_text_changed(old, new, count):
    """The 3MF fixture with old replaced in its model, count times or everywhere for -1."""
    changed = [(name, content.replace(old, new, count) if name == MODEL_FILE else content)
               for name, content in members(THREE_MF)]
    assert changed != members(THREE_MF)
    return archive_of(changed)


def in_units(unit):
    """The 3MF fixture with its numbers in another unit, which makes the part that much larger."""
    return with_model_text_changed(b'unit="millimeter"', b'unit="' + unit + b'"', 1)


class TurnedFilesTest(unittest.TestCase):
    def test_fixtures_hold_the_test_part(self):
        for data in (THREE_MF, INCH_3MF):
            solids = solids_in_3mf(data)
            self.assertEqual({solid.name for solid in solids}, {'Block', 'Pfosten Ø6', 'Body1'})
            self.assertGreater(len({solid.colour for solid in solids}), 1)
        for triangles in (stl_triangles(STL), triangles_in_3mf(THREE_MF), triangles_in_3mf(INCH_3MF)):
            self.assertAlmostEqual(volume(triangles), 5150, delta=5)
            self.assertAlmostEqual(resting_area(triangles), 553, delta=1)

    def test_stl_is_turned_and_nothing_else_changes(self):
        turned = turned_stl(STL, SLOPE)
        self.assertEqual(turned[:84], STL[:84])
        for old, new in zip(stl_facets(STL), stl_facets(turned), strict=True):
            self.assertEqual(new.attribute, old.attribute)
            self.assertLess(math.dist(new.normal, turned_direction(SLOPE, old.normal)), 1e-6)
            for before, after in zip(old.corners, new.corners):
                self.assertLess(math.dist(after, turned_point(SLOPE, before)), 1e-4)

    def test_3mf_is_turned_and_nothing_else_changes(self):
        files = {
            'millimetres': (THREE_MF, 1),
            'inches': (INCH_3MF, 25.4),
            'centimetres': (in_units(b'centimeter'), 10),
            'metres': (in_units(b'meter'), 1000),
            'feet': (in_units(b'foot'), 304.8),
        }
        for name, (data, unit_in_mm) in files.items():
            with self.subTest(name):
                turned = turned_3mf(data, SLOPE)
                self.assertEqual(without_vertices(turned), without_vertices(data))
                for old, new in zip(solids_in_3mf(data), solids_in_3mf(turned), strict=True):
                    for before, after in zip(old.triangles, new.triangles, strict=True):
                        for corner, turned_corner in zip(before, after):
                            self.assertLess(math.dist(turned_corner, turned_point(SLOPE, corner)), 2e-6 * unit_in_mm)

    def test_3mf_leaves_no_outdated_sizes_behind(self):
        # Fusion repeats each member's size and position in an extra field, which the turn makes wrong.
        with zipfile.ZipFile(io.BytesIO(turned_3mf(THREE_MF, SLOPE))) as archive:
            self.assertEqual({member.extra for member in archive.infolist()}, {b''})

    def test_picked_face_lies_at_zero(self):
        for before, after in ((stl_triangles(STL), stl_triangles(turned_stl(STL, SLOPE))),
                              (triangles_in_3mf(THREE_MF), triangles_in_3mf(turned_3mf(THREE_MF, SLOPE))),
                              (triangles_in_3mf(INCH_3MF), triangles_in_3mf(turned_3mf(INCH_3MF, SLOPE)))):
            self.assertAlmostEqual(resting_area(after), 360.56, delta=0.36)
            self.assertAlmostEqual(volume(after), volume(before), delta=volume(before) / 10000)

    def test_damaged_stls_are_refused(self):
        damaged = {
            'empty': b'',
            'text': b'solid lid\nendsolid lid\n',
            'cut short': STL[:-10],
            'no triangles': STL[:80] + struct.pack('<I', 0),
        }
        for name, data in damaged.items():
            with self.subTest(name), self.assertRaisesRegex(ExportError, re.escape(message('unexpected_export'))):
                turned_stl(data, SLOPE)

    def test_3mfs_with_another_layout_are_refused(self):
        unfamiliar = {
            'not a 3MF': b'not a zip',
            'no model': archive_of([('[Content_Types].xml', b'<Types/>')]),
            'placed item': with_model_text_changed(b'<item ', b'<item transform="1 0 0 0 1 0 0 0 1 5 0 0" ', 1),
            'components': with_model_text_changed(b'</resources>', b'<components/></resources>', 1),
            'a unit no Fusion design uses': in_units(b'micron'),
            'no unit': with_model_text_changed(b' unit="millimeter"', b'', 1),
            'one vertex written differently': with_model_text_changed(b'<vertex ', b'<vertex id="1" ', 1),
            'no vertices': with_model_text_changed(b'<vertex ', b'<point ', -1),
        }
        for name, data in unfamiliar.items():
            with self.subTest(name), self.assertRaisesRegex(ExportError, re.escape(message('unexpected_export'))):
                turned_3mf(data, SLOPE)

    def test_300_000_triangles_take_seconds(self):
        facets = STL[84:]
        copies = math.ceil(300_000 * 50 / len(facets))
        large = STL[:80] + struct.pack('<I', copies * len(facets) // 50) + facets * copies
        started = time.process_time()
        turned_stl(large, SLOPE)
        self.assertLess(time.process_time() - started, 5)


class SaveTurnedTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source_folder, self.folder = (os.path.join(folder.name, name) for name in ('source', 'saved'))
        os.mkdir(self.source_folder)
        os.mkdir(self.folder)

    def exported(self, extension, data):
        """A file as Fusion leaves it for the add-in to turn."""
        path = os.path.join(self.source_folder, 'export' + extension)
        with open(path, 'wb') as file:
            file.write(data)
        return path

    def test_save_writes_an_ordinary_file(self):
        ordinary = os.path.join(self.folder, 'ordinary')
        open(ordinary, 'w').close()
        for extension, data, turned in (('.stl', STL, turned_stl), ('.3mf', THREE_MF, turned_3mf)):
            with self.subTest(extension):
                target = os.path.join(self.folder, 'lid' + extension)
                save_turned(self.exported(extension, data), target, SLOPE)
                self.assertEqual(contents(target), turned(data, SLOPE))
                self.assertEqual(os.stat(target).st_mode, os.stat(ordinary).st_mode)
        self.assertEqual(sorted(os.listdir(self.folder)), ['lid.3mf', 'lid.stl', 'ordinary'])

    def test_failed_save_leaves_the_old_file(self):
        target = os.path.join(self.folder, 'lid.stl')
        with open(target, 'wb') as file:
            file.write(b'the old file')

        with self.assertRaises(ExportError) as refused:
            save_turned(self.exported('.stl', STL[:-10]), target, SLOPE)
        self.assertEqual(str(refused.exception), message('unexpected_export'))
        self.assertEqual(contents(target), b'the old file')
        self.assertEqual(os.listdir(self.folder), ['lid.stl'])

        os.chmod(self.folder, 0o500)
        self.addCleanup(os.chmod, self.folder, 0o700)
        with self.assertRaises(ExportError) as refused:
            save_turned(self.exported('.stl', STL), target, SLOPE)
        self.assertEqual(str(refused.exception), 'lid.stl couldn\'t be saved: Permission denied.')
        self.assertEqual(contents(target), b'the old file')
        self.assertEqual(os.listdir(self.folder), ['lid.stl'])

    def test_save_that_cannot_replace_the_target_leaves_nothing_behind(self):
        target = os.path.join(self.folder, 'lid.stl')
        os.mkdir(target)  # a file can't replace a folder, just as it can't replace a locked file
        with self.assertRaisesRegex(ExportError, 'lid.stl couldn\'t be saved: '):
            save_turned(self.exported('.stl', STL), target, SLOPE)
        self.assertEqual(os.listdir(self.folder), ['lid.stl'])
