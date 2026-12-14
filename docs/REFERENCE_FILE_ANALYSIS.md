# Wagon wheel spoke references

| File | Observed contents |
| --- | --- |
| Wagon wheel DXF | AC1009 (R12). One open XY polyline with 26 vertices, all zero bulge and Z elevation. Insertion base is zero. No stored unit declaration. |
| Wagon wheel CamBam project | XML, declares inches. Its source polyline matches all 26 DXF vertices to less than 0.0000000001 in per coordinate. Coordinates span drawing X ±10.9587118445 and drawing Y −1.1750281566 to −0.3131215549. |
| Wagon wheel NC | Inch commands, absolute endpoints, incremental arc centers, XZ arcs, and tool 5. Contains a single finishing sequence and explicit spindle commands. |
| Aspire project | Proprietary compound binary. Geometry and settings were not decoded. |
| Mach3 Turn postprocessor | XML templates for XZ output, X clearance, arc inversion, G91.1 incremental centers and G90.1 absolute centers. Minimum configured arc length is 0.0001. |

The drawing is centered axially around zero. Comparing the long straight sections gives the candidate drawing-to-lathe mapping Z = drawing X and X radius = −drawing Y. The controller's actual work offset, axis directions, and X mode remain unverified. The reference is consistent with radius-valued output, with straight sections around X0.375 and X0.5.

CamBam defines bounds PMin (−10.95, −0.625, 0.1) and PMax (10.95, 0.625, 1.35), and separately specifies stock surface 0.75. These fields do not establish the physical blank or workholding. Finishing operation Lathe1 specifies depth increment 0.1875, X clearance 1.5, plunge feed 3 and cutting feed 4. The NC specifies F3 and F4 but leaves the feed-rate mode implicit. Tool 5 is listed with diameter 0.5 and an unspecified profile. Physical nose geometry and offsets are unknown.

The output initializes with G20, G90, G91.1, G64 and G40. It retracts to X1.5, requests T5 M6, selects G18 and requests M3 S1000. It approaches via Z10.4587, X1.075 and feed moves before the profile. It ends with an X0.925 feed, X1.5 rapid, M5 and M30. The arcs are emitted as G2 with I/K incremental center components. For example, from (X0.375, Z10.1758), I−0.125 and K−0.2165 yield a center at (X0.25, Z9.9593), equally distant from both endpoints within rounding. The toolpath replaces source linear transitions with circular moves and starts the X0.5 section at Z9.9593 versus the drawing vertex at about Z10.2093. This is consistent with computed tool compensation but does not establish the physical insert shape or controller offsets. The NC's spindle requests are reference behavior and are not evidence of electronic spindle control.

The desktop import check reproduced all 25 linear segments. The supplied originals were kept as attachments.
