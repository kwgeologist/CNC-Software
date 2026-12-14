# Interface verification

The v0.2.0 release continues the existing PySide6 application. Its desktop layout uses the supplied CNC rendering as a reference. The engineering illustration, tool icons, and visual styling were created for this application.

The opening screen stores up to 15 recent projects, with paths in tooltips and a context menu for removal. Job Setup edits the drawing sheet, including units, appearance, datum, and offsets. The preview and rulers update as values change. Projects from schema 1 load with default sheet settings. Schema 2 stores setup and the optional drawing-axis mapping. CAD coordinates are displayed as X/Y. Legacy numeric geometry fields remain in their existing storage order in inches. Changing the drawing sheet or units preserves existing geometry. The machine settings map drawing coordinates to lathe coordinates explicitly and default to unconfirmed.

The workspace includes docks for tools, project, layer visibility, properties, and a collapsible command log. Precision entry supports numeric dimensions, canvas point picking, and a dashed preview. The Drawing workspace has one drawing layer. The other workspaces share the current project. Machining exposes controller and axis settings, while Simulation and G-code display their current availability.

## Automated checks

- 13 pytest cases passed on Linux and on Windows Python under Wine. Tests include project setup, display-unit conversion, datum changes, precision drawing, undo, project migration, save/reopen, DXF, and interrupted save.
- App windows were rendered and checked at 1280 × 800, 1366 × 768, 1920 × 1080, and 2560 × 1440 with Qt offscreen on Linux. Additional Qt runs used 125% and 150% scale. Native Windows display scaling remains to be tested.
- Screenshots show the actual app widgets. The demonstration spoke uses illustrative line geometry.
- The x64 executable passed the DXF, project and rendering smoke test under Wine. Setup.exe passed per-user install, both shortcuts, installed launch, reinstall, uninstall and project-file preservation under Wine. A native Windows run and cross-version upgrade remain unverified.
- The Windows x64 portable and installer builds use PySide6 Essentials 6.8.3 and NumPy 2.0.2 for Wine compatibility.

See [the toolbar inventory](TOOLBAR_INVENTORY.md) for supported actions. Curves, dimension annotations, full multilayer editing, additional vector commands, CAM, simulation, and machine-ready output remain pending.
