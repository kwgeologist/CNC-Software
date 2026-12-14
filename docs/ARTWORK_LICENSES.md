# Artwork and icon sources

The current drawing toolbar uses original artwork together with the following upstream sets. Both were evaluated at the actual 24-pixel tool size. FreeCAD's gradients, construction strokes and CAD silhouettes were selected for geometry and modeling. Tabler's desktop silhouettes were selected where icon semantics were clearer at small sizes.

- FreeCAD 1.0.2 Draft and Part SVG artwork is preserved unmodified under the corresponding upstream license. Original file locations, creator metadata, and the Library GPL text accompany the SVG sources in cnc_lathe/art/freecad. [FreeCAD 1.0.2](https://github.com/FreeCAD/FreeCAD/tree/1.0.2)
- Tabler Icons 3.31.0 SVG outlines are retained with the MIT notice. The SVG color is set at render time. Filenames and attribution are in cnc_lathe/art/tabler. [Tabler Icons 3.31.0](https://github.com/tabler/tabler-icons/tree/v3.31.0)
- Original alignment, layout, and other specialty assets are stored as SVG in cnc_lathe/art/original. Application-only fallback symbols are drawn by icons.py. The opening illustration is original product-style artwork prepared for this app.

No Aspire/Vectric assets are used. Both upstream SVG collections are kept externally replaceable in the application's artwork directory.
