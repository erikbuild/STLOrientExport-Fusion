# Export Face Down Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Fusion add-in, STLOrientExport, with a ribbon button that saves an STL or 3MF of a part lying on the face you pick, at Z=0.

**Architecture:** Fusion exports the part to a temporary file. Plain Python works out the smallest turn that lays the picked face on Z=0, applies it to the coordinates in the file, and saves the result where you chose. `turning` works out the turn, `mesh_files` applies it to a file, and `file_names` and `messages` hold the naming rules and copy. Only two modules use Fusion's API: `export` reads the face and runs Fusion's export, and `command` is the dialog.

**Tech Stack:** Fusion add-in API, the standard library of Fusion's Python 3.14, `unittest`, and test scripts that Erik runs in Fusion.

**Spec:** [SPEC.md](../SPEC.md), approved by Erik on 2026-12-26.

## Decisions this plan adds

The spec leaves these open. They are Claude's choices †. Change any of them.

1. Cancelling the Save dialog closes the command. Include, Format and Refinement are still remembered for the next run.
2. Characters that Windows or macOS won't take in a file name (`\ / : * ? " < > |`) become `_` in the suggested name.
3. `Body1 (1)`, the name a copied body gets, counts as a default name.
4. If you type a name without the right extension, the add-in adds it. If that leads to an existing file, it asks before replacing it, because the Save dialog won't have asked.
5. All 27 Fusion 3MFs checked so far have the same plain layout. If Fusion ever writes another one, the add-in says so and saves nothing.
6. No CI yet, because the project has no GitHub repo to run it in.

## Changes after Task 1

Approved by Erik on 2026-12-26. Task 1 contradicted this plan in two places and left linked parts unchecked. The tasks below already include these changes.

1. **3MFs from inch designs** (finding 3). Fusion writes a 3MF in its design's units, and an add-in can't ask for millimetres. As it stood, the plan refused every 3MF from an inch design. Now the add-in turns the file in its own units and leaves them as Fusion wrote them. PrusaSlicer reads the unit and scales the part. *(Task 4)*
2. **A surface body's face selected first** (finding 8). The dialog turns it away as planned, but Fusion doesn't report that anything changed, so the note about it would never appear. The prompt beside the cursor says it instead: `Pick a flat face on a solid body. The part will lie on it.` Fusion keeps Export off by itself until a face is picked, so the `validateInputs` handler goes too. *(Task 6)*
3. **Linked parts** (finding 6). The integration test checks one, taken from the design that is open when it starts. A script can't make a linked part without saving designs to your Fusion account. *(Task 5)*
4. **Design names** (finding 6). A saved design's name now comes without its version number, so the add-in takes nothing off. Otherwise a design called `Adapter v2` would be suggested as `Adapter`. *(Task 5)*
5. **Another command interrupting** (finding 8). The end-to-end test starts Extrude and also checks that no settings were remembered. The command it used before only cancels the dialog. *(Task 6)*

## Global Constraints

- In the saved file, the picked face points down and lies at Z=0, to within 0.001 mm.
- The part is only turned and moved, never scaled or mirrored. STLs are in millimetres, whatever units the design uses.
- The design isn't changed: no timeline entry, nothing to undo, and no unsaved-changes mark.
- Only what comes with Fusion's Python 3.14: no numpy, nothing to install. Windows and macOS.
- `turning`, `mesh_files`, `file_names` and `messages` never import `adsk` and work in millimetres. Fusion's API works in centimetres, and only `export.py` converts. A 3MF is in its design's units, and only `mesh_files` deals with that.
- All user-facing copy is in `messages.py`. Every code file starts with two `# ABOUTME: ` lines.
- Command id: `erikbuild_STLOrientExport_exportFaceDown`.
- Unit tests, from the repo root: `uv run --python 3.14 --no-project python -m unittest discover -s tests/unit -v`. No warnings or stray output.
- Scripts for Fusion are `tests/fusion/<Name>/<Name>.py` with a `<Name>.manifest` (`"type": "script"`). They log `[<Name>] PASS|FAIL label` lines and end with `==== N passed, M failed ====`.
- Tests read saved files with `tests/mesh_reading.py`, never with the add-in's own code.

## Ground Rules For The Executing Agent

