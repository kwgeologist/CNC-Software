# CNC Lathe CAD/CAM v0.3.5 Drawing Guide

## Create

Open a new drawing through Job Setup. Choose a vector tool from **Create Vectors** to open its parameters. The sheet remains clear until you draw or enter values. For exact geometry, enter the parameters and choose **Apply**. The dashed orange preview and dimensions show the draft. Press **Cancel** or **Escape** to leave an unfinished creation. Snap controls apply to canvas input.

For direct drawing, click or drag between the points required by the tool. For example, drag between opposite rectangle corners. A circle uses a center and a radius point. Use Enter or a double-click to finish a polyline. Completed drawing gestures add the object and can be undone.

## Select and modify

Choose **Select** under **Edit Objects** and click an edge. The pick area stays approximately eight screen pixels wide on either side of the pointer as you zoom. Shift-click adds vectors and Ctrl-click toggles them. Drag a window from a blank part of the sheet to select several vectors. A blank click clears selection. Locked layers stay protected.

A selected rectangle opens **Rectangle by Size** with its measured anchor, width, height, and rotation. Rounded and chamfered rectangles expose their corner type and size when the grouped profile matches the rectangle constructor. Change parameters and choose **Apply** to replace the selected geometry in place. A selected circle, ellipse, arc, line or Bézier opens its vector parameters. Other selections use the **Properties** panel. Grouped profiles edited into unsupported shapes remain editable through Properties or the node tools.

Drag a selection handle to move or resize the object. Arrow keys move selected geometry by the configured keyboard increment. Selection dimensions refresh when a move or resize is committed, and when undo or redo restores an inspected object. Save your work as a native project before sharing or closing.
