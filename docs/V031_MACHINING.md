# Machining and Simulation in v0.3.1

## Set up and generate

1. In Drawing, select the edges of one open external profile. Open **Machining** and choose the CAD axis, directions, datum, X programming mode, travel limits and clearance in **Machine Setup**. Stock, tool offsets, travel, groove root and thread radii use physical radius or distance even if the controller displays diameter.
2. Define the actual blank and protected workholding zones in **Stock Setup**. Enter each insert's width, nose radius, active edge height, orientation and estimated support clearance in **Tool Library**. Default examples and the supplied spoke references leave physical machine confirmation open.
3. Add or edit operations using the diagram and **Operation Help** in the properties pane. The tree determines sequence. Apply the settings and generate the paths. The operation and pass controls filter the display. Wheel to zoom, drag to pan, and choose **True scale** to use identical scales on both axes. The rulers and pointer readout show X radius and Z in inches.
4. In **Simulation**, choose **Play**, **Pause**, **Restart** or **Step**. Change the speed or seek with the slider. Operation or pass filters begin with the stock left by preceding movements. Click a diagnostic to inspect the linked movement. The display shows original stock, remaining section, excess and overcut against a selected CAD section. Readouts report section area in in².

### Operations

| Operation | Parameters and behavior |
| --- | --- |
| Roughing | Clips successive axial cuts to the accessible radial envelope. Radial depth limits each level. Allowance remains on the part. **Follow allowance contour after radial passes** adds a cleanup pass over steps and tapers. |
| Finishing | Follows the nose-compensated radial envelope by default. **Follow compensated recess contour** retains allowable Z reversals in the tool-center contour. Inspect the stock and support diagnostics before interpreting a recess trace. |
| Facing | Cuts radially at successive Z planes toward the target face. Specify the stop radius. |
| Grooving | Uses a flat-ended insert and stepped radial plunges across enough axial lanes to cover the specified width. Groove center and width are measured along Z. When a CAD profile is assigned, generation rejects a groove that intersects that section. |
| Threading | Configures a straight external single-start V thread using start and end Z, crest radius, radial depth, pitch, first-pass depth, flank infeed, spring passes, cut direction and optional preview RPM. Pitch is lead for a single start. The view uses an idealized longitudinal section. It does not model spindle phase, pullout or controller macros. Machine-ready output and threading output remain restricted. |

Generation uses the defined blank and settings for each operation. The simulator applies the generated operation sequence to one evolving section, so later movements encounter the material left by preceding operations. It subtracts a sectional cutting footprint swept along each actual cutting movement. Non-cutting motions leave stock intact and are checked for contact. The tool and support model is simplified. The preview excludes holder solids, machine acceleration and timing, actual chuck geometry and real synchronization. It cannot establish physical clearance or cutting safety.

## Reference audit

| Reference | Comparison and implementation |
| --- | --- |
| CamBam 0.9.8 manual, Lathe pp. 49–55 | The manual maps drawing +X to Z, drawing −Y to positive X, and calls for an open profile and radial stock and clearance. Roughing uses radial increments and then a contour pass at the roughing allowance. The same mapping is available as an explicit setup, and roughing now offers an allowance cleanup contour. Clearance moves remain explicit. The application uses its own motion planner and linearized display. |
| Mach3 Turn 1.84, §§4.8, 5.4.7, 7.7 and 10.7 | X programming mode is separate from physical offsets and limits. Controller mode is recorded while travel checks use physical distance. The XZ view stays in physical radius. G32/G76 and postprocessor output remain disabled. |
| Mach3 Threading Guide, §§2 and 6.2, pp. 33–34 | The index pulse establishes spindle timing. Pitch, first depth, infeed angle, clearance and spring passes inform the offline representation. The geometric depth schedule is an approximation and does not run the Mach3 G76 macro. No spindle feedback is assumed. |
| Supplied DXF, CamBam project, NC and Mach3 Turn postprocessor | The DXF and CamBam source share 26 vertices. The supplied NC uses incremental-center XZ arcs and a different tool reference. The CAD stays unchanged. This preview uses an assumed insert solely for numerical comparison. See [the original file analysis](REFERENCE_FILE_ANALYSIS.md). |

## Wagon wheel spoke result

Both strategies were run against the original DXF with the same unconfirmed example blank, tool and setup. Roughing with allowance cleanup generated 605 movements. Radial finishing generated 119 movements. Recess finishing generated 99 movements and retained 12 cutting segments that reverse in Z.

| Finishing strategy | Section left above target in profile span | Section cut below target |
| --- | ---: | ---: |
| Radial envelope | 0.009670 in² | 0.000000 in² at reported precision |
| Recess trace | 0.006380 in² | 0.002200 in² |

The trace reaches part of the previously inaccessible region. With this example tool, the movement-linked diagnostics also show overcut and estimated insert support interference. The spoke still requires a separately verified insert and machining strategy for those shoulders. No physical parameters were confirmed by this comparison.
