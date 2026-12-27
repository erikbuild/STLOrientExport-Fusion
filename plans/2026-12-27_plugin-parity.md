# Same Panel Option in Every Plugin, First Releases, and a Clean Install

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every plugin has the ERIKBUILD panel as an option that is off by default, and a release to download. Erik's own Fusion runs those releases instead of links to the repositories, with ERIKBUILD on.

**Request:** Erik in chat on 2026-12-27: "can we do the same custom panel (default off) to SolidInserts as well? And all my other plugins to get them on parity?" Then, to the table below: "yes to both, write the plan. at the end, please remove the symlinks into my production Fusion instance, and clean install each of my latest plugin releases there (and [enable] the custom panel on there please)". Gravity is out: "a dead project".

**Reference:** `STLOrientExport/STLOrientExport.py` and [the Select panel plan](2026-12-27_button-in-select-panel.md) in this repository.

## What changes

| Plugin | Button with the option off | Change | Release |
| --- | --- | --- | --- |
| SolidInserts | Solid › Create, as now | Looks its panel up in the design workspace | 1.0.0, its first |
| FusionTidy | Solid › Inspect | Option off, same lookup | 1.1.0, its first |
| CounterboreBridging | Solid › Modify, next to Move/Copy | Option off, button next to Move/Copy | 0.1-erikbuild.1, its first |
| VoronConstruct | Solid › Insert, as now | The option works in an installed copy, panel named ERIKBUILD | 0.5.17-erikbuild.1, its first |
| Ultimate Backup | Its own group on Utilities, as now | Gets the option | 1.3.0 |
| Documentation Toolkit | Keeps its DOCUMENTATION panel | Install steps only | 1.0.0, its first |
| Export Face Down | Solid › Select, as now | None | 1.0.1 stays |

## Findings

1. **Panel ids repeat across workspaces.** SolidInserts and FusionTidy look panels up with `ui.allToolbarPanels.itemById`, and so do CounterboreBridging and VoronConstruct when they stop. For Select that call returned Manufacture's panel. For Create it returns the right one only because of its place in the list. Inspect hasn't been tried.
2. **VoronConstruct's option can't work once installed.** It reads `config.json` from the folder above the add-in, which is `AddIns` itself in an installed copy.
3. **CounterboreBridging's button isn't next to Move/Copy**, although its README says so. `COMMAND_BESIDE_ID` is set and never used, so the button lands at the end of Modify.
4. **A clone or GitHub's own zip gives the wrong folder name** for FusionTidy, CounterboreBridging and the Documentation Toolkit, whose files start with `erikbuild-`. The release zips hold a folder with the right name.
5. **Deleting the links isn't enough.** Fusion's list of add-ins also has the folders behind the SolidInserts and FusionTidy links as entries of their own, and that second SolidInserts is set to start with Fusion.
6. **A tag that starts with `v` could start the original's release workflow** in the VoronConstruct fork. That is why the forks' versions are named differently.
7. **Finn2708 rebuilt CounterboreBridging in October 2026** (2.0.0-dev). The fork stays on the version it has. Taking in the rebuild is a separate job.

## Rules for every task

- Nothing is merged, pushed or published, and nothing in Erik's Fusion is changed, before Erik approves this plan. Approving it covers all of that for these seven plugins.
- Work on a branch `wip/erikbuild-panel`. Commit each step that leaves the tests green. Plain messages, no trailers. Ultimate Backup has its own rules, in its `AGENTS.md` and `.claude/rules/`.
- `config.json` lies in the add-in's folder and has the same three settings everywhere: `use_custom_panel` (`false`), `panel_id` (`CustomPlugins_Panel`) and `panel_name` (`ERIKBUILD`). The names the code falls back on are the same.
- Panels are looked up in the design workspace, both when starting and when stopping, with `design_panel(panel_id)` as in the reference.
- The button checks run from the repositories through the Text Commands box, under a command id and a panel id of their own. They add no links and don't touch a running add-in. Tell Erik before using Fusion.
- Existing tests stay green: SolidInserts 68, FusionTidy 81, Ultimate Backup 250 (1 skipped), Documentation Toolkit 25.
- `gh` commands name the repository with `-R erikbuild/…`, because in a fork `gh` picks the original.
- Leave FusionTidy's untracked `.vscode/` alone.

