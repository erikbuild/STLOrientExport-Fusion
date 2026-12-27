# ABOUTME: Works out the smallest turn that lays a flat face on Z=0, and applies it to points and
# ABOUTME: directions. Lengths are millimetres.
import math
from typing import NamedTuple

VERTICAL = 1e-9


class Turn(NamedTuple):
    """A rotation, as three rows of three, and the millimetres to add to Z after it."""
    rows: tuple
    lift: float


def face_down(normal, point):
    """The smallest turn that points a face's outward unit normal straight down and puts the face,
    given by any point on it, at Z=0. X and Y are not moved."""
    x, y, z = normal
    sideways = math.hypot(x, y)
    if sideways < VERTICAL:  # straight down stays as it is, straight up flips around X
        flip = 1.0 if z < 0 else -1.0
        rows = ((1.0, 0.0, 0.0), (0.0, flip, 0.0), (0.0, 0.0, flip))
    else:
        u, v, cosine = -y / sideways, x / sideways, -z  # the turn's axis is (u, v, 0)
        rest = 1 - cosine
        rows = ((cosine + rest * u * u, rest * u * v, sideways * v),
                (rest * u * v, cosine + rest * v * v, -sideways * u),
                (-sideways * v, sideways * u, cosine))
    return Turn(rows, -turned_direction(Turn(rows, 0.0), point)[2])


def turned_direction(turn, direction):
    x, y, z = direction
    (a, b, c), (d, e, f), (g, h, i) = turn.rows
    return (a * x + b * y + c * z, d * x + e * y + f * z, g * x + h * y + i * z)


def turned_point(turn, point):
    x, y, z = turned_direction(turn, point)
    return (x, y, z + turn.lift)
