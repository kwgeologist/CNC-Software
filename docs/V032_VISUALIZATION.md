# CNC Lathe CAD/CAM v0.3.2 visualization

In **Machining**, choose **Stock and fixtures 3D** to inspect the cylindrical blank, illustrative chuck and tailstock, and generated paths. The operation tree and pass control still decide which motions are shown.

In **Simulation**, choose **Rotational 3D** to revolve the current simulated XZ section. Play, step or scrub the same timeline in both views. Drag to rotate, Shift-drag or middle-drag to pan, and use the wheel to zoom. The orientation menu offers isometric, front, top and spindle-end views. **Toolpaths**, **Analysis colors** and **Illustrative fixtures** control the overlays. Switch back to **Analytical 2D** for exact section readouts. Choose a diagnostic category and click a movement to inspect it.

The 3D view is a shaded orthographic display of the same stock polygons, including concave shoulders and interior boundaries. Radius and Z come directly from the sectional simulation. The circumference is tessellated for display. An idealized threaded section becomes rotational rings in this view. The chuck, jaws, tailstock, insert and toolholder are illustrative. Their display sizes and placement are independent of machine verification. The 2D simulation remains the geometry check for the configured sectional cutter, support model, travel limits and workholding zones.

## Wagon wheel spoke

The radial envelope left 0.009670 in² above target through the profile span and recorded zero overcut at the reported precision. Recess tracing left 0.006380 in² and cut 0.002200 in² into the protected section. The cutter sweep against finished CAD reproduced the 0.002200 in² incursion independently of the renderer. The support model had zero overlap against finished CAD in that preflight. It did overlap remaining stock during sequential replay.

A new finishing operation defaults to **Reject modeled recess collisions**, which blocks the example recess trace when enabled. Older projects can still open and replay the trace with a quantified warning. The radial strategy remains available and retains material at the reverse shoulders. The preview did not establish a verified cutting strategy for those regions. Machine-ready export remains restricted.

The visual direction uses conventional commercial turning-workspace conventions such as metallic workpiece shading, split operation and diagnostic panes, and standard camera orientations. Direct access to the Mastercam Lathe and Autodesk Fusion Turning Overview pages returned HTTP 403 in this environment. The artwork and interface are original.
