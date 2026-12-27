# ABOUTME: One-shot Fusion script that checks how Fusion exports bodies and components, logging one
# ABOUTME: FINDING line per answer, and saves the test part as the unit tests' fixtures.
import importlib
import os
import sys
import time
import traceback

import adsk.core
import adsk.fusion

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import support  # noqa: E402
importlib.reload(support)

TAG = 'STLOrientExportSpike'
EXTENSIONS = ('.stl', '.3mf')


def names(design, bracket):
    foot = bracket.component.occurrences.item(0).component
    return 'names: top-level body {!r}, Foot\'s body {!r}, root component {!r}, document {!r}, isSaved {}'.format(
        bracket.base.name, foot.bRepBodies.item(0).name, design.rootComponent.name,
        design.parentDocument.name, design.parentDocument.isSaved)


def visibility(bracket):
    hidden = bracket.body('Hidden')
    return 'Hidden is visible: itself {}, through first {}, through second {}'.format(
        hidden.isVisible, *(hidden.createForAssemblyContext(occurrence).isVisible
                            for occurrence in (bracket.first, bracket.second)))


def export_findings(design, bracket, units):
    """Findings 1 to 3 with the design in these units."""
    block = bracket.body('Block')
    sources = [
        (1, 'Block itself', block),
        (1, 'Block through first', block.createForAssemblyContext(bracket.first)),
        (1, 'Block through second', block.createForAssemblyContext(bracket.second)),
        (2, 'the Bracket component', bracket.component),
        (2, 'the first occurrence', bracket.first),
        (2, 'the second occurrence', bracket.second),
        (2, 'the root component', design.rootComponent),
    ]
    for number, label, geometry in sources:
        for extension in EXTENSIONS:
            name = '{} ({}){}'.format(label, units, extension)
            support.finding(TAG, number, lambda: '{}: {}'.format(name, support.describe(
                support.export_with_fusion(design, geometry, support.output_path(TAG, name)), extension)))


def save_fixtures(design, bracket):
    os.makedirs(support.FIXTURES_DIR, exist_ok=True)
    sizes = [len(support.export_with_fusion(design, bracket.component,
                                            os.path.join(support.FIXTURES_DIR, 'bracket' + extension)))
             for extension in EXTENSIONS]
    return 'fixtures saved to {}: {} and {} bytes'.format(support.FIXTURES_DIR, *sizes)


def depth_below(body, face):
    """How far body reaches past face, from Fusion's box around body square to face."""
    _, outward = face.evaluator.getNormalAtPoint(face.pointOnFace)
    plane = adsk.core.Plane.cast(face.geometry)
    around = adsk.core.Application.get().measureManager.getOrientedBoundingBox(
        body, plane.uDirection, plane.vDirection)
    to_centre = face.pointOnFace.vectorTo(around.centerPoint)
    return '{:.4f} mm (box height along the normal: {:.9f})'.format(
        10 * (to_centre.dotProduct(outward) + around.height / 2), abs(around.heightDirection.dotProduct(outward)))


def depths(bracket, occurrence):
    def through(entity):
        return entity.createForAssemblyContext(occurrence) if occurrence else entity

    block, post = through(bracket.body('Block')), through(bracket.body('Pfosten Ø6'))
    underside, slope = bracket.face('underside', occurrence), bracket.face('slope', occurrence)
    return ('below underside, Block {} (expected 3); below slope, Block {} (expected 0) and '
            'Pfosten Ø6 {} (expected 13.867)').format(
        depth_below(block, underside), depth_below(block, slope), depth_below(post, slope))


def outward_normals(body):
    """How many of body's faces give a normal that leaves the material."""
    outward = 0
    for face in body.faces:
        _, normal = face.evaluator.getNormalAtPoint(face.pointOnFace)
        x, y, z = (p + n * support.cm(0.1) for p, n in zip(face.pointOnFace.asArray(), normal.asArray()))
        outward += (body.pointContainment(adsk.core.Point3D.create(x, y, z))
                    == adsk.fusion.PointContainment.PointOutsidePointContainment)
    return '{} of {} normals point out of Block'.format(outward, body.faces.count)


def running_command():
    return 'loaded copies of SolidInserts\' command module, with their CMD_ID and handler count: {}'.format(
        [(module.__name__, module.CMD_ID, len(module._handlers))
         for module in support.loaded_modules('SolidInserts', 'command.py')])


def run(context):
    app = adsk.core.Application.get()
    started = time.perf_counter()
    try:
        support.begin(TAG)
        design = support.new_design(app)
        bracket = support.build_bracket(design)
        support.finding(TAG, 0, lambda: names(design, bracket))
        support.finding(TAG, 0, lambda: visibility(bracket))
        export_findings(design, bracket, 'mm')
        support.finding(TAG, 3, lambda: save_fixtures(design, bracket))
        design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.InchDistanceUnits
        export_findings(design, bracket, 'inch')
        block = bracket.body('Block')
        for label, occurrence in (('itself', None), ('through first', bracket.first), ('through second', bracket.second)):
            placed = block.createForAssemblyContext(occurrence) if occurrence else block
            support.finding(TAG, 4, lambda: '({}) {}'.format(label, depths(bracket, occurrence)))
            support.finding(TAG, 4, lambda: '({}) {}'.format(label, outward_normals(placed)))
        support.finding(TAG, 5, running_command)
    except Exception:
        support.check(False, 'spike raised:\n{}'.format(traceback.format_exc()))
    support.report(TAG)
    support.log(TAG, '==== spike done in {:.0f} s ===='.format(time.perf_counter() - started))
