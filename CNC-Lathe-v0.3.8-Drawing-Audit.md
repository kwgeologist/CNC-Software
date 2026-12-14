# CNC Lathe CAD/CAM v0.3.8 Drawing command audit

Complete means the command performs the stated Drawing scenario with an asserted result. Incomplete commands are usable within the limits described. Model-resolution settings are outside this planar vector workspace. There are no inapplicable toolbar commands.

## File Operations

| Command | Status | Functional evidence | Scope |
| --- | --- | --- | --- |
| New project (`new`) | Complete | New commits blank geometry; Setup cancel retains the exact edge. (test_new_and_setup_toolbar_retain_existing_geometry_on_cancel) | Result verified for the scenario shown. |
| Open project (`open`) | Complete | Exact document, clipboard and undo/redo state. (test_file_commands_save_open_copy_cut_paste_undo_redo) | Result verified for the scenario shown. |
| Save project (`save`) | Complete | Exact document, clipboard and undo/redo state. (test_file_commands_save_open_copy_cut_paste_undo_redo) | Result verified for the scenario shown. |
| Import vectors (`import`) | Complete | Ellipse bounds and type from a real DXF. (test_dxf_import_toolbar_and_exact_entities) | Planar DXF with nested blocks, rotated/mirrored curves, planar image companions and nonrational splines of degree 1–3. Clipped, nonplanar and rational or higher-degree content is rejected. |
| Import bitmap/image (`bitmap`) | Complete | Image dimensions, physical crop placement and trace extent. (test_bitmap_import_crop_trace_toolbar) | Imports common raster formats into the project. Placement is editable through Properties. |
| Job Setup (`setup`) | Complete | New commits blank geometry; Setup cancel retains the exact edge. (test_new_and_setup_toolbar_retain_existing_geometry_on_cancel) Also: test_job_setup_units_metadata_preview_cancel_and_reopen. | Job type, Z reference, thickness, five XY datums, units, proportional scaling, appearance, save default and preview/cancel. Double Sided and Rotary are planar drawing metadata. |
| Cut (`cut`) | Complete | Exact document, clipboard and undo/redo state. (test_file_commands_save_open_copy_cut_paste_undo_redo) | Result verified for the scenario shown. |
| Copy (`copy`) | Complete | Exact document, clipboard and undo/redo state. (test_file_commands_save_open_copy_cut_paste_undo_redo) | Result verified for the scenario shown. |
| Paste (`paste`) | Complete | Exact document, clipboard and undo/redo state. (test_file_commands_save_open_copy_cut_paste_undo_redo) | Result verified for the scenario shown. |
| Undo (`undo`) | Complete | Exact document, clipboard and undo/redo state. (test_file_commands_save_open_copy_cut_paste_undo_redo) | Result verified for the scenario shown. |
| Redo (`redo`) | Complete | Exact document, clipboard and undo/redo state. (test_file_commands_save_open_copy_cut_paste_undo_redo) | Result verified for the scenario shown. |

## Create Vectors

