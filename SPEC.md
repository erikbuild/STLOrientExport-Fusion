# STLOrientExport

**Status:** approved by Erik on 2026-12-26, including the guesses under To confirm. Items marked † were Claude's choices.

On 2026-12-28 Erik requested direct export to PrusaSlicer through MCP. The original file export remains the default.

## Purpose

Fusion exports a part in whatever position it was modelled in, and its export has no way to choose which side goes on the print bed. In the Prusawire repo, 20 of the 24 3MFs and 67 of the 189 STLs that Fusion wrote don't rest on Z=0.

This add-in puts a button in Fusion's ribbon. Click it, pick the face the part should be printed on, and save the oriented STL or 3MF or send it directly to PrusaSlicer.

## What Erik asked for

- An add-in like the existing ones, with a button in the ribbon.
- It exports an STL or a 3MF.
- You pick a face, and that face becomes the bottom of the file, at Z=0.

## How it works

1. Click **Export Face Down** †. If a face is already selected, it is used.
2. Pick a flat face on a solid body. Curved faces can't be picked.
3. Choose one format from the dropdown and one destination from the two labelled buttons. The selected destination is highlighted. **Cancel** discards changes to the command.
4. Click **Export**. **File** offers a suggested file name and a choice of folder. **PrusaSlicer3** adds one copy to the selected bed without a Save dialog.

```
┌─ EXPORT FACE DOWN ───────────────────────────┐
│  Bottom face     1 selected                  │
│  Include         This body                ▾  │
│  Format          3MF                      ▾  │
│  Refinement      High                     ▾  │
│  Destination     [ File ][ PrusaSlicer3 ]    │
│                                              │
│  3.00 mm of this part is below the face      │
│  you picked, so it won't rest on that face.  │
│                                              │
│                       [ Export ]  [ Cancel ] │
└──────────────────────────────────────────────┘
```

The message at the bottom only appears when something is below the picked face. **File** is the initial destination. **PrusaSlicer3** reveals **PrusaSlicer setup**, which starts expanded until the first successful send of each Fusion session. It then starts collapsed and can be expanded to replace a key.

## Requirements

1. In the saved file, the picked face points down and lies at Z=0, to within 0.001 mm.
2. The part is only turned and moved, never scaled or mirrored. STLs are in millimetres, whatever units the design uses. A 3MF stays in the design's units and says which, as in Fusion's own export †.
3. The design isn't changed: no timeline entry, nothing to undo, and no unsaved-changes mark.
4. Every copy of a component gives the same file, however that copy is placed in the assembly.
5. It works in designs with and without history, and on linked components.
6. A 3MF keeps the body names and colours Fusion writes, and separate bodies stay separate.
7. Cancelling either dialog, or starting another command, saves nothing.
8. If an export fails, a message says why, and any file already in that place is left as it was.

## Design

| | Choice | Why |
|---|---|---|
| Turning † | The smallest turn that points the face down, measured in the part's own component. A face that already points down isn't turned. One that points straight up, give or take 0.06°, is flipped around X first. | Parts modelled square to the axes stay square to the bed. |
| X and Y † | Left as they are after the turn, not centred. | PrusaSlicer 3 centres each part it imports. When it combines several STLs into one multi-colour object, it uses the positions in the files, so centring each file would pull the pieces apart. A single 3MF that is opened instead of imported keeps its position and usually lands off the bed, as Fusion's own do. Centring wouldn't help there, because X=0, Y=0 is a corner of the bed. |
| Include † | **This body**, or **Whole component** with everything visible in it. For a body at the top level, that is the whole design. Starts on This body. | Two of the Fusion 3MFs in Prusawire hold several bodies: the TFT50 cover has 11 and the MMU LCD cover has 12. |
| Format | Starts on 3MF for both destinations. STL is binary. | Erik chose 3MF as the default on 2026-12-28. |
| Refinement † | Fusion's own High, Medium and Low. Starts on High. | Most Fusion STLs in Prusawire have the 10° facets that High gives. |
| File name † | The body's name. If that is still a default like `Body1`, the component's name. For a body at the top level, the design's name without its version number. A whole component uses the component's name. | In 20 of the 24 Fusion 3MFs in Prusawire, every body still has a default name. |
| Something below the picked face † | The dialog says how far down it goes. Export still works. | PrusaSlicer 3 stands a part on its lowest point, so the part won't rest on the picked face. |
| Turning a 3MF † | The turn goes into the coordinates themselves. The preview picture inside the file still shows the part as modelled. | A slicer's "reset rotation" can't undo it. |
| Remembered settings † | Include, format, refinement, destination and folder stay as last used until Fusion closes. Sending to PrusaSlicer leaves the Save folder alone. | Exporting several parts in a row. |
| Button location | A pinned large icon in the Select panel on the Solid tab. Fusion shows the same panel on most of the other design tabs. With `use_custom_panel` turned on in `config.json`, the ERIKBUILD panel on the Solid tab instead. | Erik's choice on 2026-12-27. The switch is the one FusionTidy and CounterboreBridging have, but off by default. |
| Unpinned button | A button unpinned by hand stays unpinned when Fusion restarts. An update may pin it again. | Erik's choice on 2026-12-27. |
| Starts with Fusion † | Yes. | The same as SolidInserts. |

