# v0.3.1 regression report

| Verification | Result |
| --- | --- |
| Linux Qt regression suite | 170 passed, including all 164 v0.3.0 cases |
| Linux graphical smoke | Drawing, DXF, persistence, toolpath generation and stock removal passed |
| Windows x64 compatibility | 170 passed with Windows x64 Python under Wine. Clean install, both shortcuts, frozen smoke, reinstall, v0.3.0 upgrade, settings and project retention, and uninstall passed under Wine. |
| Native Windows and physical machining | Unverified |

Additional regressions checked groove width, lane positions and depth increments, pitch, thread depth and spring passes, sequential stock state, section removal, tool travel and workholding checks, rapid interference, motion-linked Qt simulation controls, and a schema 5 to schema 6 machining migration. The original supplied DXF also drove the Machining and Simulation screenshots and the spoke comparison. The existing toolbar, CAD geometry, DXF, project persistence and recovery suite was retained.

The spoke test exercises roughing with allowance cleanup and both finishing strategies. The compensated recess trace reduced sectional excess from 0.009670 to 0.006380 in². The same example showed 0.002200 in² of overcut and movement-linked support interference. The radial finishing example showed zero overcut at the reported precision and left more stock. Sample parameters remain unconfirmed.

The current simulator uses a sectional cutter and support model. There is no full-machine solid collision model. Thread visualization covers straight, single-start external threads. Physics, synchronization, tapered and multi-start cycles, controller macros, and machine-ready export are outside the verified scope. See the [user guide and reference audit](V031_MACHINING.md).

The five-part installer was reassembled with Windows cmd under Wine and compared byte-for-byte with the direct Setup.exe.
