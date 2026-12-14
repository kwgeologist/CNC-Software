# CNC Lathe CAD/CAM v0.3.7 test report

## Drawing and Machining

The v0.3.6 Machining viewport drew stock and generated toolpaths but had no preview for Drawing vectors. In v0.3.7, visible vectors come directly from the active drawing and are included in the fitted bounds. Selected vectors are orange and can be assigned to operations. Other visible vectors appear as references. Until the axis mapping is set, the preview displays drawing coordinates and identifies that state.

The workflow was exercised in the running application with a mouse-drawn profile and a separately imported copy of the supplied wagon wheel spoke DXF. Neither drawing was saved before entering Machining. The new profile generated finishing motions. The spoke generated roughing and finishing motions. Both workloads produced progressive stock removal in Simulation. The screenshots show Drawing, Machining before and after generation, and Simulation. Offline setup values are for the demonstration.

Automated checks verify viewport fitting with reference geometry beyond the default stock range, selection transfer, operation assignment, an unchanged path after a name-only edit, invalidation after a geometric edit, and a decrease in simulated remaining stock. Machining and stock-removal calculations match v0.3.6. Machine-ready G-code export restrictions remain in effect.

## Context menu and clipboard

The tests exercise right-click selection, existing multiselection, context enablement, locked-layer exclusion, Group and Ungroup, clipboard transfer across drawing windows, preservation of dimensions and appearance, paste undo and redo, the Rename action, Ctrl+D, Properties, and project save/reopen. Existing tests also cover Cut and linked-dimension clipboard behavior. Duplicate places the new vectors 0.1 inch from the originals in each drawing direction. v0.3.7 opens earlier native project files. Use v0.3.7 or later to reopen a project containing vector names.

## Test results

- Linux Qt offscreen: **195 passed**, including all 192 existing tests.
- Windows x64 Python and Qt under Wine: **195 passed**. The system font regression uses the Windows Qt backend. Drawing interaction tests use the offscreen backend.
- The frozen portable build passed its Wine smoke test after the eight independently extractable archives were combined in one destination. Every archive passed CRC and SHA-256 verification.
- The x64 Setup executable passed clean install, reinstall, launch, desktop and Start menu shortcuts, upgrade from v0.3.6, settings and project retention, and uninstall under Wine. The PE audit verified AMD64 for all 99 examined binaries, including Setup.
- Native Windows and physical machine testing remain outstanding.