1. **Never run `git commit`.** A Checkpoint step means: stop, summarise, suggest the commit message, and wait for Erik.
2. **Only Erik runs Fusion.** At a step marked **[FUSION — Erik runs]**, Erik runs the script from **Utilities › Add-Ins › Scripts** (adding its folder with **+** the first time) and pastes the Text Commands output. Stop and wait.
3. **Task 1's findings decide whether Tasks 4 to 6 hold.** If one contradicts the list in Task 1 Step 5, stop and revise this plan with Erik.
4. Follow the patterns in `/Users/erik/Code/SolidInsertsForFusion`. Don't copy from fusion-exporter, whose licence (CC BY-SA) doesn't fit this project's.

## Review Focus

1. **A name typed without an extension, or with the other format's:** the file gets the right one, and an existing file is never replaced without asking. *(Task 3)*
2. **A body name that can't be a file name, such as `M3 x 10/12`:** the Save dialog suggests `M3 x 10_12.stl`. *(Task 3)*
3. **A face a hair off straight up or down, which an imported part can have:** the part is turned exactly, not stretched. *(Task 2)*
4. **A very large mesh:** 300,000 triangles are turned in under 5 s, so Fusion doesn't seem to hang. The largest STL seen in Erik's repos has 290,946. *(Task 4)*
5. **A surface body's face already selected when the command opens:** it isn't used, the prompt asks for a flat face on a solid body, and Export stays off. *(Task 6)*

## The Test Part

`build_bracket` makes this, in mm. `Pfosten Ø6` is there to check names outside plain English letters.

| In | Body | Shape |
| --- | --- | --- |
| Bracket | `Block` | Profile (y, z) = (0,−3) (5,−3) (5,0) (30,0) (15,10) (0,10), from x=0 to 20. 4,800 mm³. |
| Bracket | `Pfosten Ø6`, in another colour | Cylinder Ø6 at (10, 40), z 0 to 8. 226 mm³. |
| Bracket | `Hidden`, light bulb off | Box (0,80,0) to (5,85,5). 125 mm³. |
| Foot, inside Bracket at (0,50,0) | `Body1` | Box (0,0,0) to (5,5,5). 125 mm³. |
| Top level | `Body1` | Box (0,−40,0) to (10,−30,5). 500 mm³. |

Bracket is placed twice: `first` moved by (100, 0, 0), and `second` turned 90° about X and moved by (0, 200, 50).

| Face of `Block` | Area | Below it: this body | Below it: whole component |
| --- | --- | --- | --- |
| `underside`, recessed, at z=0 | 500 mm² | 3.00 mm | 3.00 mm |
| `rail`, at z=−3 | 100 mm² | 0 | 0 |
| `slope`, from (30,0) to (15,10) | 360.56 mm² | 0 | 18.03 mm |
| `top`, at z=10 | 300 mm² | 0 | 0 |
| `front`, at y=0 | 260 mm² | 0 | 0 |

---

### Task 1: Check how Fusion exports

**Files:**
- Create: `.gitignore` (`__pycache__/`, `.DS_Store`, `.vscode/`), `tests/mesh_reading.py`, `tests/fusion/support.py`
- Create: `tests/fusion/STLOrientExportSpike/` and `tests/fusion/STLOrientExportCommandSpike/`, each a `.py` and a `.manifest`
- Written by the first script: `tests/unit/fixtures/bracket.stl` and `bracket.3mf`
- Modify: this plan (findings)

**Interfaces:**
- Produces, in `tests/mesh_reading.py`. A triangle is three `(x, y, z)` corners in mm:
  - `Facet(normal, corners, attribute)` and `stl_facets(data: bytes) -> list[Facet]`
  - `Solid(name, colour, triangles)` and `solids_in_3mf(data: bytes) -> list[Solid]`, one per `<object>`, converted to mm from the file's unit
  - `extents(triangles) -> ((min x, max x), (min y, max y), (min z, max z))`
  - `volume(triangles) -> float` in mm³, negative if the part is mirrored
  - `resting_area(triangles) -> float`, the mm² that point down with every corner within 0.001 mm of Z=0
- Produces, in `tests/fusion/support.py`: `check`, `report`, `cm`, `new_design`, `place`, `extrude`, `box`, `load_addin_package` and `addin_module`, adapted from SolidInserts' `support.py`. Also `build_bracket(design) -> Bracket`, with the occurrences `first` and `second`, the top-level body `base`, and `face(name, occurrence=None) -> BRepFace` (without an occurrence, the component's own face). Scripts reload both helper modules, because Fusion keeps one Python running between scripts.

