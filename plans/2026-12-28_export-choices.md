# Destination selection

Erik chose a single **Format** dropdown and a single-select **Destination**
row with **File** and **PrusaSlicer3**. The row only chooses the destination.
The highlighted choice shows where **Export** will send the part. Erik
chose to keep the native **Export** and **Cancel** buttons fixed. **Cancel**
closes the command without exporting.

1. Preserve the staged guide, help and screenshots and back up the button
   experiment before changing the dialog. Keep ERIKBUILD and the installed
   slicer settings. Use the existing single-mesh exporter and worker.
2. Test selection and cancellation before changing the controls. Keep File
   as the initial choice and remember the destination after Export. Show
   setup for PrusaSlicer3, expanded until the first successful send of the
   session and available for changing the saved key.
3. Check alignment, legibility and the selected state in Fusion. Check the
   footer on opening and after switching in both directions. Verify
   selection alone does nothing and switching and cancelling never send a
   part or change the remembered choice. Check a valid face is required.
4. Exercise file saving and real slicer delivery with STL and 3MF on a
   local sample. Confirm the orientation, startup, key reuse and cleanup.
5. Refresh the dialog checks, guide screenshots, README, installation
   notes and spec. Run the unit tests and inspect links and the staged
   diff. Leave commits and releases to Erik.

## Results

Checked the installed add-in in Fusion 2707.1.38 on macOS.

- The blue selection switched between **File** and **PrusaSlicer3** without
  exporting. The native **Export** button stayed disabled until a flat
  face was selected and the row was ready. **Cancel** discarded a change
  of destination. Collapsing setup kept the destination on one line.
- Setting Fusion's primary label while the dialog was open changed the
  value returned by the API but left the visible button text unchanged.
  Erik chose a fixed **Export** and **Cancel** footer.
- All 60 unit tests and 48 in-Fusion command checks passed. The command
  test saved a body STL and a whole-component 3MF, read both meshes back,
  checked cancellation and intercepted a separate 3MF transfer locally.
- In a separate live test, the **3MF** export launched PrusaSlicer
  3.0.0-beta1 and added one bearing mount to an empty Bed 1 using the
  saved Keychain entry. The following **STL** export added a second
  mount. Setup was expanded on the first send and collapsed on the next.
- Both live transfers contained 2,120 triangles at High, measured 22 mm
  tall with 2,678.86 mm² resting at Z=0, and left the hub facing up.
  Each temporary file and its folder disappeared after the import.
  Picking the plate on the hub side gave the expected 14.00 mm warning.
