# STLOrientExport for Fusion

<img src="assets/icon.svg" align="right" width="72" alt="A part pushed down onto a print bed, with its bottom face in orange">

Pick the face that should touch the print bed. **Export Face Down** turns the exported mesh until that face points down at Z=0. Save a 3MF or STL, or send it straight to PrusaSlicer. Your Fusion design stays where it is.

| In Fusion, pick the flat back | In PrusaSlicer, check that the hub points up |
| --- | --- |
| <img src="assets/guide/bottom-face.png" width="395" alt="The broad blue face on an upright bearing mount, with two bolt holes and a centre bore"> | <img src="assets/guide/bed.png" width="395" alt="The same mount lying flat on the print bed with all three holes vertical"> |

**[Download v1.2.0](https://github.com/erikbuild/STLOrientExport-Fusion/releases/download/v1.2.0/STLOrientExport-1.2.0.zip)** · [Install](#install-the-add-in) · [Pick a face](#pick-the-bottom-face) · [Save a file](#save-a-file) · [Send to PrusaSlicer](#send-to-prusaslicer) · [Troubleshooting](#troubleshooting)

## Install the add-in

<details>
<summary><strong>Show installation and update steps for macOS and Windows</strong></summary>

1. Download [STLOrientExport-1.2.0.zip](https://github.com/erikbuild/STLOrientExport-Fusion/releases/download/v1.2.0/STLOrientExport-1.2.0.zip) and unzip it. Find the `STLOrientExport` folder containing `STLOrientExport.manifest` and `STLOrientExport.py`.
2. If you're updating, press **Shift+S** in Fusion and turn off **Run** for STLOrientExport. Back up the entire installed folder somewhere outside **AddIns**.
3. Copy the folder containing the manifest into the directory for your system. On a Mac, paste the path into Finder's **Go › Go to Folder**. On Windows, use the File Explorer address bar.

   | System | Add-ins directory |
   | --- | --- |
   | macOS | `~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns/` |
   | Windows | `%AppData%\Autodesk\Autodesk Fusion 360\API\AddIns\` |

   Windows hasn't been tested yet.

4. Check that the path ends in `AddIns/STLOrientExport/STLOrientExport.manifest`. Include the `resources` folder, which contains the toolbar icons and the destination buttons. If you backed up a copy, transfer your settings into the installed `config.json`. Keep any extra fields that came with this version.
5. Open **Utilities › Add-Ins** or press **Shift+S**. Search for **STLOrientExport**. Check the version, turn on **Run** if needed and leave **Run on Startup** checked.

![Scripts and Add-Ins filtered to STLOrientExport, showing Run on, Run on Startup checked and version 1.2.0](assets/guide/run-add-in.png)

If you work from a clone of this repository, you can use **+** in **Scripts and Add-Ins** to link the [STLOrientExport folder](STLOrientExport/) directly.

</details>

## Find the button

Open a design and look on the **Solid** tab for the dark square with an orange arrow pointing down onto a white part.

| Default location | Optional custom panel |
| --- | --- |
| ![Export Face Down at the right of the Select panel](assets/guide/toolbar.png) | ![Export Face Down in the ERIKBUILD panel](assets/guide/erikbuild.png) |
| **Select** also appears on several other design tabs. | For **ERIKBUILD**, set `"use_custom_panel": true` in the installed [config.json](STLOrientExport/config.json) and restart the add-in. |

If the icon is unpinned, open the panel's drop-down menu and choose **Export Face Down** there. It stays unpinned across restarts. An update may pin it again. To restart just the add-in, switch **Run** off and back on in **Scripts and Add-Ins**.

## Pick the bottom face

1. Click **Export Face Down**, then pick one flat face on a solid body. You can also select the face before you open the command.
2. Check that **Bottom face** says **1 selected**. For the bearing mount, pick the broad flat back shown above. A flat face can have holes in it. The curved walls inside the holes can't be selected.
3. To change your choice, click the **×** beside **1 selected**, turn the view if necessary and pick another face.

### Choose what to export

| Setting | When to use it |
| --- | --- |
| **Include › This body** | Print just the solid you clicked. Use this for one part in an assembly. |
| **Include › Whole component** | Include the other visible bodies and visible parts in nested components. If the body belongs to the top level, this includes the whole visible design. Hide anything you want to leave out. |
| **Format › 3MF** (default) | Keep separate bodies, their names, colours and the units Fusion wrote. PrusaSlicer can arrange the bodies separately, so check their positions after import. |
| **Format › STL** | Use a binary mesh in millimetres for a single part. STL doesn't carry body names or colours. |
| **Refinement** | Start with **High** for round holes and curved edges. **Medium** and **Low** use fewer triangles and can leave visible flat spots on curves. |
| **Destination** | Select **File** (default) to save a copy or **PrusaSlicer3** to add the part to a print bed. The blue button shows the current choice. |

Refinement controls the mesh. Choose the layer height in your slicer. For this mount, High gave 2,120 triangles, Medium 1,104 and Low 708 in either format.

Choose one format from the dropdown and one destination. You can change either choice until you click **Export**. **Cancel** closes the dialog and discards your changes. The next time you open it, Fusion shows the settings from your last export.

### If the part extends below the face

| The hub sticks out beyond the blue face | Fusion reports how far |
| --- | --- |
| <img src="assets/guide/hub.png" width="405" alt="The plate on the hub side is selected in blue. The orange hub projects past it."> | ![Export Face Down warns that 14.00 mm of the part is below the picked face](assets/guide/warning.png) |

Here the hub would touch the bed first, leaving the plate **14 mm above it**. Export still works. To put the plate on the bed, clear the selection and pick the flat back. If the warning appears only with **Whole component**, check for another visible body below the face.

## Save a file

Choose **File** for a permanent copy, for another slicer or for **Reload from disk**. Leave **Format** on **3MF** or choose **STL** as shown here.

| 1. Select **File** and click **Export**. | 2. Choose a folder, check the name and click **Save**. |
| --- | --- |
| ![Fusion with This body, STL, High and File selected above Export and Cancel](assets/guide/save-to-file.png) | ![macOS Save dialog suggesting Bearing mount.stl in Sample exports](assets/guide/save-as.png) |

The add-in suggests the body name. If it's still a default like `Body1`, it uses the component or design name. A whole component uses its own name. You can edit the suggestion. Cancelling either dialog writes nothing.

In PrusaSlicer 3, use **File › Import** for a saved 3MF. Opening it as a project or dropping it onto the window can put it off the bed because the file keeps its X and Y position. The thumbnail inside the 3MF can still show the original orientation.

## Send to PrusaSlicer

Use [PrusaSlicer 3.0.0-beta1](https://github.com/prusa3d/PrusaSlicer/releases/tag/version_3.0.0-beta1) or later on the same computer. The local MCP server lets Fusion add geometry to the selected bed while keeping the project's print settings.

### Set up the connection

1. Open **Preferences** in PrusaSlicer. On macOS choose **PrusaSlicer › Settings**.
2. Select **Services** and scroll to **MCP server**. Turn on **Enable MCP server** and keep **Require API key** on. The default port is `16193`.

   ![MCP server enabled on port 16193 with Require API key on](assets/guide/mcp-server.png)

3. Check that **Status** says **Running**. Click **Copy** on the **API key** row, just above **Status**.
4. Close Preferences. Choose the project and bed you want to receive the part. For a first try, start with an empty project and select **Bed 1**.

### Send the part

1. In Fusion, pick the bottom face, choose **STL** or **3MF** and select **PrusaSlicer3** in the **Destination** row.
2. For the first connection, paste the key into **API key** under **PrusaSlicer setup**. Check that dots appear. If you already saved the key, leave the field blank. Click **Export** to send one copy directly to the selected bed.

   ![Fusion with 3MF and PrusaSlicer3 selected, setup expanded and the key field empty](assets/guide/send-to-prusaslicer.png)

3. Watch the lower right of Fusion for confirmation, then check the object list and orientation in PrusaSlicer. The part should rest on the face you picked. You can still choose print settings and preview the slice before printing.

   ![Fusion confirms that Bearing mount.3mf was added to PrusaSlicer](assets/guide/confirmation.png)

After a successful import the add-in saves the key in macOS Keychain or Windows Credential Manager. **PrusaSlicer setup** opens expanded until the first successful send of each Fusion session. It then starts collapsed. Expand it to replace a changed key. Keep keys out of `config.json`.

PrusaSlicer starts automatically if it's closed. When you want a specific project, open it and select its bed first. Each export adds another copy. Here the first send used 3MF and the second used STL.

![Bed 1 contains two objects, Bearing mount from the 3MF and Bearing mount.stl](assets/guide/bed-objects.png)

The add-in removes its temporary file after the transfer. Save the slicer project to keep the layout. Fusion remembers your choices while the add-in is running, and sending a part leaves your last Save folder alone.

## Troubleshooting

| What you see | What to check |
| --- | --- |
| No toolbar button | Press **Shift+S** and check **Run** and **Version**. Look in the panel menu if the button was unpinned. |
| **Destination** is missing or blank | Check that you installed the entire `STLOrientExport` folder, including `resources/destination.html`. Restart the add-in after copying it. |
| **Export** is greyed out | Select a flat face on a solid. A surface body, a mesh body or a curved face won't work. |
| PrusaSlicer doesn't start | Open it manually. If that works, set `prusaslicer_path` in the installed `config.json` to the full path of the macOS `.app` or Windows `.exe`. Restart the add-in. |
| Fusion can't connect | Check **Services › MCP server** and close any startup dialogs. If you changed the port, set `prusaslicer_port` to the same number in `config.json` and restart the add-in. |
| The key is rejected or can't be read | Copy **API key** again and paste it in **PrusaSlicer setup**. Each port has its own saved key. If Fusion says the part arrived but the key couldn't be saved, paste it on the next export. |
| No bed selected or a dialog is open | Finish the dialog in PrusaSlicer and select a bed in the object list. |
| Import wasn't confirmed | **Check the bed before retrying.** The part may already be there. |
| **Reload from disk** can't find the model | Select **File** in Fusion and import the saved copy. The direct transfer uses a temporary file. |

See [INSTALL.txt](INSTALL.txt) for removal instructions, including how to delete a saved key.

## What is in the file

- The triangles, names and colours are the ones Fusion's own export writes. The part is only turned and moved up or down, never scaled or mirrored.
- The turn is the smallest one that points the face down, so a part modelled square to the axes stays square to the bed.
- Every copy of a component gives the same file, however it is placed in the assembly.

## Limits

- One part at a time.
- Flat faces on solid bodies only. Surface bodies and mesh bodies can't be exported.
- Both destinations were tested with STL and 3MF in Fusion 2707.1.38 on macOS. [The live checks](plans/2026-12-28_live-export-guide.md#results) included automatic startup of PrusaSlicer 3.0.0-beta1 and reuse of the key from Keychain. Windows hasn't been tested yet.

## Test

The unit tests cover the turn, the STL and 3MF files, names, messages, the command and the MCP exchange. They run a local test server and use dummy keys. Run them with Python 3.12 or later.

```sh
python3 -m unittest discover -s tests/unit -v
```

The Fusion tests run inside Fusion. Link each folder in **Utilities › Add-Ins › Scripts and Add-Ins** with **+**, run it and read the PASS/FAIL lines in the Text Commands palette. The log and the files they save are also in `tests/fusion/output`.

- `tests/fusion/STLOrientExportIntegrationTest` exports a test part with the add-in's code, checks the saved files, and checks which panel the button goes in. Open a saved design with a linked component first.
- `tests/fusion/STLOrientExportCommandTest` drives the running add-in's **Export Face Down** command. Press **Save** in the first two Save dialogs and **Cancel** in the third. When the command pauses on the last 3MF, select **PrusaSlicer3**, leave the key blank and click **Export**. The script intercepts the transfer to check the file and cleanup locally. [The live checks](plans/2026-12-28_export-choices.md#results) cover delivery to a separate PrusaSlicer project.

The two scripts whose names end in `Spike` record how Fusion itself exports. What they found is in the [plan](plans/2026-12-26_export-face-down.md#findings).

## License

Copyright © 2026 Erik Reynolds. STLOrientExport is licensed under the [GNU General Public License, version 3](LICENSE).
