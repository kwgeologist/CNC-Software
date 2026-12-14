# v0.2.1 numerical verification

All 29 automated tests pass on Linux. Existing tests for atomic-write failure, project compatibility, exact entry and DXF remain included.

| Regression | Expected result |
| --- | --- |
| Five datums, offset off and on | Sheet lower-left follows the fractional anchor. Offset (−2, +3) shifts it (+2, −3) only when enabled. |
| Rotated rectangle | A 3 × 2 rectangle at anchor (4, 5) rotated 90° has adjacent corner (4, 8) and opposite corner (2, 8). |
| Three-point arc | (1, 0), (0, −1), (−1, 0) yield center (0, 0), radius 1, sweep −180°, and bounds (−1, −1, 1, 0). Collinear input is rejected. |
| Array | Pitch (2, 1) with two copies produces translations (2, 1) and (4, 2). |
| Alignment | Right-aligned test vectors share X=9. |
| Boolean | The intersection of two known 2 × 2 squares has four edges and perimeter 4. |
| Dimensions | Length of a 3–4–5 diagonal is 5. Offset survives DXF. Screen-sized dimension labels no longer affect mathematical fit. |
| Layers | A lock prevents selection and creation on the active layer. Undo restores access. Sample DXF round trip retains lock, color and dash. |
| Project | Old inch geometry, new curves and dimensions, and layer membership survive project loading or save/reopen as appropriate. |
| Supplied spoke | DXF import produces 25 straight segments. |

Dedicated test coverage for every command, curve boolean topology, and advanced snap and validation rules remains outstanding.
