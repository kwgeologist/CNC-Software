# v0.2.1 compliance audit

This baseline describes v0.2.0 as found in the existing checkout before remediation. The toolbar matrix tracks individual commands.

| ID | Requirement | Baseline classification | Evidence and deficiency | Corrective action and regression evidence |
| --- | --- | --- | --- | --- |
| UI-01 | Opening, branding, recent files and help | Implemented but deficient | panels.py and desktop.py implement launch, 15 recent paths, tooltips and removal. Generic buttons, an oversized empty list, and a flat illustration weaken the interface. | Compact command rows, empty state, original branding and artwork. Capture the real opening window. |
| UI-02 | Job Setup | Implemented but deficient | panels.py, job.py and tests/test_interface.py implement preview, colors, offsets, defaults and persistence. Controls show hex codes and unit dropdown; datum points float separately. | Group with purpose-built icons, connected datum selector, swatches and radio units. Exercise all five datum positions and both offset states. |
| UI-03 | Drawing, rulers and navigation | Implemented but deficient | sheet.py and desktop.py supply a sheet, adaptive rulers, axes and pan/zoom. Selection handles, independent axes, snapping and status controls are missing. | Add precision modes and overlay, retain view offsets, inspect the actual widgets at target resolutions. |
| UI-04 | Toolbar and menus | Partially implemented | workbench.py and desktop.py maintain fewer than the requested 73 commands and only a subset is operational. | Enumerate the requested commands, share actions across menus and toolbar, audit supported behavior separately from presentation. |
| UI-05 | Original professional icons | Implemented but deficient | icons.py uses scalable original silhouettes but falls through to generic repeated symbols. | Use purpose-drawn assets and generate a contact sheet. Inspect icons visually. |
| UI-06 | Context panels | Partially implemented | workbench.py has exact entry and live previews for basic line tools. Rectangle uses corners and lacks anchor/rotation; analytic curve tools absent. | Add tool-specific numerical and graphical methods. Test actual geometry and capture relevant panels. |
| UI-07 | Explorer, layers and inspector | Partially implemented | desktop.py exposes a static tree, one transient visibility control and line endpoint editing. | Add persistent layers and selection synchronization, layer access controls and entity-aware inspection. Verify lock protection and save/reopen. |
| CAD-01 | Geometry and editing | Partially implemented | project.py and workbench.py store line segments and handle basic creation, transforms, offsets and editing. Curves, dimensions, booleans, text and complex layout remain deficient or absent. | Extend geometry or command coverage with analytic tests. Report each remaining gap. |
| CAD-02 | File exchange | Partially implemented | dxf.py imports and exports straight geometry, validates units, and rejects unsupported entities. | Preserve backed geometry and layer data in DXF where supported. Test round trips and the supplied spoke. |
| CAD-03 | Native project and recovery | Partially implemented | project.py saves atomically and reads schemas 1 and 2; there is no autosave recovery. | Check schema migration, persistence and interrupted save. Track recovery separately. |
| CAD-04 | Undo and clipboard | Implemented but deficient | desktop.py tracks line-list changes and an internal clipboard, excluding sheet and layer edits. | Verify numerical restoration and extend history for drawing modifications. |
| CAM-01 | Machine configuration | Blocked by outstanding machine-specific information | project.py persists unconfirmed controller and axis mapping. No physical confirmation. | Preserve existing configuration and gating. Verify CAD-to-lathe mapping. |
| CAM-02 | CAM, simulation and machine-ready output | Missing | desktop.py exposes informational workspaces only. | Scope of subsequent development. Keep current export restrictions. |
| CAM-03 | Proprietary Aspire file decoding and milling/rotary setup | Not applicable | Earlier protocols specify DXF interchange and lathe CAD. | Preserve supported interchange without using proprietary assets or adding milling controls. |
| PKG-01 | Windows portable, installer and shortcuts | Fully implemented and verified under Wine for v0.2.0 | packaging/portable-installer.nsi and the v0.2.0 verification report document installed launch and uninstall. Native Windows checks remain outstanding. | Rebuild versioned v0.2.1 packages and rerun installer and upgrade checks. |
| QA-01 | Visual captures and desktop scaling | Implemented but deficient | Prior screenshots cover four screens only; native Windows scaling is unverified. | Capture real supported workflows and record the platform and limitations. |

## Remediation verification

| ID | Current classification | Verification status |
| --- | --- | --- |
| UI-01 | Implemented but deficient | Real opening capture shows the rail, brand and image. Recent list paths and context actions remain. Relocated projects can be reopened by browsing; automatic relocation is absent. |
| UI-02 | Fully implemented and verified for the supported planar setup | Ten analytical datum/offset cases, unit conversion and cancel/create flow. The live capture shows radio units, datum geometry and color swatches. |
| UI-03 | Partially implemented | Ruler tests, UI captures, vector selection, independent grid and axes, and precision controls. Advanced constraints and native maximization checks remain outstanding. |
| UI-04 | Partially implemented | 73 entries across the six required groups. The separate matrix identifies unavailable handlers and limitations individually. |
| UI-05 | Implemented but deficient | Original icon set and 73 PNG exports audited in a contact sheet. Native Windows icon appearance and complete visual acceptance remain unverified. |
| UI-06 | Partially implemented | Actual circle, rectangle, arc and dimension panels captured. Analytic curve geometry and rotated rectangle checked numerically. Advanced inputs remain incomplete. |
| UI-07 | Partially implemented | Layer state, lock and undo, active layer, inspector and project tree verified for implemented geometry. No unimplemented CAM data appears as real project contents. Complex/mixed inspectors remain pending. |
| CAD-01 | Partially implemented | Analytic curves, aligned dimensions, line-node changes, arrays, alignments and simple straight-outline booleans. The toolbar matrix and issues register record the missing tools. |
| CAD-02 | Partially implemented | Regression DXFs and supplied spoke verified. Standalone curves, aligned dimensions, and applicable layer fields exchange. Bulged polylines, complex imports and feature types remain limited. |
| CAD-03 | Partially implemented | Schema 3 native round trip, previous schemas, atomic save and save/reopen preserved. Autosave and recovery remain missing. |
| CAD-04 | Partially implemented | Undo includes layer changes and line edits. Clipboard remains internal to the application. |
| CAM-01 | Blocked by outstanding machine-specific information | Controller mode and CAD mapping remain unconfirmed by default. Existing mapping tests pass. |
| CAM-02 | Missing | No toolpath, machine simulation or machine-ready output is enabled. |
| CAM-03 | Not applicable | Proprietary decoding, milling and rotary functionality remain outside this application. |
| PKG-01 | Implemented with non-native verification | The Windows x64 package and installer are tested under Wine. Native Windows execution remains outside this environment. |
| QA-01 | Partially implemented | Twelve widget captures, four desktop sizes, and two additional Qt scale factors. Native Windows DPI, clipping and maximize checks remain due. |