- [x] **Step 1:** Ask Erik to commit `SPEC.md` and this plan. Then create the branch `wip/export-face-down`.
- [x] **Step 2: Write the helpers and `STLOrientExportSpike.py`.** Place occurrences when creating them: SolidInserts found that moving them afterwards doesn't stick. In a new design the script builds the test part and logs a `FINDING n` line for each of these:
  1. `Block` exported directly, through `first` and through `second`, as STL and 3MF. Expected each time: x 0 to 20, y 0 to 30, z −3 to 10.
  2. The Bracket component, `first`, `second` and the root component, as STL and 3MF: extents and volume. These show which coordinates are used and whether `Hidden` and Foot are included.
  3. For every 3MF: its `unit`, and how many `transform=` attributes and `<components>` elements it has. Then 1 and 2 again with the design in inches, and the STL's `unitType` set to millimetres.
  4. `measureManager.getOrientedBoundingBox` on `Block` through `first` and `second`, square to `underside`: expected 3.00 mm below the face. For every face of `Block`, whether `evaluator.getNormalAtPoint(pointOnFace)` points out of the body, checked with `pointContainment` 0.1 mm along it.
  5. Whether a running add-in's `command` module can be found in `sys.modules` by its file path, tried on SolidInserts. The Task 6 test needs this.

  The script also saves the Bracket component as `bracket.stl` and `bracket.3mf`, at High refinement.
- [x] **Step 3: Write `STLOrientExportCommandSpike.py`,** a throwaway command with one `PlanarFaces` input. On OK it exports the picked face's own body and component as STL and 3MF to a temporary folder. Then it opens the Save dialog, suggesting `spike test.stl`, but writes nothing there. It logs:

  6. The exported extents next to the body's `preciseBoundingBox`, then `body.name`, `component.name` and `component.parentDesign.parentDocument.name`.
  7. The path the Save dialog returned, and `document.isModified` before and after.
- [x] **Step 4: [FUSION — Erik runs]** `STLOrientExportSpike`. Then open a saved design that has a linked component, run `STLOrientExportCommandSpike`, pick a face on the linked part, click OK, and press Save. Paste both logs. Say whether the design's tab gained a `*` or its Undo arrow changed.
- [x] **Step 5: Record the findings** under `## Findings` at the end of this plan. Tasks 4 to 6 rely on these. If one is wrong, stop and revise with Erik:
  - A body and a component each export in the component's own coordinates, in mm, linked or not.
  - A component's export leaves out hidden bodies and includes subcomponents.
  - No 3MF has a transform or a `<components>` element.
  - Exporting and opening the Save dialog work inside a command, and leave the design unmodified with nothing to undo.
- [x] **Step 6: Checkpoint.** Suggested message: `Check how Fusion exports bodies and components`.

---

### Task 2: The turn

**Files:**
- Create: `STLOrientExport/turning.py`
- Test: `tests/unit/test_turning.py`

**Interfaces:**
- Produces:
  - `class Turn(NamedTuple)`: `rows` (the rotation, three rows of three) and `lift` (mm added to Z after the rotation)
  - `face_down(normal, point) -> Turn`, from the face's outward unit normal and any point on it
  - `turned_direction(turn, direction) -> tuple[float, float, float]`
  - `turned_point(turn, point) -> tuple[float, float, float]`

- [x] **Step 1: Write the failing tests.**

```python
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
    normal, point = (0, -0.5, -math.sqrt(0.75)), (1, 2, 3)  # 30° off straight down
    turn = face_down(normal, point)
    self.assertLess(math.dist(turned_direction(turn, normal), (0, 0, -1)), 1e-12)
    self.assertLess(math.dist(turned_direction(turn, (1, 0, 0)), (1, 0, 0)), 1e-12)
    self.assertAlmostEqual(turned_point(turn, point)[2], 0, delta=1e-12)

def test_faces_a_hair_off_vertical_are_turned_without_stretching(self):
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
```

- [x] **Step 2: Run the unit tests.** Expected: an import error, `No module named 'STLOrientExport'`.
- [x] **Step 3: Implement `turning.py`.** The rotation, which the usual formula gets wrong for faces that point almost straight up:

