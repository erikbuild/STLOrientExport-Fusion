# ABOUTME: Shared helpers for STLOrientExport's in-Fusion scripts: PASS/FAIL logging, the test part,
# ABOUTME: Fusion's own export for comparison, and a fresh loader for the add-in code under test.
import importlib
import importlib.machinery
import importlib.util
import io
import math
import os
import re
import sys
import traceback
import types
import zipfile
from typing import NamedTuple

import adsk.core
import adsk.fusion

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ADDIN_DIR = os.path.join(REPO_ROOT, 'STLOrientExport')
FIXTURES_DIR = os.path.join(REPO_ROOT, 'tests', 'unit', 'fixtures')
OUTPUT_DIR = os.path.join(REPO_ROOT, 'tests', 'fusion', 'output')

sys.path.insert(0, os.path.join(REPO_ROOT, 'tests'))
import mesh_reading  # noqa: E402
importlib.reload(mesh_reading)

EPSILON_CM = 1e-4
STOCK_PAINTS = ('Paint - Enamel', 'Plastic - Matte', 'Plastic - Glossy')

_results = []


def output_path(tag, name):
    """Where the script called tag keeps a file, so that it can be looked at after the run."""
    folder = os.path.join(OUTPUT_DIR, tag)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, name)


def begin(tag):
    """Starts the script's log, which goes to Text Commands and to log.txt in its output folder."""
    open(output_path(tag, 'log.txt'), 'w').close()
    log(tag, 'Fusion {}'.format(adsk.core.Application.get().version))


def log(tag, line):
    tagged = '[{}] {}'.format(tag, line)
    adsk.core.Application.get().log(tagged)
    with open(output_path(tag, 'log.txt'), 'a', encoding='utf-8') as file:
        file.write(tagged + '\n')


def finding(tag, number, action):
    """Logs what action returns as a finding, or the error it raised, and carries on."""
    try:
        log(tag, 'FINDING {} {}'.format(number, action()))
    except Exception:
        log(tag, 'FINDING {} RAISED:\n{}'.format(number, traceback.format_exc()))


def check(condition, label):
    _results.append((bool(condition), label))


def report(tag):
    failures = [label for ok, label in _results if not ok]
    for ok, label in _results:
        log(tag, '{} {}'.format('PASS' if ok else 'FAIL', label))
    log(tag, '==== {} passed, {} failed ===='.format(len(_results) - len(failures), len(failures)))
    _results.clear()


def cm(mm):
    return mm / 10.0


def new_design(app):
    """Opens a new design document with design history turned on."""
    app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    return design


def place(x_mm, y_mm, z_mm, degrees_about_x=0):
    """A placement that turns about X, then moves."""
    matrix = adsk.core.Matrix3D.create()
    matrix.setToRotation(math.radians(degrees_about_x), adsk.core.Vector3D.create(1, 0, 0),
                         adsk.core.Point3D.create(0, 0, 0))
    matrix.translation = adsk.core.Vector3D.create(cm(x_mm), cm(y_mm), cm(z_mm))
    return matrix


def extrude(sketch, length_mm, towards, name=None):
    """A new body from the sketch's only profile, length_mm along the vector towards. Without a
    name it keeps the one Fusion gives it."""
    extrudes = sketch.parentComponent.features.extrudeFeatures
    extrude_input = extrudes.createInput(sketch.profiles.item(0),
                                         adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    sketch_normal = sketch.xDirection.crossProduct(sketch.yDirection)
    direction = (adsk.fusion.ExtentDirections.PositiveExtentDirection
                 if sketch_normal.dotProduct(adsk.core.Vector3D.create(*towards)) > 0
                 else adsk.fusion.ExtentDirections.NegativeExtentDirection)
    extrude_input.setOneSideExtent(
        adsk.fusion.DistanceExtentDefinition.create(adsk.core.ValueInput.createByReal(cm(length_mm))), direction)
    body = extrudes.add(extrude_input).bodies.item(0)
    if name:
        body.name = name
    return body


def box(component, x, y, width, depth, height, name=None):
    """Creates a new body standing on the component's XY plane, with its lowest corner at (x, y)."""
    sketch = component.sketches.add(component.xYConstructionPlane)
    sketch.sketchCurves.sketchLines.addTwoPointRectangle(
        adsk.core.Point3D.create(cm(x), cm(y), 0),
        adsk.core.Point3D.create(cm(x + width), cm(y + depth), 0))
    return extrude(sketch, height, (0, 0, 1), name)


def cylinder(component, x, y, diameter, height, name):
    """Creates a new body standing on the component's XY plane, centred on (x, y)."""
    sketch = component.sketches.add(component.xYConstructionPlane)
    sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(cm(x), cm(y), 0), cm(diameter) / 2)
    return extrude(sketch, height, (0, 0, 1), name)


