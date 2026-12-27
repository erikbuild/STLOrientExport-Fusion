# Button in the Select Panel, and GPL v3

**Goal:** Export Face Down is a pinned large icon in Fusion's own **Select** panel on the **Solid** tab. The ERIKBUILD panel stays as an option, off by default. The licence becomes GPL v3.

**Spec:** Erik's requests in chat on 2026-12-27: "make the inclusion in the erikbuild panel optional (off by default). Else, it should be a pinned large icon in the SELECT panel in the SOLID ribbon", and "GPL v3 btw." [SPEC.md](../SPEC.md) is updated to match.

## Findings

Read from Fusion 2707.1.38 with a script on 2026-12-27:

1. **Three panels have the id `SelectPanel`.** `ui.allToolbarPanels.itemById`, which the add-in uses so far, finds Manufacture's. Changing only the id would put the button in the wrong workspace. The design workspace's own `toolbarPanels.itemById` finds the right one, and also the custom panel and the fallback.
2. **The design workspace has one Select panel for all its tabs.** The button also shows on Surface, Sheet Metal, Plastic, Utilities and Model-Based Definition, and on tabs such as Sketch while they are open. Only a panel of the add-in's own, like ERIKBUILD, can be on the Solid tab alone.

## Steps

- [x] **Step 1: Write the failing checks.**
  - `support.panels_pinning(cmd_id)` lists the panels on the Solid tab where a command is pinned.
  - The integration test starts the add-in from its folder and stops it again, under a command id of its own, so the running add-in isn't touched. As shipped, the button is pinned in `SelectPanel` only. In a copy whose `config.json` asks for its own panel, it is pinned in that panel only. Stopping leaves the Solid tab as it was.
  - The end-to-end test checks that the running add-in's button is pinned in one panel on the Solid tab, and logs which.
- [x] **Step 2: Run the new checks in Fusion.** Expected: FAIL as shipped, because the button goes to `CustomPlugins_Panel`.
- [x] **Step 3: Change only the default and the id:** `use_custom_panel` is `false` in `config.json`, and `PANEL_ID = 'SelectPanel'`. Run the checks. Expected: still FAIL, because of finding 1.
- [x] **Step 4: Look panels up in the design workspace** with `design_panel(panel_id)`, both when starting and when stopping. Run the checks. Expected: PASS.
- [x] **Step 5: Restart the add-in in Fusion and run both test scripts.** Expected: `0 failed`. On 2026-12-27 the integration test passed 72 checks and the end-to-end test 30, with 0 failed.
- [x] **Step 6: Look at it in Fusion.** The button is a pinned large icon in Select on the Solid tab, and a click on it opens the dialog. ERIKBUILD keeps the other add-ins' buttons.
- [x] **Step 7: Update `README.md` and `SPEC.md`.**
- [x] **Step 8: Replace `LICENSE`** with the GPL v3 text from gnu.org, and say so in `README.md` and `SPEC.md`.

Unit tests and lint stay clean throughout. Claude commits, but asks before merging or pushing.