**The button check** is the one in `STLOrientExportIntegrationTest.check_where_the_button_goes`, with a third case. It starts the add-in's code, notes where the button is, and stops it again: as shipped, in a copy that asks for a panel of its own, and in a copy whose `config.json` isn't valid JSON, where the button must be as shipped.

```python
check(pinned == [expected], '{}, the button is pinned on the Solid tab in {} (expected {})'.format(case, pinned, expected))
check(controls_on_solid_tab() == before, '{}, stopping the add-in leaves the Solid tab as it was'.format(case))
```

**Tests this plan leaves out:** FusionTidy, CounterboreBridging and VoronConstruct get the button check and nothing else. The two forks have no tests at all today. Erik's rules want unit, integration and end-to-end tests in every project, so this needs Erik's explicit OK.

## Review focus

1. **A typing mistake in `config.json`.** The instructions ask people to edit it by hand. The button must still appear, in Fusion's own panel. The button check covers this.
2. **One of several plugins in ERIKBUILD stops.** The panel stays as long as another button is in it. New code in Ultimate Backup, so its Fusion check covers this.
3. **The add-in is copied from a zip into `AddIns`**, not run from a clone. The option must work there too, which it didn't for VoronConstruct.

## Task 1: Start clean

- [x] Commit the pending README edit in FusionTidy (`wip/readme-clone-folder`) and in CounterboreBridging (`wip/readme-folder-name`), and branch from there.
- [x] Clone VoronConstruct, UltimateBackupForFusion and FusionDocumentationToolkit into `~/Code`.

## Task 2: SolidInserts 1.0.0

**Files:** `SolidInserts/SolidInserts.py`, `tests/fusion/support.py`, `tests/fusion/SolidInsertsIntegrationTest/SolidInsertsIntegrationTest.py`, `README.md`, `INSTALL.txt` (new)

- [x] Add the button check to the integration test, expecting `SolidCreatePanel`. Run it in Fusion. Expected: PASS, because the lookup happens to work today. The check guards the next step.
- [x] Use `design_panel` in `run()` and `stop()`. Restart the add-in once. Expected: the integration test and the end-to-end test report `0 failed`.
- [x] Rewrite Install in the README after the one in this repository, and write `INSTALL.txt`.

## Task 3: FusionTidy 1.1.0

**Files:** `erikbuild-FusionTidy.py`, `config.json`, `erikbuild-FusionTidy.manifest`, `tests/fusion/FusionTidyButtonTest/` (new), `README.md`, `INSTALL.txt` (new)

- [x] Write the button check, expecting `InspectPanel`. Run it. Expected: FAIL, the button is in `CustomPlugins_Panel`.
- [x] Set `use_custom_panel` to `false`. Run it and note here which panel the old lookup finds. It found the right one, Inspect.
- [x] Use `design_panel` in `run()` and `stop()`, and change the fall-back names. Expected: PASS.
- [x] Correct the README's Install and Configuration sections, whose example and table name two panels, neither of them ERIKBUILD. Set the manifest to 1.1.0, which the README already says. Write `INSTALL.txt`.

## Task 4: CounterboreBridging 0.1-erikbuild.1

**Files:** `commands/counterboreBridgingDialog/entry.py`, `config.json`, `erikbuild-CounterboreBridging.manifest`, `tests/fusion/CounterboreBridgingButtonTest/` (new), `README.md`, `README_zh.md`, `INSTALL.txt` (new)

- [x] Write the button check, expecting `SolidModifyPanel`, with one check more: as shipped, the button comes right after `FusionMoveCommand`. Run it. Expected: FAIL, the button is in `CustomPlugins_Panel`.
- [x] Set `use_custom_panel` to `false`. Expected: still FAIL, the button is at the end of Modify.
- [x] Pass `COMMAND_BESIDE_ID, False` to `addCommand` in Fusion's own panel, look the panel up in the design workspace in `stop()`, and change the fall-back names. Expected: PASS.
- [x] Update Install in both READMEs, describe the option in the English one, and credit Finn Weithoff's original. Set the manifest's version and write `INSTALL.txt`.