```python
x, y, z = normal
sideways = math.hypot(x, y)
if sideways < 1e-9:  # straight down stays as it is, straight up flips around X
    flip = 1.0 if z < 0 else -1.0
    rows = ((1.0, 0.0, 0.0), (0.0, flip, 0.0), (0.0, 0.0, flip))
else:
    u, v, cosine = -y / sideways, x / sideways, -z  # the turn's axis is (u, v, 0)
    rest = 1 - cosine
    rows = ((cosine + rest * u * u, rest * u * v, sideways * v),
            (rest * u * v, cosine + rest * v * v, -sideways * u),
            (-sideways * v, sideways * u, cosine))
```

- [x] **Step 4: Run the unit tests.** Expected: 3 tests pass.
- [x] **Step 5: Checkpoint.** Suggested message: `Work out the smallest turn that lays a face on Z=0`.

---

### Task 3: File names and messages

**Files:**
- Create: `STLOrientExport/file_names.py`, `STLOrientExport/messages.py`
- Test: `tests/unit/test_file_names.py`, `tests/unit/test_messages.py`

**Interfaces:**
- Produces, in `file_names.py` (`without_version` was here too, and goes in Task 5):
  - `part_name(body_name: str | None, container_name: str) -> str`. `None` means the whole component.
  - `safe_file_name(name: str) -> str`
  - `with_extension(path: str, extension: str) -> str`
  - `confirmed_path(chosen: str, extension: str, ask_replace: Callable[[str], bool]) -> str | None`: the path to save to, or `None` to save nothing. It calls `ask_replace` with the file's name only when adding the extension led to an existing file.
- Produces, in `messages.py`: `class ExportError(Exception)`, raised with finished copy, and `message(key: str, **values) -> str`, which raises `KeyError` for an unknown key. The copy:

| Key | Copy |
| --- | --- |
| `command_name`, `export_button` | `Export Face Down`, `Export` |
| `face_label`, `include_label`, `format_label`, `refinement_label` | `Bottom face`, `Include`, `Format`, `Refinement` |
| `command_tooltip` | `Save an STL or 3MF of a part, lying on the face you pick.` |
| `pick_face` | `Pick a flat face on a solid body. The part will lie on it.` (changes in Task 6) |
| `include_tooltip` | `Whole component takes everything visible in it. For a body at the top level, that is the whole design.` |
| `refinement_tooltip` | `How closely the triangles follow curves, as in Fusion's own export.` |
| `below_face` | `{depth:.2f} mm of this part is below the face you picked, so it won't rest on that face.` |
| `replace_file` | `{name} already exists. Replace it?` |
| `export_failed` | `Fusion couldn't export this part. Nothing was saved.` |
| `unexpected_export` | `Fusion wrote a file this add-in can't turn. Nothing was saved.` |
| `save_failed` | `{name} couldn't be saved: {reason}.` |
| `unexpected_error` | `Export Face Down stopped because of an unexpected error:\n{details}` |

- [x] **Step 1: Write the failing tests.** For names, one test per rule:

```python
for default in ('Body1', 'Body12', 'Body3 (1)', None):
    self.assertEqual(part_name(default, 'Cover'), 'Cover')
self.assertEqual(part_name('Lid', 'Cover'), 'Lid')
self.assertEqual(part_name('Bodywork 2', 'Cover'), 'Bodywork 2')

self.assertEqual(safe_file_name('M3 x 10/12'), 'M3 x 10_12')
self.assertEqual(safe_file_name('a\\b:c*d?e"f<g>h|i'), 'a_b_c_d_e_f_g_h_i')
self.assertEqual(safe_file_name('Größe 盖子'), 'Größe 盖子')
self.assertEqual(safe_file_name('Lid. '), 'Lid')  # Windows drops a trailing dot or space

for typed, saved in (('lid.stl', 'lid.stl'), ('lid.STL', 'lid.STL'), ('lid', 'lid.stl'),
                     ('lid.3mf', 'lid.3mf.stl'), ('Plate v1.2', 'Plate v1.2.stl')):
    self.assertEqual(with_extension(typed, '.stl'), saved)
```

  `test_confirmed_path_asks_only_when_the_save_dialog_could_not` works in a temporary folder. `asked` collects the names passed to `ask_replace`:

