# CNC Lathe CAD/CAM v0.3.3 Visualization Guide

## Machining and setup

The operation tree displays sequence numbers, toolpath visibility, and generation state. **Review** flags a modeled recess issue on a generated path. **Blocked** indicates an operation that failed generation. Hover over the state for details or use **Generation details** to review every warning and error. The properties pane groups operation and tool, operation geometry, cutting conditions, and clearance and accessibility. Numeric fields keep the model's units and accept fractional values on fields declared as decimals. Collapsing a group retains its draft values.

The Tool Library illustrates five holder and insert types. Selecting orientation changes the solid's handedness. Width and nose values update the illustration, while offsets and edge height update its callouts. Apply Tool Changes commits the current tool. Stock Setup revolves the live blank dimensions and shows the axial exclusions alongside illustrative chuck jaws and tailstock.

## Simulation

Rotational 3D is the default. Choose **Analytical 2D** for section rulers and coordinate readouts. Use the standard orientation picker, the zoom buttons, and **Fit view**. Drag to orbit, Shift-drag or middle-drag to pan, and scroll to zoom. Select a diagnostic to seek to its exact movement and highlight the corresponding segment in either view. Filters narrow findings by category, severity, or operation. The status strip shows the active coordinate, motion and measured remaining stock.

The two views share the same simulation. Changing views, palette, camera, illustrative hardware or path visibility leaves the computed section unchanged. The displayed thread is a rotational representation of the existing sectional thread model. Chuck, tailstock, toolholder silhouettes, and visual cutting angles are illustrative. Machine-ready G-code remains restricted.

## Spoke recess investigation

The comparison holds the spoke profile, roughing routine and simulation constant and changes the illustrative finishing insert geometry. Areas are in in². The 0.045 in illustrative width and 0.010 in rear clearance are model inputs for this sensitivity run. They do not establish a usable insert or machine setup.

| Nose radius (in) | Active edge height (in) | Excess | Overcut | Finishing support findings |
| ---: | ---: | ---: | ---: | ---: |
| 0.015 | 0.125 | 0.006380 | 0.002200 | 1 |
| 0.015 | 0.015 | 0.007022 | 0.000553 | 15 |
| 0.010 | 0.022 | 0.016719 | 0.000840 | 19 |
| 0.005 | 0.008 | 0.192925 | 0.000306 | 95 |
| 0.005 | 0.001 | 0.346636 | 0.000000 | 95 |

Changing the modeled insert can reduce overcut while leaving more stock or increasing support contact. No case in this sweep simultaneously cleared the model's overcut, residual-stock and support concerns. The prior radial envelope remains the comparison at 0.009670 in² excess and zero overcut at reported precision. The original recess warning and rejection behavior remains available.

## Visual audit

The audit compared the workspace against the supplied CAD/CAM reference images and addressed repeated toolbar icons, truncated operation names, an Apply button below the visible pane, unlabeled orientation, and the absence of severity and operation filters. The release screenshots show real application panes, generated paths, and simulated stock. Autodesk Fusion Turning and Mastercam Lathe public reference URLs returned HTTP 403 in the Cloud environment. The interface and tool artwork are original.