| Command | Status | Functional evidence | Scope |
| --- | --- | --- | --- |
| Circle (`circle`) | Complete | Command preview and Apply, entity count and numerical bounds. (test_creation_toolbar_and_apply_output) | Result verified for the scenario shown. |
| Ellipse (`ellipse`) | Complete | Command preview and Apply, entity count and numerical bounds. (test_creation_toolbar_and_apply_output) | Result verified for the scenario shown. |
| Rectangle and square (`rectangle`) | Complete | Command preview and Apply, entity count and numerical bounds. (test_creation_toolbar_and_apply_output) | Corner and size entry, five anchors, rotation, sharp, rounded and chamfered corners. |
| Regular polygon (`polygon`) | Complete | Command preview and Apply, entity count and numerical bounds. (test_creation_toolbar_and_apply_output) | Result verified for the scenario shown. |
| Star (`star`) | Complete | Command preview and Apply, entity count and numerical bounds. (test_creation_toolbar_and_apply_output) | Result verified for the scenario shown. |
| Line and polyline (`line`) | Complete | Command preview and Apply, entity count and numerical bounds. (test_creation_toolbar_and_apply_output) | Polyline creation retains a selectable group and reconstructs straight/bulged DXF polylines. |
| Circular arc (`arc`) | Complete | Command preview and Apply, entity count and numerical bounds. (test_creation_toolbar_and_apply_output) | Result verified for the scenario shown. |
| Curves and Bézier splines (`spline`) | Complete | Command preview and Apply, entity count and numerical bounds. (test_creation_toolbar_and_apply_output) | Cubic Bézier creation and exact clamped cubic DXF decomposition. |
| Vector texture (`texture`) | Incomplete | Commit real panels and assert output counts; separate numerical tests cover texture geometry, text width and plate labels. (test_selected_drawing_panels_commit_through_real_toolbar) | Closed straight-edge outlines only. |
| Text (`text`) | Complete | Commit real panels and assert output counts; separate numerical tests cover texture geometry, text width and plate labels. (test_selected_drawing_panels_commit_through_real_toolbar) | Editable font, cap height, rotation and baseline. |
| Text within bounding box (`boxed_text`) | Complete | Actual multiline toolbar entry and fitted width/height checks. (test_multiline_box_and_cubic_text_guide) | Multiline text fits both entered box dimensions. |
| Interactive text spacing and curvature (`space_text`) | Incomplete | Baseline, width, curvature and vectorized outlines. (test_fit_spacing_and_convert_text_toolbar) | Numerical spacing and curvature with graphical preview. Direct drag handles for individual glyph spacing are unavailable. |
| Convert text to editable vectors (`vector_text`) | Complete | Baseline, width, curvature and vectorized outlines. (test_fit_spacing_and_convert_text_toolbar) | Converts text to editable straight and cubic curves. |
| Fit text along vector (`fit_text`) | Complete | Graphical baseline placement, exact circular radius, cubic-guide stations and native round trip. | Single-line text on straight, circular, elliptical or cubic Bézier vectors. Noncircular guide placement uses a bounded chord approximation. |
| Trace bitmap into vectors (`trace`) | Incomplete | Image dimensions, physical crop placement and trace extent. (test_bitmap_import_crop_trace_toolbar) | Dark silhouette threshold tracing. General image and multicolor tracing are unavailable. |
| Dimensions (`dimension`) | Complete | Command preview and Apply, entity count and numerical bounds. (test_creation_toolbar_and_apply_output) | Linear and circular-source associations update in native projects. Angular annotations use three dimension points. |

## Transform Objects

| Command | Status | Functional evidence | Scope |
| --- | --- | --- | --- |
| Move (`move`) | Complete | Selected edit, exact transformed endpoints and undo. (test_modify_toolbar_and_apply_output) | Result verified for the scenario shown. |
| Resize and scale (`scale`) | Complete | Selected edit, exact transformed endpoints and undo. (test_modify_toolbar_and_apply_output) | Result verified for the scenario shown. |
| Rotate (`rotate`) | Complete | Selected edit, exact transformed endpoints and undo. (test_modify_toolbar_and_apply_output) | Result verified for the scenario shown. |
| Mirror (`mirror`) | Complete | Exact mirror, offset and array geometry. (test_selected_mirror_offset_polar_array_and_twelve_alignment_menu_actions) | Result verified for the scenario shown. |
| Distort (`distort`) | Incomplete | Selected edit, exact transformed endpoints and undo. (test_modify_toolbar_and_apply_output) | Straight and Bézier spans and conics shear correctly. Raster images and annotations cannot be sheared. |
| Comprehensive alignment tools (`alignment`) | Complete | Open the twelve-action menu and click an option; verify resulting alignment. (test_alignment_menu_toolbar) | Result verified for the scenario shown. |

## Edit Objects