| Chosen | `lid.stl` exists | Answer | Result | `asked` |
| --- | --- | --- | --- | --- |
| `lid` | no | | `lid.stl` | `[]` |
| `lid.stl` | yes | | `lid.stl` | `[]` |
| `lid` | yes | True | `lid.stl` | `['lid.stl']` |
| `lid` | yes | False | `None` | `['lid.stl']` |

  For messages: every key in the table gives exactly that copy, `message('below_face', depth=3)` starts with `3.00 mm of this part`, and an unknown key raises `KeyError`.
- [x] **Step 2: Run the unit tests.** Expected: import errors for `file_names` and `messages`, and the turn tests still pass.
- [x] **Step 3: Implement both modules.**
- [x] **Step 4: Run the unit tests.** Expected: all pass.
- [x] **Step 5: Checkpoint.** Suggested message: `Add file naming rules and dialog copy`.

---

### Task 4: Turning STL and 3MF files

**Files:**
- Create: `STLOrientExport/mesh_files.py`
- Modify: `tests/mesh_reading.py`, and `STLOrientExportSpike.py` so that it also saves `bracket_inch.3mf`
- Test: `tests/unit/test_mesh_files.py` and `tests/unit/test_mesh_reading.py`, with the fixtures from Task 1 and `tests/unit/fixtures/bracket_inch.3mf`, the Bracket component that Task 1 exported from the inch design

**Interfaces:**
- Consumes: `Turn`, `face_down`, `turned_direction`, `turned_point`; `ExportError`, `message`; `tests/mesh_reading.py`.
- Produces. All three raise `ExportError`:
  - `turned_stl(data: bytes, turn: Turn) -> bytes`
  - `turned_3mf(data: bytes, turn: Turn) -> bytes`. The file stays in its own units.
  - `save_turned(source: str, target: str, turn: Turn) -> None`, which picks the format by `source`'s extension

- [x] **Step 1: Write the failing tests.** `STL`, `THREE_MF` and `INCH_3MF` are the fixtures' bytes. `in_units(unit)` is `THREE_MF` with another `unit`, which makes the part that much larger. `without_vertices(data)` lists the name and content of each file inside a 3MF, in order, with every `<vertex …>` taken out.

```python
SLOPE = face_down((0, 10 / math.sqrt(325), 15 / math.sqrt(325)), (0, 30, 0))  # lays Block's slope down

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
    for data, unit_in_mm in ((THREE_MF, 1), (INCH_3MF, 25.4), (in_units(b'centimeter'), 10),
                             (in_units(b'meter'), 1000), (in_units(b'foot'), 304.8)):
        turned = turned_3mf(data, SLOPE)
        self.assertEqual(without_vertices(turned), without_vertices(data))
        for old, new in zip(solids_in_3mf(data), solids_in_3mf(turned), strict=True):
            for before, after in zip(old.triangles, new.triangles, strict=True):
                for corner, turned_corner in zip(before, after):
                    self.assertLess(math.dist(turned_corner, turned_point(SLOPE, corner)), 2e-6 * unit_in_mm)
```

  Then, with these exact expectations:
  - `test_reads_a_3mf_in_millimetres_whatever_its_unit`, in `test_mesh_reading.py`: a corner written as 6 is at 6 mm in a file in millimetres and at 152.4 mm in one in inches.
  - `test_picked_face_lies_at_zero`: after `SLOPE`, all three files have a `resting_area` of 360.56 ± 0.36, and their volume is unchanged to 0.01%.
  - `test_damaged_stls_are_refused`: `b''`, `b'solid lid\nendsolid lid\n'`, `STL[:-10]`, and a header with a count of 0 raise `ExportError`.
  - `test_3mfs_with_another_layout_are_refused`: `b'not a zip'` raises `ExportError`. So does the fixture with a `transform="1 0 0 0 1 0 0 0 1 5 0 0"` on its `<item>`, with a `<components/>`, with `unit="micron"`, which no Fusion design uses, with no unit, with an extra attribute before one vertex's `x`, or with no vertices.
  - `test_300_000_triangles_take_seconds`: an STL made by repeating the fixture's facets at least 300,000 times in all is turned in under 5 s.
  - `test_save_writes_an_ordinary_file`: the target holds the turned bytes, and has the same `st_mode` as a file made with plain `open`.
  - `test_failed_save_leaves_the_old_file`: with the old file in a read-only folder, the error is `lid.stl couldn't be saved: Permission denied.` With a damaged source it is the `unexpected_export` copy. Both times the folder still holds only the old file, unchanged.
