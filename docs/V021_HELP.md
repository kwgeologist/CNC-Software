# Using CNC Lathe CAD/CAM 0.2.1

1. Create a project. Select units and sheet dimensions, and choose a datum on the miniature rectangle. Offset inputs are enabled by Use offset. Physical machine configuration remains in Machining.
2. Select a drawing tool. The arrows beside Line and Rectangle open related creation methods. Enter exact values or use Pick points on canvas where offered. For three-point arcs, pick the start, intermediate point and end.
3. Use Snap for regular spacing, Ortho for line/polyline constraints, and Osnap for visible endpoints or curve centers. Grid and axes have independent controls. Tools sets coordinate decimals.
4. Select geometry to inspect it. Node Editing lets you drag straight-edge endpoints. Inspector changes and geometry operations can be undone.
5. Use Layers or the layer-row context menu to add, rename, reorder, or style layers. Double-click to activate a layer. The inspector can move selected geometry to another unlocked layer.
6. Select simple closed, straight-edge outlines for booleans. Subtraction uses drawing order. Linear Dimension creates an aligned measurement annotation.
7. Save a native project to preserve geometry, dimensions, layers and job setup. DXF handles the supported planar entities.
