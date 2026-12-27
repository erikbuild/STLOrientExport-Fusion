# ABOUTME: Unit tests for the turn that lays a face on Z=0: exact for faces square to the axes, the
# ABOUTME: smallest turn for slanted ones, and never stretched or mirrored.
import math
import unittest

from STLOrientExport.turning import face_down, turned_direction, turned_point


class FaceDownTest(unittest.TestCase):
    def test_faces_square_to_the_axes_give_exact_coordinates(self):
        cases = {  # outward normal, a point on the face, where (7, 11, 13) ends up
            'down': ((0, 0, -1), (1, 2, 3), (7, 11, 10)),
            'up': ((0, 0, 1), (1, 2, 18), (7, -11, 5)),
            'right': ((1, 0, 0), (20, 0, 0), (13, 11, 13)),
            'left': ((-1, 0, 0), (4, 0, 0), (-13, 11, 3)),
            'back': ((0, 1, 0), (0, 30, 0), (7, 13, 19)),
            'front': ((0, -1, 0), (0, 5, 0), (7, -13, 6)),
        }
        for name, (normal, point, expected) in cases.items():
            with self.subTest(name):
                self.assertEqual(turned_point(face_down(normal, point), (7, 11, 13)), expected)

    def test_slanted_face_takes_the_smallest_turn(self):
        point = (1, 2, 3)
        cases = {  # outward normal, the axis of the smallest turn, which stays where it is
            '30° off straight down': ((0, -0.5, -math.sqrt(0.75)), (1, 0, 0)),
            '30° off straight up': ((0.5, 0, math.sqrt(0.75)), (0, 1, 0)),
        }
        for name, (normal, axis) in cases.items():
            turn = face_down(normal, point)
            with self.subTest(name):
                self.assertLess(math.dist(turned_direction(turn, normal), (0, 0, -1)), 1e-12)
                self.assertLess(math.dist(turned_direction(turn, axis), axis), 1e-12)
                self.assertAlmostEqual(turned_point(turn, point)[2], 0, delta=1e-12)

    def test_faces_a_hair_off_vertical_are_neither_stretched_nor_spun(self):
        for tilt in (1e-10, 1e-8, 1e-6, 1e-4):
            for up in (1, -1):
                normal = (0.6 * math.sin(tilt), 0.8 * math.sin(tilt), up * math.cos(tilt))
                turn = face_down(normal, (0, 0, 0))
                a, b, c = turn.rows
                with self.subTest(tilt=tilt, up=up):
                    self.assertLess(math.dist(turned_direction(turn, normal), (0, 0, -1)), 1e-9)
                    self.assertLess(math.dist((math.hypot(*a), math.hypot(*b), math.sumprod(a, b)), (1, 1, 0)), 1e-12)
                    a_cross_b = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
                    self.assertLess(math.dist(a_cross_b, c), 1e-12)  # not mirrored
                    self.assertLess(math.dist(turned_direction(turn, (1, 0, 0)), (1, 0, 0)), 2 * tilt)  # not spun