## Approaches

**Picked †: Fusion writes the file and the add-in turns it.** Fusion exports to a temporary file, the add-in turns the coordinates in it, and the result is saved where you chose. The triangles, names and colours are the ones Fusion's own export gives, and the design is never touched. Two existing add-ins, [fusion-exporter](https://github.com/Smengerl/fusion-exporter) and [FusionHeadless](https://github.com/Zergie/FusionHeadless), turn STLs this way. Neither turns 3MFs.

Also considered:

- **The add-in builds the file itself** from the triangles Fusion's API provides. There is no temporary file, but the add-in would need its own STL and 3MF writers. It would also have to match Fusion's refinement, join the triangles into a closed mesh and add the colours back.
- **Turn a copy inside the design,** export the copy and delete it. Fusion does all the file work, but this breaks requirement 3 and leaves a mess in the design if anything fails halfway.

## Direct import into PrusaSlicer

Fusion's [native 3D Print export](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/STLExport_Sample.htm) historically passed a temporary file to the selected utility. Users who wrote custom utilities reported a [filename argument on Windows](https://forums.autodesk.com/t5/fusion-360-ideastation-archived/allow-arguments-to-3d-print-utility/idi-p/7215252) and an [Open Documents event on macOS](https://forums.autodesk.com/t5/fusion-support-forum/solution-for-using-more-than-one-slicer-software-mac-os-only/m-p/13010462). The API has no documented step to turn that file before delivery or to confirm the slicer imported it.

For both destinations, Fusion exports with `sendToPrintUtility` disabled. The add-in turns the same mesh as usual. For PrusaSlicer it puts the result in a temporary folder and sends the absolute path to [PrusaSlicer 3.0.0-beta1's `import_models` tool](https://github.com/prusa3d/PrusaSlicer/blob/version_3.0.0-beta1/src/slic3r-shared/src/Slic3r/App/Mcp/ProjectToolGroup.cpp#L233-L249). This adds geometry to the current project, keeps its print settings and disables unit guessing. PrusaSlicer arranges the added objects.

The worker connects to the local MCP server, launching the slicer without a document if needed. It checks the version and selected bed, sends the import once, and waits for object IDs before reporting success. It cleans up the temporary folder on success or failure. If confirmation is lost, the user is told to check the bed first. The API key goes in the operating system's password store after a successful import.

## Constraints

- It uses only what comes with Fusion's Python 3.14. There is no numpy and nothing to install.
- Turning, file handling and naming don't use Fusion's API, so they can be tested outside Fusion.
- It has the same layout as SolidInserts: the add-in in its own `STLOrientExport` folder, with tests and plans beside it, a README and icons.
- Windows and macOS.

## Not included

- Several parts in one run, or remembering each part's face for the next export.
- Centring, arranging or rotating a part on the bed beyond laying it on its face.
- Surface bodies and mesh bodies.
- ASCII STL, OBJ, and custom refinement numbers.
- Sending to other slicers, slicing the part or starting a print.

## How it is checked

**In Fusion, before building the rest.** The design depends on these:

1. A body in a component that has been moved and rotated exports in the component's own coordinates, as STL and as 3MF. FusionHeadless relies on this for STL.
2. What a whole component exports: which coordinates it uses, whether hidden bodies are left out, and whether subcomponents are included.
3. Fusion's 3MFs hold plain coordinates in millimetres with no separate placement. All 27 Fusion 3MFs in the Prusawire and Positron repos are like that. Inch designs and components with subcomponents still need checking.
4. Exporting leaves no unsaved-changes mark and nothing to undo.

**Automated tests.** Erik runs the ones in Fusion, as with SolidInserts.

- **Unit tests,** outside Fusion: the turn for faces that point down, up, sideways and at an angle; turning real STLs and 3MFs written by Fusion; file names; messages.
- **Integration test,** in Fusion: builds parts, exports them with the add-in's code, reads the files back and checks requirements 1 to 6. The parts include a moved and rotated component, a slanted face, a recessed face, a component with several bodies, an inch design and a design without history.
- **Command test in Fusion.** Drives the installed command and checks the saved STL and 3MF. The operator presses Save twice and Cancel once, then selects PrusaSlicer3 and presses Export. The script checks the temporary 3MF locally, including cleanup and remembered settings.

**End-to-end check.** Send a 3MF with PrusaSlicer closed, then an STL with the slicer running. Use a separate project. Check the selected face is on the bed, one copy arrives per send, the key is reused and the temporary files are removed.

## To confirm

1. **Is one part at a time enough?** The guess is yes. Re-exporting a whole project in one click would mean storing each part's bottom face in the design, which is a larger and different tool. fusion-exporter already does that for STLs.
2. **Should X and Y be centred?** The guess is no. 87 of the STLs in Voron Design's Cascade repo were written by a tool called "STL Orient and Export", and all 87 are centred. No published copy of that tool turned up. If the aim is to match it, centring is a small change.
3. **Is Whole component worth having?** Without it there is one less setting, but parts like the MMU LCD cover would still go through Fusion's own export.
4. **Names.** The button is Export Face Down. The add-in is STLOrientExport, after this folder.
5. **Licence:** GPL v3, as Erik decided on 2026-12-27.