- [x] **Step 2: Run the unit tests.** Expected: an import error for `mesh_files`, and the rest pass.
- [x] **Step 3: Implement `mesh_files.py`.**
  - STL: 84 bytes of header and count, then `struct` `'<3f3f3f3fH'` per triangle. Refuse a length that doesn't match the count. Calling `turned_point` for each corner is fast enough: 0.5 s for 300,000 triangles.
  - 3MF: rewrite the `x`, `y` and `z` numbers of each `<vertex …>` in place with a bytes regular expression, to six decimals, and leave every other byte alone. Read the numbers with `float`, because Fusion writes an exact zero as `0`. Refuse the file if the number of vertices rewritten differs from the number of `<vertex ` in it. Copy the other parts with their own `ZipInfo`. The turn's `lift` is in mm, so divide it by the number of mm in the file's unit: 1, 10, 1000, 25.4 or 304.8.
  - Saving: turn first, write to `target + '.part'`, then `os.replace`. Remove the `.part` on failure. Use plain `open`, because files from `tempfile` are readable only by their owner.
- [x] **Step 4: Run the unit tests.** Expected: all pass.
- [x] **Step 5: Checkpoint.** Suggested message: `Turn STL and 3MF files without changing anything else in them`.

---

### Task 5: Exporting from Fusion

**Files:**
- Create: `STLOrientExport/export.py`
- Modify: `STLOrientExport/file_names.py` and `tests/unit/test_file_names.py`, to take out `without_version`
- Test: `tests/fusion/STLOrientExportIntegrationTest/` (`.py` and `.manifest`)

**Interfaces:**
- Consumes: `face_down`, `save_turned`, `part_name`, `safe_file_name`, `with_extension`, `ExportError`, `message`.
- Produces. `face` is the picked `BRepFace`, `extension` is `'.stl'` or `'.3mf'`, and `refinement` is an `adsk.fusion.MeshRefinementSettings` value:
  - `suggested_file_name(face, whole_component: bool, extension: str) -> str`
  - `depth_below(face, whole_component: bool) -> float`, in mm, 0.0 when nothing is below
  - `export_face_down(face, whole_component: bool, extension: str, refinement: int, target: str) -> None`, which raises `ExportError`

- [x] **Step 1: Write the integration test.** It runs the first check in three designs: with history, in inches, and without history.
  - Each of the five faces, picked through `second`, as STL and as 3MF: `resting_area` equals the face's area to 0.1%, the lowest Z equals minus the depth in the test part's table to 0.001 mm, and the volume is 4,800 mm³ to 0.1%.
  - `depth_below` matches both depth columns of that table to 0.01 mm.
  - `slope` through `first` and through `second` gives the same triangles to 0.0001 mm.
  - `slope` with the whole component, as 3MF: names and colours are the same as in Fusion's own export of Bracket, and the volume is 5,150 ± 5 mm³, so `Hidden` is left out.
  - The underside of `base` with the whole component: 10,800 ± 11 mm³, the whole design.
  - The whole component has more triangles at High than at Medium, and more at Medium than at Low.
  - Suggested names: `Block.stl` for `Block`, `Foot.stl` for Foot's `Body1`, `Bracket.3mf` for the whole component, and the design's name for `base`.
  - A target in a folder that doesn't exist raises `ExportError`.
  - A linked part, in the design that is open when the test starts: the largest flat face that doesn't point down yet, on a visible solid body whose component belongs to another design. For This body and Whole component, as STL and as 3MF, at least 99% of the face's area rests on Z=0, because its curved edges become straight ones, and `depth_below` is within 0.5 mm of the lowest Z, because flat triangles stop short of a curved underside. This body has the body's own volume to 2%. The name suggested for the whole component is its design's name in the Data Panel, or the component's own name if it isn't that design's root. The open design stays unmodified. With no linked part open, the check fails and says what to open.
  - After all of this, each body's `revisionId`, each occurrence's `transform2` and the timeline count are what they were.
