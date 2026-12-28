# Live export and illustrated user guide

Verify 1.1.0 on macOS with Fusion and PrusaSlicer 3.0.0-beta1. Keep personal
designs, print projects and credentials out of the examples. Leave publishing
and commits to Erik.

1. Check the add-ins folder and any linked installation before copying the
   add-in. Back up any existing installation outside Fusion's search path.
   Preserve its settings and pin state. Check the version and button in Fusion.
2. Open a local sample with a distinctive flat side and a recessed face. Use
   the real **Export Face Down** dialog. Check the warning and save a file.
   Measure the resulting mesh independently of the add-in.
3. Use an empty PrusaSlicer project. Check the selected bed and key requirement,
   send one format with the copied key and the other with the field blank after
   a cold start. Verify the imported geometry, confirmation, credential reuse
   and removal of the temporary folders. Keep credentials out of logs and images.
4. For each defect, reproduce it, write and run a failing regression test,
   make the smallest correction, rerun the tests and repeat the live check
   using the installed copy.
5. Use focused screenshots of the actual controls and sample in a guide
   covering setup, both destinations, mesh choices, warnings and recovery.
   Link it from the README. Inspect every image, check links, run the unit
   suite and record the exact scope of the live results.

## Results

Checked on macOS with Fusion 2707.1.38 and PrusaSlicer 3.0.0-beta1.
The sample was a 92 × 36 mm bearing mount standing on edge. Its plate was
8 mm thick with a hub projecting another 14 mm. The live checks used the
installed add-in and an empty slicer project.

- Both toolbar locations worked. The **Run** switch and **Run on Startup**
  were on. The setup help scrolled at Fusion's default dialog width.
  Shorter text fit in four lines with the whole instruction visible.
- Picking the face around the hub gave a 14.00 mm warning. Picking the
  opposite face cleared it. Both preselection and picking in the dialog worked.
- The installed exporter produced 2,120, 1,104 and 708 triangles at High,
  Medium and Low respectively for both formats. The sample's body revision
  stayed the same. The Save dialog produced a body STL and a whole-component
  3MF. The component contained just the one solid.
- A missing key left the bed empty. Pasting the key and sending the STL
  added one object and created the add-in's Keychain entry.
- With the add-in restarted and the slicer fully closed, sending the 3MF with
  the key field blank launched the slicer and added the named body to Bed 1.
  A subsequent STL added a second object on that bed. The print preset
  stayed the same.
- Independent mesh readings for both saved files and the direct transfers
  gave Z=0 to 22 mm and 2,678.86 mm² of downward-facing contact at High.
  The hub pointed up in the slicer. Each transfer folder disappeared,
  including the one from the missing-key check.

The 55 unit tests passed before and after the dialog edit. The live checks
used a local sample. They didn't exercise a linked cloud assembly or Windows.
