# Changelog

## 0.3.8

- Added drawing job type, thickness, Z zero, material appearance and proportional design scaling to Job Setup.
- Expanded canvas panning beyond the paper and verified full off-page DXF and machining handoff.
- Extended straight and tangent cubic connectors to open lines, arcs and Bézier spans.

## 0.3.7

- Show live Drawing vectors and the current selection in Machining, fit them automatically, and flag edited source profiles for regeneration.
- Add a Drawing context menu, system clipboard transfer, duplicate, and persistent vector names in Properties.

## 0.3.6

- Selected vectors change to a configurable highlight color while keeping their manipulation handles.
- Text editing uses installed scalable font families and styles, with a live preview and a fallback for unavailable fonts.
- Machining and Simulation open before a drawing exists and explain their prerequisites.

## 0.3.5

- Kept the canvas clear when activating drawing tools and added boundary picking at a screen-space tolerance.
- Added in-place parameter editing for rectangles and common single vectors, plus synchronized selection handles and undo/redo.
- Added a versioned x64 installer, complete Windows binary architecture inventory and direct-extraction portable ZIPs.

## 0.3.4

- Added original machining contact sheet loading, local import, and versioned icon sheet export.
- Added hatched operation sections and refined insert bevels, fasteners, and dimensional callouts.
- Refined metallic lighting, motion overlays and diagnostic grouping while preserving the machining model.

## 0.3.3

- Grouped machining inputs and added generation states, operation icons and tool setup illustrations.
- Made rotational 3D the default simulation view and refined controls, tool graphics, diagnostic filters and movement highlighting.
- Added a full workspace screenshot set and a spoke insert-geometry sensitivity check.

## 0.3.2

- Added a synchronized rotational stock view with independent camera controls, fixture illustrations, analysis overlays and toolpath visibility.
- Added categorized, movement-linked findings and a quantified preflight for optional recess tracing.
- Added dimensioned operation illustrations and preserved the analytical XZ simulation and export restrictions.

## 0.3.1

- Added external grooving, offline external thread previews, roughing cleanup and compensated recess tracing.
- Added sequential sectional stock removal and movement-linked verification in the Simulation workspace.
- Added machining diagrams, true-scale views, ruler and coordinate readouts, and context-sensitive help.
- Project schema 6 retains the new machining fields and opens earlier schemas. Machine-ready output remains restricted.

## 0.3.0

- Added immediate mouse creation with live dimensions, selection handles, numerical bounds and keyboard movement.
- Added persistent stock, tool and operation settings plus offline external roughing, finishing and facing previews.
- Added pass filtering, motion playback, fixture and travel checks, and a wagon wheel spoke regression.
- Grooving generation, verified threading and machine-ready G-code remain pending.

## 0.2.2

- Connected all 73 toolbar commands, guarded by the required document and selection state.
- Added atomic autosave and crash recovery, native grouping, style overrides, editable lettering, and embedded image references.
- Added analytic Béziers and grouped rounded rectangular profiles, linked dimensions, and expanded DXF exchange.
- Replaced the toolbar artwork with licensed CAD assets and original technical icons and expanded numerical and graphical regression coverage.
- Added mixed ellipse and Bézier region operations, coincident-boundary handling, and complete toolbar scenario coverage.

## 0.2.1

- Refined the opening window and Job Setup with original artwork, graphical datum selection and color swatches.
- Added the 73-entry toolbar, precision modes, persistent layers and analytic circles, ellipses and arcs.
- Added aligned dimensions, line endpoint editing, straight-outline booleans, alignment and array commands.
- Added schema 3 persistence and supported curve, dimension and layer DXF interchange.

## 0.2.0

- Added opening screen, recent files, project setup, editable sheet options, live datum preview, and scale-aware rulers.
- Added docked project, layer, selection, and command panels with session layout and viewport persistence.
- Added context-sensitive drawing and line editing, undo/redo, and drawing-to-lathe configuration.
- Added an x64 installer definition with per-user Start menu and optional desktop shortcuts.

## 0.1.0

- Added the Qt drawing window, numerical line entry, linear DXF interchange and native project persistence.
- Added controller X-mode settings with an unconfirmed initial state.
- Added regression tests, wagon wheel reference analysis and Windows packaging infrastructure.