- [x] **Step 2: [FUSION — Erik runs].** Expected: FAIL, no module named `export`.
- [x] **Step 3: Implement `export.py`.**
  - Work out the turn from the component's own face, `face.nativeObject or face`, with the normal read as in SolidInserts' `normal_at`. Export that face's body, or the body's `parentComponent`.
  - Export into a `tempfile.TemporaryDirectory`. Set `sendToPrintUtility` to False for both formats, and `unitType` to millimetres for STL. If `execute` returns False, raise `export_failed`.
  - `depth_below` uses the box from finding 4 around the picked body. For a whole component it takes the largest value over the visible bodies of the picked occurrence and everything inside it, or of the whole design for a top-level body. Fusion can give −0.0, so finish with `max(0.0, …)`.
  - The container's name is the component's. If the component is its own design's root (a top-level body or a linked component), it is the document's name.
- [ ] **Step 4: [FUSION — Erik runs],** with a saved design open that has a linked component. Any will do: save a new design, choose **Insert into Current Design** on another one in the Data Panel, and save again. Expected: `0 failed`. This can wait for Task 6 Step 4, so that Erik needs only one session. Run the unit tests again. Expected: all pass.
- [x] **Step 5: Checkpoint.** Suggested message: `Export the picked face down from Fusion`.

---

### Task 6: The command, the button and the README

**Files:**
- Create: `STLOrientExport/command.py`, `STLOrientExport/STLOrientExport.py`, `STLOrientExport/STLOrientExport.manifest`, `STLOrientExport/config.json`
- Create: `assets/icon.svg`, `STLOrientExport/resources/16x16.png`, `32x32.png`, `64x64.png`
- Create: `README.md`, `LICENSE`
- Modify: `STLOrientExport/messages.py` and `tests/unit/test_messages.py`: the text of `pick_face` changes and `solid_body_only` goes
- Test: `tests/fusion/STLOrientExportCommandTest/` (`.py` and `.manifest`)

**Interfaces:**
- Consumes: everything `export.py` produces, `confirmed_path`, `ExportError`, `message`.
- Produces, in `command.py`: `CMD_ID`, `create_definition(ui)`, `delete_definition(ui)`, and `remembered`, a dict that starts as `{'include': 'This body', 'format': 'STL', 'refinement': 'High', 'folder': ''}`.
- The dialog, with `okButtonText` set to `Export` and `isExecutedWhenPreEmpted` to False:

| Id | Label | Input |
| --- | --- | --- |
| `bottom_face` | Bottom face | Selection, `PlanarFaces`, exactly one. `preSelect` turns away faces whose body isn't solid. |
| `include` | Include | Dropdown: This body, Whole component |
| `format` | Format | Dropdown: STL, 3MF |
| `refinement` | Refinement | Dropdown: High, Medium, Low |
| `note` | | Read-only text, hidden unless there is something to say |

- When `bottom_face` or `include` changes, `note` shows `below_face` for a depth of 0.005 mm or more. Otherwise it is hidden. A face selected before the command opens arrives through `inputChanged`.
- There is no `validateInputs` handler. `preSelect` keeps other faces out, and Fusion keeps Export off until exactly one face is selected.
- `execute` remembers the three settings and opens the Save dialog in the remembered folder with the suggested name. Then it calls `confirmed_path`, with a Yes/No box for `replace_file`, and `export_face_down`, and remembers the folder. An `ExportError` goes to `executeFailedMessage`.