## Task 5: VoronConstruct 0.5.17-erikbuild.1

**Files:** `config.json` → `plugin/config.json`, `plugin/config.py`, `plugin/commands/showConstruct/entry.py`, `plugin/Construct.manifest`, `tests/fusion/VoronConstructButtonTest/` (new), `README.md`, `INSTALL.txt` (new)

- [x] Write the button check, expecting `InsertPanel` as shipped. It works on a temporary copy of `plugin/` with its libraries in `lib/`, and drives `commands/showConstruct/entry.py`. Run it. Expected: the copy that asks for its own panel FAILs, because its `config.json` isn't read.
- [x] Move `config.json` into `plugin/`, read it from the add-in's folder, name the panel ERIKBUILD, and look panels up in the design workspace in `stop()` and `delete_custom_panel_if_empty()`. Expected: PASS.
- [x] Point the README's Install at the fork's release, describe the option, and credit MapleLeafMakers' original. Set the manifest's version and write `INSTALL.txt`.

## Task 6: Ultimate Backup 1.3.0

**Files:** `UltimateBackupForFusion/config.json` (new), `UltimateBackupForFusion/commands/backupCommand/entry.py`, `tests/test_addin.py`, `tests/UltimateBackupForFusionCheck/UltimateBackupForFusionCheck.py`, `README.md`, `CLAUDE.md`, `docs/CHANGELOG.md`, `docs/development.md`, a plan in its own `plans/`

- [x] Run `make install-hooks`, then add two failing checks. A unit test: the install folder ships `config.json` with the option off. A Fusion check: with the option off the button is in **Ultimate Backup** on Utilities, with it on in the named panel on Solid. Stopping removes the button, and the panel too unless another button is in it.
- [x] Read the setting in `start()` and choose the panel there. Remember which one it was, and clean that one up in `stop()`. Expected: both checks PASS, and `check_ribbon` and `check_blocked_start` still do.
- [x] Update the documents and the changelog. Run `make test` and `make preflight`.
- [x] Have the change reviewed with `scripts/codex-review.sh --base main`, as that repository requires, and fix what it finds.
- [x] Set 1.3.0 in the manifest, the installation test and the README.

## Task 7: Documentation Toolkit 1.0.0

**Files:** `README.md`, `INSTALL.txt` (new)

- [x] Rewrite Install in the README: the zip instead of a clone whose folder name doesn't match, and six buttons instead of three.

## Task 8: Review, then publish

- [x] One fresh reviewer reads the changes of tasks 2 to 5 and 7. Fix what matters, test first.
- [x] In each repository: fast-forward `main`, make an annotated tag, build the zip outside the repository, and look inside it.

  | Tag | Zip | The add-in's folder in it |
  | --- | --- | --- |
  | `v1.0.0` | `SolidInserts-1.0.0.zip` | `SolidInserts` |
  | `v1.1.0` | `FusionTidy-1.1.0.zip` | `erikbuild-FusionTidy` |
  | `0.1-erikbuild.1` | `CounterboreBridging-0.1-erikbuild.1.zip` | `erikbuild-CounterboreBridging` |
  | `0.5.17-erikbuild.1` | `Construct-0.5.17-erikbuild.1.zip` | `Construct` |
  | `v1.3.0` | `UltimateBackupForFusion-1.3.0.zip` | `UltimateBackupForFusion` |
  | `v1.0.0` | `FusionDocumentationToolkit-1.0.0.zip` | `erikbuild-FusionDocumentationToolkit` |

  Expected: the add-in's folder with `config.json` in it, plus `INSTALL.txt` and the licence where the repository has one. No `.DS_Store`, `__pycache__`, tests or database. Ultimate Backup's zip keeps its own form, the folder alone.

  For an add-in at the root of its repository:

  ```sh
  git archive --format=zip --output="$OUT/FusionTidy-1.1.0.zip" --add-file=INSTALL.txt --add-file=LICENSE \
    --prefix=erikbuild-FusionTidy/ v1.1.0 erikbuild-FusionTidy.py erikbuild-FusionTidy.manifest config.json \
    resources ':(exclude)resources/.DS_Store'
  ```

  `Construct` also needs its libraries, in versions that run on macOS and Windows alike. Leave out the `bin` folder pip adds:

  ```sh
  python3 -m pip install --target Construct/lib --no-compile --platform any --implementation py --abi none \
    --python-version 3.14 --only-binary=:all: six requests
  ```

