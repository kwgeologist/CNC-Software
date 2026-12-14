# CNC Lathe CAD/CAM v0.3.8 test report

## Results

| Check | Result |
| --- | --- |
| Linux Qt regression suite | **201 passed**, including all 195 existing regressions. |
| Windows x64 Python and Qt under Wine | **201 passed**. The font test uses the Windows Qt backend. Graphical Drawing regressions use the offscreen backend. |
| High-DPI check | Job Setup and Save As regressions passed with Qt set to 125% scaling. |
| Job Setup | Verified all job types and five datums, unit conversion including thickness, offsets, Z reference, material appearance, scaled preview and commit, cancel, undo and redo, defaults, and native save/reopen. |
| Vector editing | Verified off-page mouse input and snapping, selection and arrow movement, plus straight and cubic connectors between existing arcs and Bézier spans with undo/redo. |
| File operations | Verified New, Open, Save, Save As, recent project ordering, native recovery, and the full DXF round trip for the test profiles. |

The Windows x64 installer passed clean install, reinstall, application launch, both shortcuts, upgrade from v0.3.7, settings and project retention, and uninstall under Wine. All 99 inspected Windows binaries were AMD64. The frozen portable build passed its Wine smoke test after extracting the eight independent ZIPs into one destination.

## Spoke workflow

The running Qt application was used to draw a representative spoke with mouse input and grid snapping on a 20-inch Single Sided page. Its endpoints reached ±11 inches. They remained after native save and reopen. A separate import of the supplied wagon wheel DXF on a 20-inch page produced 25 vectors with axial extents of approximately ±10.958712 inches. The DXF export and reimport preserved the count and bounds within 0.000000001 inch. All 25 vectors were visible after transfer into Machining. The transfer created no operation or toolpath. Six application screenshots cover startup, Job Setup, drawing, reopen, DXF import and the full Machining reference preview.

This verification used the requirements text, the supplied Aspire screenshots and the spoke DXF. A separate beta email was unavailable as a workspace attachment. No native Aspire session was used.

## Remaining Drawing limits

The command audit lists all 73 commands. **61 meet their stated Drawing scenarios and 12 have limitations**. Those include curved topology validation, curved corner treatment and extension, mixed-chain joining by tolerance, limited bitmap tracing, and irregular nesting. See the [command-by-command audit](CNC-Lathe-v0.3.8-Drawing-Audit.md).

Job type, thickness and Z zero are drawing metadata. Double Sided and Rotary use the same planar canvas. Material changes paper appearance. The scale option uses a single proportional XY factor about the drawing datum to preserve curve geometry. Modeling Resolution is inapplicable to this vector Drawing workspace.

v0.3.8 reads earlier project files. Use v0.3.8 or later for projects saved with the new Job Setup fields. Native Windows display scaling and physical machining remain unverified. Machining calculations and machine-ready G-code export restrictions remain unchanged.