| Command | Status | Functional evidence | Scope |
| --- | --- | --- | --- |
| Vector selection (`select`) | Complete | Canvas selection, group membership and modified endpoint. (test_selection_group_ungroup_properties_toolbar) | Result verified for the scenario shown. |
| Node editing (`nodes`) | Complete | Mouse drag changes the intended control point. (test_node_drag_updates_bezier_control_geometry) | Edits straight endpoints, cubic control points and analytic curve handles. |
| Interactive object editing (`interactive`) | Incomplete | Canvas clicks, interactive preview, numerical movement and split. (test_interactive_move_and_trim_use_canvas_picks) | Canvas-point translation works. Other graphical edits use separate tools, handles or Properties. |
| Group (`group`) | Complete | Canvas selection, group membership and modified endpoint. (test_selection_group_ungroup_properties_toolbar) | Stores group membership and selects editable members together. |
| Ungroup (`ungroup`) | Complete | Canvas selection, group membership and modified endpoint. (test_selection_group_ungroup_properties_toolbar) | Clears selected group membership. |
| Measure (`measure`) | Complete | Known length, diagnostic count, trim endpoints and boundary bounds. (test_measure_validate_boundary_and_trim_region_toolbar) | Measures selected supported curves and edges. Does not measure images or editable lettering. |
| Weld (`weld`) | Complete | Compute the known areas 7, 3 and 1, verify closure and undo. (test_boolean_toolbar_commits_closed_geometry) | Straight, elliptical and cubic Bézier closed boundaries. Retains parametric fragments and handles shared spans. Rejects non-simple or unresolved topology. |
| Boolean subtraction (`subtract`) | Complete | Compute the known areas 7, 3 and 1, verify closure and undo. (test_boolean_toolbar_commits_closed_geometry) | Closed straight, elliptical and cubic Bézier regions with shell/hole relationships and coincident spans. Uses first operand minus second. |
| Boolean intersection (`intersect`) | Complete | Compute the known areas 7, 3 and 1, verify closure and undo. (test_boolean_toolbar_commits_closed_geometry) | Closed straight, elliptical and cubic Bézier regions, including coincident boundaries. |
| Trim to boundary (`trim_boundary`) | Complete | Known length, diagnostic count, trim endpoints and boundary bounds. (test_measure_validate_boundary_and_trim_region_toolbar) | First closed line/conic/cubic profile clips subsequent targets. Preserves analytic/cubic fragment types. |
| Interactive trimming (`trim`) | Complete | Canvas clicks, interactive preview, numerical movement and split. (test_interactive_move_and_trim_use_canvas_picks) | Straight, elliptical and cubic Bézier spans. Crossings are refined on native geometry. |
| Vector validation (`validate`) | Incomplete | Known length, diagnostic count, trim endpoints and boundary bounds. (test_measure_validate_boundary_and_trim_region_toolbar) | Detects duplicate curves and straight-edge topology. Curved crossings, overlaps and branch diagnostics are unavailable. |
| Fillet and chamfer (`fillet`) | Incomplete | Analytic radius, cubic invariants and nesting clearance. (test_fillet_fit_curves_and_nest_toolbar) | Supports two straight edges at a vertex. Line/arc and curve/curve corners are unavailable. |
| Extend vectors (`extend`) | Incomplete | Selected edit, exact transformed endpoints and undo. (test_modify_toolbar_and_apply_output) | Extends and shortens straight edges. Arc and Bézier extension are unavailable. |
| Fit curves to vectors (`fit_curves`) | Incomplete | Analytic radius, cubic invariants and nesting clearance. (test_fillet_fit_curves_and_nest_toolbar) | Fits a straight, open, unbranched chain. Mixed curves and closed-loop fitting are unavailable. |
| Create vector boundary (`boundary`) | Complete | Known length, diagnostic count, trim endpoints and boundary bounds. (test_measure_validate_boundary_and_trim_region_toolbar) | Creates an axis-aligned boundary enclosing the selection. |
| Edit object properties (`properties`) | Complete | Canvas selection, group membership and modified endpoint. (test_selection_group_ungroup_properties_toolbar) Also: test_context_selection_and_clipboard_across_drawings. | Geometry, names, layer, and appearance are tied to the current selection. |
| Crop reference image (`crop`) | Complete | Image dimensions, physical crop placement and trace extent. (test_bitmap_import_crop_trace_toolbar) | Numerical source-pixel crop, including placed and rotated images. |
| Join open vectors (`join`) | Incomplete | Touching endpoints and analytic connector type. (test_join_toolbar_creates_continuity) | Joins straight-edge chains within a tolerance. Mixed chains need the connector tools. |
| Join or close using straight segment (`join_straight`) | Complete | Touching endpoints and analytic connector type. (test_join_toolbar_creates_continuity) Also: test_mixed_profile_connector_preserves_params_and_undo. | Join two open line, arc or cubic spans or close one open span with a straight connector. |
| Join or close using smooth curve (`join_curve`) | Complete | Touching endpoints and analytic connector type. (test_join_toolbar_creates_continuity) Also: test_mixed_profile_connector_preserves_params_and_undo. | Join two open line, arc or cubic spans or close one with a tangent cubic connector. Undefined tangents require a straight connector. |
| Join or close by moving endpoints (`join_move`) | Incomplete | Touching endpoints and analytic connector type. (test_join_toolbar_creates_continuity) | Moves two line or cubic Bézier endpoints to their midpoint. For conics, use a connector to preserve the original arc. |

