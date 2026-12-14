# CNC Lathe CAD/CAM 0.2.2 test report

## CAD and workflow

- The automated suite includes 145 cases. It includes an actual Qt toolbar, canvas, or document-state scenario for each of the 73 commands. Dialog inputs are scripted where an OS file chooser or data dialog would otherwise require interaction.
- Numerical fixtures cover elliptical and cubic intersections, analytic boundary fragments, opposite-winding and differently split shared edges, closed output, hole reuse, curved trimming, exact affine curve transforms, and offset tolerances.
- DXF tests exercise translated and nested blocks, normal and mirrored arcs, grouped bulged profiles, quadratic degree elevation and cubic round trips, dimensions, layers, lineweights and relative raster companions.
- GUI tests cover snap, ortho, node dragging, layer locks, selection and grouping, undo/redo, and save and restore. Snapshot tests include recovery after an editor process exits and preservation of the original native file.
- Schema 1 through 4 inputs remain supported. No CAM development or machine-ready output was enabled.

## Known limits

- The region solver uses finite tolerances and rejects non-simple or unresolved boundaries. It is not a certified general-purpose topology kernel for arbitrarily ill-conditioned input.
- DXF imports supported planar entities and transforms. Rational or higher-degree splines, clipped external image references and nonplanar geometry are outside the current interchange scope.
- Noncircular offsets and text guide stations use documented chord tolerances. Some specialized operations have narrower input domains, recorded command by command in [the matrix](TOOLBAR_COMPLIANCE.md).
- This environment is Linux. A native Windows desktop, hardware DPI, and Windows security or signing-policy behavior are unverified.

## Windows x64 verification under Wine

- The same 145 tests passed against the Windows Python/Qt runtime under Wine. A separate Linux check compared areas for 24 rotated-ellipse Boolean cases against independently sampled polygon results.
- PyInstaller produced a PE32+ x86-64 GUI executable with version 0.2.2. It passed the frozen smoke test, ordinary launch and close, and Win32 maximize/restore under Wine.
- The Windows Qt UI ran at four reference window sizes and at Qt scale factors 125% and 150% under Wine. Separate captures came from the actual Linux Qt application.
- The NSIS x64 installer passed clean installation, desktop and Start menu shortcut checks, installed launch, reinstall, uninstall and project retention. The v0.2.1 to v0.2.2 upgrade also preserved a test setting and the existing project.
- Wine checks used PySide6 Essentials 6.8.3 and NumPy 2.0.2. The installer is unsigned. Validation on a native Windows installation is still outstanding.
