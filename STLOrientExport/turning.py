# ABOUTME: Works out the smallest turn that lays a flat face on Z=0, and applies it to points and
# ABOUTME: directions. Lengths are millimetres.
import math
from typing import NamedTuple

VERTICAL = 1e-9
NEARLY_UP = 1e-3  # 0.06°, to cover the noise in imported parts


class Turn(NamedTuple):
    """A rotation, as three rows of three, and the millimetres to add to Z after it."""
    rows: tuple
    lift: float


def face_down(normal, point):
    """The smallest turn that points a face's outward unit normal straight down and puts the face,
    given by any point on it, at Z=0. X and Y are not moved.

    From straight up, turning over is equally far in every direction. For a face that is only nearly
    there, noise would pick the direction and spin the part on the bed, so it flips around X first."""
    x, y, z = normal
    if z > 0 and math.hypot(x, y) < NEARLY_UP:
        rows = tuple((a, -b, -c) for a, b, c in smallest_rotation(x, -y, -z))
    else:
        rows = smallest_rotation(x, y, z)
    return Turn(rows, -turned_direction(Turn(rows, 0.0), point)[2])


def smallest_rotation(x, y, z):
    """The rows of the smallest rotation that points the unit vector (x, y, z) straight down."""
    sideways = math.hypot(x, y)
    if sideways < VERTICAL:
        return (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    u, v, cosine = -y / sideways, x / sideways, -z  # the rotation's axis is (u, v, 0)
    rest = 1 - cosine
    return ((cosine + rest * u * u, rest * u * v, sideways * v),
            (rest * u * v, cosine + rest * v * v, -sideways * u),
            (-sideways * v, sideways * u, cosine))


def turned_direction(turn, direction):
    x, y, z = direction
    (a, b, c), (d, e, f), (g, h, i) = turn.rows
    return (a * x + b * y + c * z, d * x + e * y + f * z, g * x + h * y + i * z)


def turned_point(turn, point):
    x, y, z = turned_direction(turn, point)
    return (x, y, z + turn.lift)