def profile_block(component, outline, length, name):
    """Creates a new body from an outline of (y, z) corners, running along X from 0 to length."""
    sketch = component.sketches.add(component.yZConstructionPlane)
    corners = [sketch.modelToSketchSpace(adsk.core.Point3D.create(0, cm(y), cm(z))) for y, z in outline]
    lines = sketch.sketchCurves.sketchLines
    first = last = lines.addByTwoPoints(corners[0], corners[1])
    for corner in corners[2:]:
        last = lines.addByTwoPoints(last.endSketchPoint, corner)
    lines.addByTwoPoints(last.endSketchPoint, first.startSketchPoint)
    return extrude(sketch, length, (1, 0, 0), name)


def paint(design, body, red, green, blue):
    """Gives body a plain colour, through a copy of a stock appearance. False when none can be used."""
    for library in adsk.core.Application.get().materialLibraries:
        for index in range(library.appearances.count):
            stock = library.appearances.item(index)
            if not stock.name.startswith(STOCK_PAINTS):
                continue
            colour = adsk.core.ColorProperty.cast(stock.appearanceProperties.itemByName('Color'))
            appearance = design.appearances.addByCopy(stock, 'Test {} {} {}'.format(red, green, blue)) if colour else None
            if appearance:
                adsk.core.ColorProperty.cast(appearance.appearanceProperties.itemByName('Color')).value = (
                    adsk.core.Color.create(red, green, blue, 255))
                body.appearance = appearance
                return True
    return False


class BlockFace(NamedTuple):
    """What the tests expect of one flat face of Block, in Bracket's own millimetres."""
    point: tuple
    area: float
    below_body: float
    below_component: float


BLOCK_OUTLINE = ((0, -3), (5, -3), (5, 0), (30, 0), (15, 10), (0, 10))
BLOCK_FACES = {
    'underside': BlockFace((10, 15, 0), 500, 3, 3),
    'rail': BlockFace((10, 2, -3), 100, 0, 0),
    'slope': BlockFace((10, 22.5, 5), 360.555, 0, 18.028),
    'top': BlockFace((10, 7, 10), 300, 0, 0),
    'front': BlockFace((10, 0, 5), 260, 0, 0),
}
BLOCK_VOLUME = 4800
BRACKET_VOLUME = 5150
DESIGN_VOLUME = 10800


class Bracket:
    """The test part, placed twice, and the body beside it at the top level."""

    def __init__(self, component, first, second, base):
        self.component = component
        self.first = first
        self.second = second
        self.base = base

    def body(self, name):
        return self.component.bRepBodies.itemByName(name)

    def face(self, name, occurrence=None):
        """A face of Block by its name in BLOCK_FACES, picked through occurrence. Without one, the
        component's own face."""
        face = flat_face_at(self.body('Block'), BLOCK_FACES[name].point)
        return face.createForAssemblyContext(occurrence) if occurrence else face


def flat_face_at(body, point_mm):
    """The flat face of body whose plane passes through this point."""
    point = adsk.core.Point3D.create(*(cm(value) for value in point_mm))
    for face in body.faces:
        plane = adsk.core.Plane.cast(face.geometry)
        if plane and abs(plane.origin.vectorTo(point).dotProduct(plane.normal)) < EPSILON_CM:
            return face
    raise LookupError('No flat face at {} on {}'.format(point_mm, body.name))


def extents_mm(bounding_box):
    """((min x, max x), (min y, max y), (min z, max z)) of a Fusion bounding box, in mm."""
    return tuple((low * 10, high * 10) for low, high in zip(bounding_box.minPoint.asArray(),
                                                            bounding_box.maxPoint.asArray()))


def close(actual, expected, tolerance):
    """Whether two numbers, or two nested tuples of them, agree to within tolerance."""
    if isinstance(expected, (tuple, list)):
        return len(actual) == len(expected) and all(close(a, e, tolerance) for a, e in zip(actual, expected))
    return abs(actual - expected) <= tolerance


