# CNC Lathe CAD/CAM v0.3.2 Test Report

| Verification | Result |
| --- | --- |
| Linux Qt | 173 passed, retaining the existing 170 cases |
| Windows x64 | 173 passed with Windows x64 Python under Wine. Clean installation, desktop and Start menu shortcuts, installed launch, reinstall, v0.3.1 upgrade, project and settings retention, and uninstall passed under Wine. |
| Native Windows and physical machining | Unverified |

Tests cover revolved radial and axial dimensions for recessed and hollow sections, outward mesh normals, replay synchronization, camera and view changes, unchanged final stock polygons, toolpath filters and categorized movement diagnostics. The original wagon wheel DXF drove application screenshot capture and the independent recess verification.

The spoke insert sweep intersects 0.002200 in² of the finished section. The estimated support intersects remaining stock during replay. With recess rejection enabled, the planner rejects the trace. The radial alternative still leaves 0.009670 in² above the target in the profile span. See the [visualization guide](V032_VISUALIZATION.md) for the complete comparison and model limits.

The 3D viewport uses sectional rotational geometry. Chucks, jaws, tailstocks and holders are illustrative and never feed machining calculations. Machine-ready export remains restricted.

The split installer reassembled using Windows cmd under Wine matched the direct Setup.exe byte-for-byte.
