# Requirements

Build a standalone offline Windows desktop application for a two-axis X/Z CNC lathe. The workflow covers precise design, DXF, defining stock and tools, generating and simulating external toolpaths, editing programs, and verified export to Mach3 Turn. Mach3 Turn operates the machine.

- CAD supports analytic entities and dimensions, geometry editing, snapping, undo and redo, and DXF interoperability with explicit units and orientation.
- Native projects preserve drawings, settings, operations and both generated and edited code. Saving is atomic, with recovery and schema migration as the format evolves.
- CAM covers external roughing, finishing, facing, grooving, tapering, and threading. Threading output requires verified synchronization hardware and controller settings.
- Simulation checks clearance, stock, finished geometry, travel and workholding limits. Machine-ready export requires verified machine settings and current validation.
- Windows release includes a standalone executable, installer, shortcuts, help, and upgrade and uninstall testing.
- Release suitability progresses from development to machining validation and then production after physical acceptance.

The initial implementation starts with desktop CAD, project persistence, packaging, and a linear subset of DXF.