- [x] Push the tag, publish the release with install steps and the zip's SHA-256, then push `main`, so that the README never links to a missing file.
- [x] Download each zip through its README's link and compare the SHA-256.

## Task 9: Clean install in Erik's Fusion

- [x] Note the add-ins Fusion lists now, with their folders and whether they start with Fusion.
- [x] Stop Erik's add-ins. Take the two entries that point into `~/Code` off Fusion's list with `Script.unlink()`.
- [x] Remove these eight links with `unlink`, after checking that each one is a link. The repositories behind them stay as they are.

  | In | Links |
  | --- | --- |
  | `API/AddIns` | `STLOrientExport`, `SolidInserts`, `erikbuild-CounterboreBridging`, `erikbuild-FusionTidy` |
  | `API/Scripts` | `STLOrientExportCommandSpike`, `STLOrientExportCommandTest`, `STLOrientExportIntegrationTest`, `STLOrientExportSpike` |

- [x] Move the `Construct` folder from 2023 to `API/AddIns before 2026-12-27/`. Nothing is deleted.
- [x] Copy the add-ins' folders from the zips downloaded in task 8 into `API/AddIns`, and Export Face Down's from its 1.0.1 zip.
- [x] Copy `db.sqlite3` from the old `Construct` into the new one. It holds Erik's Voron Construct settings and collections.
- [x] Set `use_custom_panel` to `true` in the installed `config.json` of six add-ins. The Documentation Toolkit already has its own panel on.
- [x] Start all seven and set each to run when Fusion starts. FusionTidy and Ultimate Backup ship with that off.
- [x] Erik restarts Fusion, because that closes open designs.
- [ ] Check after the restart:
  - Fusion lists each of the seven once, from `API/AddIns`, running and set to start with Fusion. Nothing points into `~/Code`.
  - ERIKBUILD on Solid holds six pinned buttons: Export Face Down, Insert Seats, FusionTidy, Counterbore Bridging, Load the Construct and Run Backup. DOCUMENTATION holds its six. None of the twelve is in another panel.
  - A click on each ERIKBUILD button and on Configure Capture opens its window. Cancel each one. Voron Construct shows Erik's collections.
  - Text Commands shows no errors.

**To go back:** link the repositories again with `ln -s` and move the old `Construct` folder back.

## Task 10: A button shows in one panel only

Erik after the restart: "Voron Construct shows in both INSERT and my custom panel, it should be either or." Insert Seats, FusionTidy and Export Face Down were doubled too, in CREATE, INSPECT and SELECT.

**Cause:** Fusion remembers the pinned commands for each panel (`ToolbarCustomizationXMLString` in its options, synced through the account). `deleteMe()` on a button leaves its pin there, only `isPromoted = False` removes it. When the option moves a button into ERIKBUILD, the pin in its usual panel stays, and Fusion draws the button in both from its next start on. The API doesn't report such a pin, so the checks in task 9 missed it. `Toolkit.cmdToolbar` prints the toolbar as drawn, `Options.Get ToolbarCustomizationXMLString` the remembered pins.

**Fix:** At its start, an add-in whose button isn't in its usual panel removes the pin left there. Not when it stops, because Fusion saves its options before it stops the add-ins. The other direction needs nothing: Fusion forgets a pin in ERIKBUILD when another add-in pins a button there.

```python
def remove_leftover_pin(panel_id, definition):
    """Unpins the command in a panel that doesn't hold its button. Fusion remembers the pins of each panel, and would
    show the button there as well."""
    panel = design_panel(panel_id)
    if panel:
        control = panel.controls.itemById(definition.id) or panel.controls.addCommand(definition)
        control.isPromoted = False
        control.deleteMe()
```

