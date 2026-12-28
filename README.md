# STLOrientExport for Fusion

<img src="assets/icon.svg" width="96" alt="A part pushed down onto a print bed, with its bottom face in orange">

Lay a part from Autodesk Fusion on the face you pick. Save an STL or 3MF, or send it straight to PrusaSlicer.

Fusion exports a part in the position it was modelled in, which often isn't the way it should be printed. With **Export Face Down** you pick the flat face that goes on the print bed. In the saved file that face points down and lies at Z=0, so the part comes into your slicer the right way up. Your design isn't changed.

## Install

1. For direct export to PrusaSlicer, use the [STLOrientExport folder in this checkout](STLOrientExport/) or the 1.1.0 zip. The [published 1.0.2 zip](https://github.com/erikbuild/STLOrientExport-Fusion/releases/download/v1.0.2/STLOrientExport-1.0.2.zip) only supports saving files.
2. Unzip the download if needed. Copy the entire `STLOrientExport` folder into Fusion's add-ins folder. If updating, stop the add-in first and keep a copy of any custom settings in `config.json`.

   | OS | Add-ins folder |
   | --- | --- |
   | macOS | `~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns/` |
   | Windows | `%AppData%\Autodesk\Autodesk Fusion 360\API\AddIns\` |

   The add-in should work on Windows, but hasn't been tested there yet.

3. In Fusion, open **Utilities › Add-Ins** or press **Shift+S**. Find **STLOrientExport** in the list and turn on its **Run** switch. **Run on Startup** is already ticked, so the add-in starts with Fusion from then on.

**Export Face Down** is now in the **Select** panel on the **Solid** tab. Fusion shows the same panel on most of the other design tabs, so the button is there too.

To put the button in its own toolbar panel instead, **ERIKBUILD** on the **Solid** tab, set `use_custom_panel` to `true` in `STLOrientExport/config.json` and restart the add-in. An update replaces that file, so set it again afterwards.

If you unpin the button in the toolbar, it stays unpinned when Fusion restarts. An update may pin it again.

To run the add-in from a clone of this repository, link the clone's `STLOrientExport` folder with the **+** button in **Utilities › Add-Ins** instead of copying it.

## Use

1. Click **Export Face Down** and pick the flat face the part should lie on. If a face is already selected, it is used.
2. Check the settings and click **Export**.

   | Setting | Choices |
   | --- | --- |
   | **Include** | **This body**, or **Whole component** with everything visible in it. For a body at the top level, that is the whole design. |
   | **Format** | **STL** or **3MF**. A 3MF keeps the names and colours of the bodies. |
   | **Refinement** | **High**, **Medium** or **Low**: how closely the triangles follow curves, as in Fusion's own export. |
   | **Destination** | **Save to file** (default) or [**PrusaSlicer**](#send-to-prusaslicer). |

3. For **Save to file**, choose a folder and name. For **PrusaSlicer**, the part goes straight to the selected bed. Both use the body's name, or the component's when the body still has a default name such as `Body1`.

If something is below the face you picked, the dialog says how far down it goes. You can still export, but in a slicer the part will stand on its lowest point, not on that face.

The settings, including the destination, stay as you last used them until Fusion closes. Sending a part leaves your last Save folder alone.

## Send to PrusaSlicer

Use [PrusaSlicer 3.0.0-beta1](https://github.com/prusa3d/PrusaSlicer/releases/tag/version_3.0.0-beta1) or newer on the same computer. Set it up once.

1. In PrusaSlicer, open **Preferences › Services › MCP server**. Turn on **Enable MCP server**, leave **Require API key** on and click **Copy** beside the API key. Close Preferences and select the bed you want to use.
2. In Fusion, pick a face in **Export Face Down** and choose **Destination › PrusaSlicer**. Paste the key under **PrusaSlicer setup** and click **Export**.
3. After a successful import, the add-in stores the key in macOS Keychain or Windows Credential Manager. Leave the field blank next time. If you change the key in PrusaSlicer, paste the replacement here once.

The add-in connects locally, starts PrusaSlicer if needed, and imports the geometry into the current project with its existing print settings. Fusion stays available during the transfer and confirms the import in the status bar. Each export adds a new copy. PrusaSlicer may arrange bodies from a multi-body 3MF separately.

The add-in removes its temporary file after the transfer. For **Reload from disk** or a permanent copy, use **Save to file**. If Fusion can't confirm an import, check the bed before sending again.

If you changed the MCP port, set `prusaslicer_port` in [config.json](STLOrientExport/config.json) to match (default `16193`). If automatic startup can't find PrusaSlicer, set `prusaslicer_path` to the full path of its macOS `.app` or Windows `.exe`, or start it yourself. Restart the add-in after editing this file. Keep the key out of this file.

## What is in the file

- The triangles, names and colours are the ones Fusion's own export writes. The part is only turned and moved up or down, never scaled or mirrored.
- The turn is the smallest one that points the face down, so a part modelled square to the axes stays square to the bed.
- The part isn't centred. In PrusaSlicer 3, bring a 3MF in with **File › Import**, which puts it on the bed. If you open it or drop it on the window instead, it keeps its position and usually lands off the bed, as Fusion's own 3MFs do.
- Every copy of a component gives the same file, however it is placed in the assembly.
- STLs are binary and in millimetres. A 3MF is in the design's units and says which, as in Fusion's own export.
- The preview picture inside a 3MF still shows the part as modelled.

## Limits

- One part at a time.
- Flat faces on solid bodies only. Surface bodies and mesh bodies can't be exported.
- File export was tested in Fusion 2707.1.38 on macOS. Direct import was tested against PrusaSlicer 3.0.0-beta1's MCP server on macOS. The new dialog still needs an in-Fusion check. Windows hasn't been tested yet.

## Test

The unit tests cover the turn, the STL and 3MF files, names, messages, the command and the MCP exchange. They run a local test server and use dummy keys. Run them with Python 3.12 or later.

```sh
python3 -m unittest discover -s tests/unit -v
```

The Fusion tests run inside Fusion. Link each folder in **Utilities › Add-Ins › Scripts and Add-Ins** with **+**, run it and read the PASS/FAIL lines in the Text Commands palette. The log and the files they save are also in `tests/fusion/output`.

- `tests/fusion/STLOrientExportIntegrationTest` exports a test part with the add-in's code, checks the saved files, and checks which panel the button goes in. Open a saved design with a linked component first.
- `tests/fusion/STLOrientExportCommandTest` drives the running add-in's **Export Face Down** command. Press **Save** in the first two Save dialogs and **Cancel** in the third. It also checks the temporary 3MF and cleanup with the network call replaced, so it leaves your PrusaSlicer projects alone.

The two scripts whose names end in `Spike` record how Fusion itself exports. What they found is in the [plan](plans/2026-12-26_export-face-down.md#findings).

## License

Copyright © 2026 Erik Reynolds. STLOrientExport is licensed under the [GNU General Public License, version 3](LICENSE).
