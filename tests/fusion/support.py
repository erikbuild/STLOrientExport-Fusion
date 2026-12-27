# ABOUTME: Shared helpers for STLOrientExport's in-Fusion scripts: PASS/FAIL logging, the test part, Fusion's
# ABOUTME: own export for comparison, a driver for a command's dialog, and a loader for the code under test.
import importlib
import importlib.machinery
import importlib.util
import io
import math
import os
import re
import shutil
import sys
import time
import traceback
import types
import zipfile
from typing import NamedTuple
from xml.etree import ElementTree

import adsk
import adsk.core
import adsk.fusion

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
ADDIN_DIR = os.path.join(REPO_ROOT, 'STLOrientExport')
FIXTURES_DIR = os.path.join(REPO_ROOT, 'tests', 'unit', 'fixtures')
OUTPUT_DIR = os.path.join(REPO_ROOT, 'tests', 'fusion', 'output')

sys.path.insert(0, os.path.join(REPO_ROOT, 'tests'))
import mesh_reading  # noqa: E402
importlib.reload(mesh_reading)

EPSILON_CM = 1e-4
DIALOG_WAIT_S = 3.0
STOCK_PAINTS = ('Paint - Enamel', 'Plastic - Matte', 'Plastic - Glossy')

_results = []


def output_path(tag, name):
    """Where the script called tag keeps a file, so that it can be looked at after the run."""
    folder = os.path.join(OUTPUT_DIR, tag)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, name)


def begin(tag):
    """Empties the script's output folder, so that no check can read a file from an earlier run."""
    if os.path.isdir(os.path.join(OUTPUT_DIR, tag)):
        shutil.rmtree(os.path.join(OUTPUT_DIR, tag))
    log(tag, 'Fusion {}'.format(adsk.core.Application.get().version))


def log(tag, line):
    """Logs to Text Commands and to log.txt in the script's output folder."""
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


def attempt(case, *args):
    """Runs one group of checks. An error in it is a failed check, and the next group still runs."""
    try:
        case(*args)
    except Exception:
        check(False, '{} raised:\n{}'.format(case.__name__, traceback.format_exc()))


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


def sheet(component, x, y, diameter):
    """Creates a round surface body on the component's XY plane, centred on (x, y)."""
    sketch = component.sketches.add(component.xYConstructionPlane)
    sketch.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(cm(x), cm(y), 0), cm(diameter) / 2)
    patches = component.features.patchFeatures
    return patches.add(patches.createInput(
        sketch.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation)).bodies.item(0)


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
    """The test part in a design that build_bracket filled: placed twice, with a body beside it at
    the top level."""

    def __init__(self, design):
        root = design.rootComponent
        self.first, self.second = root.occurrences
        self.component = self.first.component
        self.base = root.bRepBodies.item(0)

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
    component = root.occurrences.addNewComponent(place(100, 0, 0)).component
    component.name = 'Bracket'
    block = profile_block(component, BLOCK_OUTLINE, 20, 'Block')
    post = cylinder(component, 10, 40, 6, 8, 'Pfosten Ø6')
    hidden = box(component, 0, 80, 5, 5, 5, 'Hidden')
    foot = component.occurrences.addNewComponent(place(0, 50, 0))
    foot.component.name = 'Foot'
    box(foot.component, 0, 0, 5, 5, 5)
    root.occurrences.addExistingComponent(component, place(0, 200, 50, degrees_about_x=90))
    box(root, 0, -40, 10, 10, 5)
    hidden.isLightBulbOn = False

    block_extents = extents_mm(block.preciseBoundingBox)
    check(close(block_extents, ((0, 20), (0, 30), (-3, 10)), 0.001), 'Block spans {}'.format(spans(block_extents)))
    check(close(block.volume * 1000, BLOCK_VOLUME, 0.01), 'Block holds {:.3f} mm3'.format(block.volume * 1000))
    check(paint(design, post, 16, 16, 192), 'Pfosten Ø6 is painted blue')
    return Bracket(design)


def export_with_fusion(design, geometry, path, refinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh):
    """Fusion's own export of geometry to path, with STLs in millimetres. Returns the file's bytes."""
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


def handler(base, action):
    """An event handler of the class base that calls action. Fusion hides errors in handlers, so an
    error becomes a failed check."""
    class Handler(base):
        def notify(self, args):
            try:
                action(args)
            except Exception:
                check(False, '{} raised:\n{}'.format(action.__name__, traceback.format_exc()))
    return Handler()


def pause(seconds):
    """A condition for DialogDriver that comes true after this long. It gives Fusion time to deliver
    what a check says shouldn't come."""
    end = time.monotonic() + seconds
    return lambda: time.monotonic() >= end


