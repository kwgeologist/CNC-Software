# Architecture

The Qt desktop presents a single project model. Drawing controls and rulers display CAD X/Y and apply the selected display units. The existing geometry fields retain internal inch values in their original storage order. Line endpoints are stored in inches in the order Z, X, with X expressed as radius. The canvas maps X to negative scene Y for a conventional upward-positive drawing. DXF maps drawing X to lathe Z and drawing Y to lathe X, with an optional Y flip at import. A project records the selected controller X programming mode independently of drawing geometry.

The project module holds the model and JSON persistence without Qt dependencies. Schema 2 adds drawing sheet settings and CAD-to-lathe axis mapping. Schema 1 files load with default drawing settings. Schema 1 stores `schema_version`, `units`, `lines` (with `z1`, `x1`, `z2`, and `x2` fields), and `machine.x_mode`. Saving writes a temporary file in the destination directory before replacing the project. The DXF adapter handles interchange outside the core model. The current importer converts straight polyline segments to lines and rejects curved segments.

Future CAM, verification and postprocessing modules should consume this authoritative drawing model. Controller transformations belong at the postprocessor boundary. Verification must be invalidated when inputs or edited code change.
