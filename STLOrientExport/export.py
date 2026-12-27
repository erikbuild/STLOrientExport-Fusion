# ABOUTME: The Fusion side of an export: reads the picked face, measures what lies below it, and has
# ABOUTME: Fusion write the part to a temporary file, which is then saved turned onto that face.
import os
import tempfile

import adsk.core
import adsk.fusion

from .file_names import part_name, safe_file_name, with_extension
from .mesh_files import save_turned
from .messages import ExportError, message
from .turning import face_down

MM_PER_CM = 10


def suggested_file_name(face, whole_component, extension):
    component = face.body.parentComponent
    body_name = None if whole_component else face.body.name
    return with_extension(safe_file_name(part_name(body_name, container_name(component))), extension)


def depth_below(face, whole_component):
    """How far the part reaches past face, in mm. 0.0 when nothing does."""
    bodies = visible_bodies(picked_part(face, True)) if whole_component else [face.body]
    return max([0.0] + [MM_PER_CM * reach_past(face, body) for body in bodies])


def export_face_down(face, whole_component, extension, refinement, target):
    """Saves the part as target, turned so that face lies on Z=0."""
    with tempfile.TemporaryDirectory() as folder:
        as_modelled = os.path.join(folder, 'part' + extension)
        write_with_fusion(picked_part(face, whole_component), as_modelled, refinement)
        save_turned(as_modelled, target, turn_onto(face))


def container_name(component):
    """The component's name. The root component of a design goes by the design's name."""
    design = component.parentDesign
    return design.parentDocument.name if component == design.rootComponent else component.name


def picked_part(face, whole_component):
    """The body that face was picked on, or the occurrence of its component. A body at the top level
    has no occurrence, and there the whole component is the whole design."""
    if whole_component:
        return face.assemblyContext or face.body.parentComponent
    return face.body


def visible_bodies(part):
    """The visible bodies in a component or an occurrence, with everything inside it."""
    component = adsk.fusion.Component.cast(part)
    bodies = [body for body in part.bRepBodies if body.isVisible]
    for occurrence in component.occurrences if component else part.childOccurrences:
        bodies += visible_bodies(occurrence)
    return bodies


def outward_normal(face):
    _, normal = face.evaluator.getNormalAtPoint(face.pointOnFace)
    normal.normalize()
    return normal


def reach_past(face, body):
    """How far body reaches past face, in cm, from the box around it that is square to face."""
    plane = adsk.core.Plane.cast(face.geometry)
    around = adsk.core.Application.get().measureManager.getOrientedBoundingBox(
        body, plane.uDirection, plane.vDirection)
    return face.pointOnFace.vectorTo(around.centerPoint).dotProduct(outward_normal(face)) + around.height / 2


def turn_onto(face):
    """The turn that lays face on Z=0 in an exported file. Fusion exports every part in its
    component's own coordinates, so that is where the face has to be read."""
    own_face = face.nativeObject or face
    point = [MM_PER_CM * value for value in own_face.pointOnFace.asArray()]
    return face_down(outward_normal(own_face).asArray(), point)


def write_with_fusion(part, path, refinement):
    """Has Fusion write part to path as modelled. STLs are in millimetres, 3MFs in the design's units."""
    manager = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct).exportManager
    if path.endswith('.stl'):
        options = manager.createSTLExportOptions(part, path)
        options.isBinaryFormat = True
        options.unitType = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    else:
        options = manager.createC3MFExportOptions(part, path)
    options.meshRefinement = refinement
    options.sendToPrintUtility = False
    if not manager.execute(options):
        raise ExportError(message('export_failed'))
