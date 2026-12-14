"""The 73 requested toolbar entry points, in reference order."""

TOOL_GROUPS = {
    "File Operations": [
        ("new", "New project"), ("open", "Open project"), ("save", "Save project"),
        ("import", "Import vectors"), ("bitmap", "Import bitmap/image"), ("setup", "Job Setup"),
        ("cut", "Cut"), ("copy", "Copy"), ("paste", "Paste"), ("undo", "Undo"), ("redo", "Redo"),
    ],
    "Create Vectors": [
        ("circle", "Circle"), ("ellipse", "Ellipse"), ("rectangle", "Rectangle and square"),
        ("polygon", "Regular polygon"), ("star", "Star"), ("line", "Line and polyline"),
        ("arc", "Circular arc"), ("spline", "Curves and Bézier splines"), ("texture", "Vector texture"),
        ("text", "Text"), ("boxed_text", "Text within bounding box"),
        ("space_text", "Interactive text spacing and curvature"), ("vector_text", "Convert text to editable vectors"),
        ("fit_text", "Fit text along vector"), ("trace", "Trace bitmap into vectors"), ("dimension", "Dimensions"),
    ],
    "Transform Objects": [
        ("move", "Move"), ("scale", "Resize and scale"), ("rotate", "Rotate"), ("mirror", "Mirror"),
        ("distort", "Distort"), ("alignment", "Comprehensive alignment tools"),
    ],
    "Edit Objects": [
        ("select", "Vector selection"), ("nodes", "Node editing"), ("interactive", "Interactive object editing"),
        ("group", "Group"), ("ungroup", "Ungroup"), ("measure", "Measure"), ("weld", "Weld"),
        ("subtract", "Boolean subtraction"), ("intersect", "Boolean intersection"), ("trim_boundary", "Trim to boundary"),
        ("trim", "Interactive trimming"), ("validate", "Vector validation"), ("fillet", "Fillet and chamfer"),
        ("extend", "Extend vectors"), ("fit_curves", "Fit curves to vectors"), ("boundary", "Create vector boundary"),
        ("properties", "Edit object properties"), ("crop", "Crop reference image"), ("join", "Join open vectors"),
        ("join_straight", "Join or close using straight segment"), ("join_curve", "Join or close using smooth curve"),
        ("join_move", "Join or close by moving endpoints"),
    ],
    "Align Objects": [
        ("center_job", "Center in job"), ("center_job_x", "Center horizontally in job"),
        ("center_job_y", "Center vertically in job"), ("align", "Align left"), ("align_right", "Align right"),
        ("align_top", "Align top"), ("align_bottom", "Align bottom"), ("align_centers", "Align object centers"),
        ("align_x", "Align horizontal centers"), ("align_y", "Align vertical centers"),
        ("distribute", "Distribute horizontally"), ("distribute_y", "Distribute vertically"),
    ],
    "Offset and Layout": [
        ("offset", "Offset vectors"), ("array", "Linear array copy"), ("polar_array", "Circular array copy"),
        ("path_array", "Copy objects along a selected vector"), ("plates", "Plate production"), ("nest", "Geometry nesting"),
    ],
}