- [x] In SolidInserts, FusionTidy, Counterbore Bridging, Voron Construct, Export Face Down and the Documentation Toolkit, on a branch each:
  - The in-Fusion check starts the add-in as shipped, then with the panel on, and expects Fusion to remember the button's pin in the panel that holds it and nowhere else. It fails first.
  - Add the function and call it when `panel.id != PANEL_ID`. The check passes, and so do the other suites.
  - The check takes the pins of its test button away again.
- [x] Ultimate Backup stays as it is: its usual place is a group of its own, which doesn't exist while the panel is on.
- [x] Raise the versions: SolidInserts 1.0.1, FusionTidy 1.1.1, Counterbore Bridging 0.1-erikbuild.2, Voron Construct 0.5.17-erikbuild.2, Export Face Down 1.0.2, Documentation Toolkit 1.0.1. Build the zips.
- [x] Install these zips in Erik's Fusion while the old pins are still there. Erik restarts Fusion once more, and the four doubles are gone from the toolbar as drawn.
- [x] Remove from Erik's Fusion what the add-ins can't know about: Export Face Down's pin in UTILITIES › MAKE from before its first release, the pins of the test buttons, and the six entries into `~/Code` that Fusion kept in `JSLoadedScriptsinfo` (only while Fusion is closed).
- [ ] After Erik's OK: merge, tag, push and publish. Erik gave it on 2026-12-27, together with task 11, which goes into the same releases.

## Task 11: A button unpinned by hand stays unpinned

After the fix Erik unpinned four of the buttons by hand. All seven add-ins pin their buttons each time they start, so those would be back at the next start. Asked whether a button they unpin should stay unpinned, in all seven plugins and in the same releases, Erik said yes. An update may pin it again once.

**How:** When an add-in stops, it reads `isPromoted` of its button. If the button is unpinned, the add-in leaves an empty file in its folder, `<command id>.unpinned`. If it's pinned, that file goes away. At its start the add-in pins the button unless the file is there. So most people never get such a file, and there is nothing in it to go wrong. `isPromotedByDefault` stays on, so that resetting the toolbar in Fusion pins the button again.

```python
def unpinned_marker(cmd_id):
    """The file that exists while the user has this button unpinned."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), cmd_id + '.unpinned')


def remember_pin(control):
    """Keeps for the next start whether the user has the button pinned, if this folder can be written."""
    marker = unpinned_marker(control.id)
    try:
        if control.isPromoted:
            os.remove(marker)
        else:
            open(marker, 'w').close()
    except OSError:
        pass
```

**Measured before writing it:** `isPromoted` reports what someone did by hand in the toolbar. It reads the same in Design, Manufacture and Render, and after the last design is closed. It also does while Fusion quits, which I checked with a real quit, because a wrong "unpinned" there would take every button off the toolbar. While Fusion starts, it leaves the pins alone until all add-ins have started, so an unpinned button stays unpinned even if its add-in comes first.

**Fusion's own rule:** In a panel whose buttons have icons, Fusion always keeps at least one of them pinned. After the last one is unpinned, it pins the panel's first button. So the checks unpin the test button beside another pinned one, and Ultimate Backup's button can only be unpinned in the ERIKBUILD panel, because it's alone in its own group.

- [x] In all seven, the in-Fusion check starts a copy of the add-in, unpins the test button, stops and starts the add-in, and expects the button in its panel but not pinned. Then it pins the button and expects it pinned after the next start. It fails first.
- [x] Add the two functions, call `remember_pin` before the button is deleted in `stop()`, and pin the button only if there is no file. Put `*.unpinned` into `.gitignore`. The checks and all other suites pass.
- [ ] Ultimate Backup becomes 1.3.1, with its changelog, `make test`, `make preflight` and the Codex review that repository asks for. The other versions stay as raised in task 10, because they aren't published yet.
- [ ] Build the zips and install them in Erik's Fusion. The four buttons Erik unpinned get their files, because the running add-ins can't write them yet.
- [ ] Quit Fusion and start it: the four are unpinned, the other eight pinned. Unpin another one in the toolbar, quit and start: it's unpinned. Pin it in the toolbar, quit and start: it's pinned.
- [ ] Do the check after the restart from task 9.
- [ ] Publish the seven releases, and compare each download with its zip.