## Align Objects

| Command | Status | Functional evidence | Scope |
| --- | --- | --- | --- |
| Center in job (`center_job`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Center horizontally in job (`center_job_x`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Center vertically in job (`center_job_y`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Align left (`align`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Align right (`align_right`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Align top (`align_top`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Align bottom (`align_bottom`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Align object centers (`align_centers`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Align horizontal centers (`align_x`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Align vertical centers (`align_y`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Distribute horizontally (`distribute`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |
| Distribute vertically (`distribute_y`) | Complete | Click the individual alignment control and check expected coordinate or spacing. (test_each_alignment_toolbar_button) | Result verified for the scenario shown. |

## Offset and Layout

| Command | Status | Functional evidence | Scope |
| --- | --- | --- | --- |
| Offset vectors (`offset`) | Complete | Exact mirror, offset and array geometry. (test_selected_mirror_offset_polar_array_and_twelve_alignment_menu_actions) | Exact for lines and circular arcs, and polygonal for straight chains. Noncircular curve offsets and mixed curved chains use the chosen chord tolerance. |
| Linear array copy (`array`) | Complete | Check exact vector translation and path station. (test_linear_and_guide_array_toolbar) | Result verified for the scenario shown. |
| Circular array copy (`polar_array`) | Complete | Exact mirror, offset and array geometry. (test_selected_mirror_offset_polar_array_and_twelve_alignment_menu_actions) | Result verified for the scenario shown. |
| Copy objects along a selected vector (`path_array`) | Complete | Check exact vector translation and path station. (test_linear_and_guide_array_toolbar) | Uses the last selected entity in drawing order as the guide. |
| Plate production (`plates`) | Complete | Commit real panels and assert output counts; separate numerical tests cover texture geometry, text width and plate labels. (test_selected_drawing_panels_commit_through_real_toolbar) | Rectangular grid with numbered lettering. |
| Geometry nesting (`nest`) | Incomplete | Analytic radius, cubic invariants and nesting clearance. (test_fillet_fit_curves_and_nest_toolbar) | Rectangular bounds and spacing are supported. Irregular shape packing is unavailable. |

## Summary

- 61 complete within the stated scope.
- 12 incomplete for the capabilities described above.
- Save As, recent project ordering, off-page DXF exchange, and project recovery also run through the File menu workflows. See the v0.3.8 test report.