class DialogDriver:
    """Works a command's dialog from a generator of steps, as a person would.

    A step yields a condition to wait for and is told whether it came true within DIALOG_WAIT_S. Or it
    yields the id of a command that has to end first, however long that takes, and is told the reason
    it ended. The steps run outside every command event, because inside one Fusion neither presses OK
    nor starts another command. After the last one the driver reports the checks and ends the script."""

    def __init__(self, tag, command_id):
        self.tag = tag
        self.command_id = command_id
        self.event_id = tag + 'Step'
        self.command = None
        self.is_open = False
        self.steps = None
        self.awaited = None
        self.deadline = 0.0
        self.ended = {}
        self.listeners = []
        self.activate_listener = None

    def start(self, steps):
        self.stop()
        app = adsk.core.Application.get()
        self.steps = steps
        self.listen(app.userInterface.commandDefinitions.itemById(self.command_id).commandCreated,
                    adsk.core.CommandCreatedEventHandler, self.command_created)
        self.listen(app.userInterface.commandTerminated, adsk.core.ApplicationCommandEventHandler, self.command_ended)
        self.listen(app.registerCustomEvent(self.event_id), adsk.core.CustomEventHandler, self.carry_on)
        adsk.autoTerminate(False)
        self.wake()

    def stop(self):
        """Disconnects the driver from Fusion."""
        for event, listener in self.listeners:
            event.remove(listener)
        self.listeners.clear()
        try:
            adsk.core.Application.get().unregisterCustomEvent(self.event_id)
        except RuntimeError:
            pass  # Nothing is registered before the first start.

    def listen(self, event, base, action):
        listener = handler(base, action)
        event.add(listener)
        self.listeners.append((event, listener))

    def wake(self):
        adsk.core.Application.get().fireCustomEvent(self.event_id)

    def command_created(self, args):
        self.command = args.command
        self.activate_listener = handler(adsk.core.CommandEventHandler, self.command_activated)
        args.command.activate.add(self.activate_listener)

    def command_activated(self, args):
        self.is_open = True

    def command_ended(self, args):
        if args.commandId == self.command_id:
            self.is_open = False
        self.ended[args.commandId] = args.terminationReason
        if args.commandId == self.awaited:
            self.wake()

    def carry_on(self, args):
        try:
            self.next_step()
        except StopIteration:
            self.finish()
        except Exception:
            check(False, 'the dialog steps raised:\n{}'.format(traceback.format_exc()))
            self.finish()

    def next_step(self):
        """Takes the next step, unless what the last one waits for can still happen."""
        if callable(self.awaited):
            outcome = bool(self.awaited())
            if not outcome and time.monotonic() < self.deadline:
                self.wake()
                return
        else:
            outcome = self.ended.get(self.awaited)
        self.awaited = None
        self.ended.clear()
        self.awaited = self.steps.send(outcome)
        self.deadline = time.monotonic() + DIALOG_WAIT_S
        if callable(self.awaited) or self.awaited in self.ended:
            self.wake()

    def finish(self):
        report(self.tag)
        adsk.terminate()

    def open(self, *selected):
        """Starts the command as its button does, with these entities already selected."""
        ui = adsk.core.Application.get().userInterface
        ui.activeSelections.clear()
        for entity in selected:
            ui.activeSelections.add(entity)
        ui.commandDefinitions.itemById(self.command_id).execute()

    def input(self, input_id):
        return self.command.commandInputs.itemById(input_id)

    def pick(self, input_id, entity):
        """Replaces the selection in a selection input."""
        self.input(input_id).clearSelection()
        self.input(input_id).addSelection(entity)

    def press_ok(self):
        return self.command.doExecute(True)


def ask_where_to_save(title, name):
    """Opens the Save dialog and says what it returned. Nothing is written."""
    dialog = adsk.core.Application.get().userInterface.createFileDialog()
    dialog.title = title
    dialog.filter = 'STL files (*.stl)'
    dialog.initialFilename = name
    accepted = dialog.showSave() == adsk.core.DialogResults.DialogOK
    return 'the Save dialog returned {!r}'.format(dialog.filename if accepted else 'Cancel')


def solid_tab_panels():
    """The panels on the design workspace's Solid tab. The tab's own list can't be walked: it can keep an invalid slot
    after a panel was removed."""
    workspace = adsk.core.Application.get().userInterface.workspaces.itemById('FusionSolidEnvironment')
    on_tab = workspace.toolbarTabs.itemById('SolidTab').toolbarPanels
    return [panel for panel in workspace.toolbarPanels if on_tab.itemById(panel.id)]


def panels_pinning(cmd_id):
    """The ids of the panels on the Solid tab where this command's button is pinned."""
    return [panel.id for panel in solid_tab_panels() if panel.promotedControls.itemById(cmd_id)]


def let_fusion_take_note():
    """Processes events for a second. Fusion takes note of a changed pin within a fifth of a second."""
    end = time.monotonic() + 1
    while time.monotonic() < end:
        adsk.doEvents()


def panels_remembering_pin(cmd_id):
    """The ids of the panels on the Solid tab in which Fusion remembers this command as pinned. It shows the button in
    all of them from its next start on, also where panels_pinning finds no button."""
    let_fusion_take_note()
    text = adsk.core.Application.get().executeTextCommand('Options.Get ToolbarCustomizationXMLString')
    toolbars = ElementTree.fromstring(text[text.index('<ToolbarCustomization>'):])
    pins = {panel.get('Id'): panel.get('Value').split(';')
            for panel in toolbars.iterfind('Toolbar[@Id="FusionAssetType"]/Panel')}
    return [panel.id for panel in solid_tab_panels() if cmd_id in pins.get(panel.id, [])]


def load_addin_package(folder=ADDIN_DIR, name='stlorientexport_under_test'):
    """Imports the add-in in folder fresh under its own package name, so a running copy of the add-in
    never shadows the code under test."""
    for key in [k for k in sys.modules if k == name or k.startswith(name + '.')]:
        del sys.modules[key]
    spec = importlib.machinery.ModuleSpec(name, None, is_package=True)
    spec.submodule_search_locations = [folder]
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