def build_bracket(design):
    """Builds the test part the plan describes. Occurrences are placed as they are created, because
    Fusion drops a later move at the next feature."""
    root = design.rootComponent
    first = root.occurrences.addNewComponent(place(100, 0, 0))
    component = first.component
    component.name = 'Bracket'
    block = profile_block(component, BLOCK_OUTLINE, 20, 'Block')
    post = cylinder(component, 10, 40, 6, 8, 'Pfosten Ø6')
    hidden = box(component, 0, 80, 5, 5, 5, 'Hidden')
    foot = component.occurrences.addNewComponent(place(0, 50, 0))
    foot.component.name = 'Foot'
    box(foot.component, 0, 0, 5, 5, 5)
    second = root.occurrences.addExistingComponent(component, place(0, 200, 50, degrees_about_x=90))
    base = box(root, 0, -40, 10, 10, 5)
    hidden.isLightBulbOn = False

    block_extents = extents_mm(block.preciseBoundingBox)
    check(close(block_extents, ((0, 20), (0, 30), (-3, 10)), 0.001), 'Block spans {}'.format(spans(block_extents)))
    check(close(block.volume * 1000, BLOCK_VOLUME, 0.01), 'Block holds {:.3f} mm3'.format(block.volume * 1000))
    check(paint(design, post, 16, 16, 192), 'Pfosten Ø6 is painted blue')
    return Bracket(component, first, second, base)


def export_with_fusion(design, geometry, path, refinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh):
    """Fusion's own export of geometry to path, in millimetres. Returns the file's bytes."""
    manager = design.exportManager
    if path.endswith('.stl'):
        options = manager.createSTLExportOptions(geometry, path)
        options.isBinaryFormat = True
        options.unitType = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    else:
        options = manager.createC3MFExportOptions(geometry, path)
    options.meshRefinement = refinement
    options.sendToPrintUtility = False
    if not manager.execute(options):
        raise RuntimeError('Fusion returned False for {}'.format(os.path.basename(path)))
    with open(path, 'rb') as file:
        return file.read()


def triangles_in(data, extension):
    """Every triangle in an STL or 3MF, whichever body it belongs to."""
    if extension == '.stl':
        return [facet.corners for facet in mesh_reading.stl_facets(data)]
    return [triangle for solid in mesh_reading.solids_in_3mf(data) for triangle in solid.triangles]


def spans(extents):
    return ', '.join('{} {:.3f} to {:.3f}'.format(axis, low, high) for axis, (low, high) in zip('xyz', extents))


def describe(data, extension):
    """One line about an exported file: where its triangles are, and for a 3MF how it is laid out."""
    layout = ''
    if extension == '.3mf':
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            model = archive.read(mesh_reading.MODEL_FILE).decode('utf-8')
        layout = '; unit {}; {} transforms; {} components'.format(
            re.findall(r'\bunit="([^"]*)"', model), model.count(' transform='), model.count('<components'))
        try:
            bodies = [(solid.name, solid.colour) for solid in mesh_reading.solids_in_3mf(data)]
        except Exception as error:
            return 'unreadable, {!r}{}; it starts {!r}'.format(error, layout, model[:2500])
        layout += '; bodies {}'.format(bodies)
    triangles = triangles_in(data, extension)
    return '{}; {:.3f} mm3; {} triangles{}'.format(
        spans(mesh_reading.extents(triangles)), mesh_reading.volume(triangles), len(triangles), layout)


def load_addin_package(name='stlorientexport_under_test'):
    """Imports STLOrientExport/ fresh under its own package name, so a running copy of the add-in
    never shadows the code under test."""
    for key in [k for k in sys.modules if k == name or k.startswith(name + '.')]:
        del sys.modules[key]
    spec = importlib.machinery.ModuleSpec(name, None, is_package=True)
    spec.submodule_search_locations = [ADDIN_DIR]
    package = importlib.util.module_from_spec(spec)
    sys.modules[name] = package
    return package


def addin_module(module_name, package_name='stlorientexport_under_test'):
    return importlib.import_module('{}.{}'.format(package_name, module_name))


def loaded_modules(addin_name, file_name):
    """Every loaded copy of an add-in's module, found by its file, because Fusion chooses the name
    an add-in is loaded under."""
    ending = os.path.join(os.sep + addin_name, file_name)
    files = [(module, vars(module).get('__file__')) for module in list(sys.modules.values())
             if isinstance(module, types.ModuleType)]
    return [module for module, path in files if path and os.path.realpath(path).endswith(ending)]