- [x] **Step 1: Write the end-to-end test,** driving the running add-in as SolidInserts' command test does. First a message box says: `Two Save dialogs will open. Press Save in the first and Cancel in the second.` The test finds the running `command` module (finding 5), resets `remembered` with an empty temporary folder, builds the test part, and adds a surface body, `Sheet`, as the last modelling step.
  - Run 1 starts with a face of `Sheet` selected, which isn't used: `bottom_face` holds nothing and the note is hidden. With `underside` through `second` instead, it reads `3.00 mm of this part is below the face you picked, so it won't rest on that face.` With `slope` it is hidden. Export, then **Erik presses Save**. The folder holds `Block.stl`, with a `resting_area` of 360.56 ± 0.36 and its lowest Z within 0.001 mm of 0.
  - Run 2: `slope`, Whole component, 3MF. Export, then **Erik presses Cancel**. The folder still holds only `Block.stl`.
  - Run 3 opens showing Whole component, 3MF and High. The test switches Refinement to Low and starts Extrude. Once Extrude is the active command, the test ends it with `ui.terminateActiveCommand()`. No Save dialog opens, the folder is unchanged, and `remembered` still says High.
  - The timeline count never changed. One Undo then lowers it, so the exports left nothing to undo.

  If finding 5 failed, the message box names the folder to save in instead.
- [x] **Step 2: [FUSION — Erik runs].** Expected: FAIL, command definition not found.
- [x] **Step 3: Implement the command and the button.**
  - `STLOrientExport.py` follows `SolidInserts.py`. `config.json` is `{"use_custom_panel": true, "panel_id": "CustomPlugins_Panel", "panel_name": "ERIKBUILD"}`. With the custom panel off, the button goes in `MakePanel`, beside `ThreeDprintCmdDef`.
  - The manifest is SolidInserts' with id `STLOrientExport`, version `1.0.0`, the tooltip as its description, and `runOnStartup` true.
  - The icon is a part on a highlighted bottom face, above the bed. Make each size with `sips -s format png -z N N assets/icon.svg --out STLOrientExport/resources/NxN.png`.
- [ ] **Step 4: [FUSION — Erik runs].** Link `STLOrientExport/` into Fusion's AddIns folder like SolidInserts, start the add-in, and run the end-to-end and integration tests. Expected: `0 failed` in both.
- [ ] **Step 5: [FUSION — Erik checks by hand]:**
  - The button is in the ERIKBUILD panel on the Solid tab. With `use_custom_panel` off and the add-in restarted, it is in Utilities › Make, beside 3D Print. Turn it back on.
  - Curved faces and surface bodies can't be picked. With a surface body's face selected first, Export is greyed out.
  - In a saved design with a linked component, exporting its part as STL and as 3MF suggests the right name, puts no `*` on the tab and leaves Undo as it was.
  - A name typed without an extension is saved as `.stl`, and the add-in asks before replacing an existing one. The next Save dialog opens in the folder last used.
  - Replacing a file that is locked in Finder shows why it couldn't be saved, and leaves that file as it was.
  - In PrusaSlicer, one STL and one 3MF lie on the picked face.
- [x] **Step 6: Write `README.md`** (what it does, install, use, limits, tests, licence) in the style of SolidInserts' README, saying which systems it has been tested on. `LICENSE` is FusionTidy's, with this add-in's name and 2026.
- [x] **Step 7: Run the unit tests.** Expected: all pass, with no warnings.
- [x] **Step 8: Checkpoint.** Suggested message: `Add the Export Face Down command`.

---

## Findings

Erik ran the scripts of Task 1 in Fusion 2707.1.38 on macOS on 2026-12-26. Their logs and exported files are in `tests/fusion/output/`, which git ignores.

1. **Holds.** `Block` comes out the same by itself, through `first` and through `second`, as STL and as 3MF: x 0 to 20, y 0 to 30, z −3 to 10, 4,800 mm³.
2. **Holds.** Bracket also comes out in its own coordinates, by itself and through either copy. It measures 5,151 mm³, so `Hidden` is left out and Foot is included. The root component gives the whole design, 10,802 mm³. The 3MFs keep body names and colours.
3. **Wrong for 3MFs from inch designs.** They are in inches: `unit="inch"`, with `Block` 0.787 wide. Fusion's API has no unit setting for 3MFs. STLs from the same design are in millimetres. No 3MF has a transform or a `<components>` element.
4. **Holds.** The depths are 3.0000, 0.0000 and 13.8675 mm, by itself and through either copy. A depth of zero can come out as −0.0. All 8 normals of `Block` point outwards.
5. **Holds.** The running copy of SolidInserts' `command` module was found by its file path, and only once.
6. **Holds for a part that isn't linked.** All six ways of exporting it gave the body's own coordinates. The part picked wasn't a linked one, so **linked components are still unchecked**. The name of the saved design came without a version number.
7. **Holds.** Exporting and the Save dialog work inside a command. Before, during and after it, the design was unmodified, Undo was off and the timeline count stayed at 124.
8. How a dialog behaves, which the plan didn't ask but Task 6 relies on:
   - A flat face selected before the dialog opens is used, and arrives through `inputChanged`.
   - A surface body's face selected before the dialog opens is turned away by `preSelect`. Nothing is selected and `inputChanged` isn't called, so **the note that Review Focus 5 asked for would never appear**.
   - A script can pick a face and press Export.
   - `SelectCommand` ends a dialog with reason 3 (aborted), not 4 (pre-empted), so it can't stand in for another command interrupting.
   - After two dialogs, one Undo took back the last modelling step, so they had left nothing to undo.
