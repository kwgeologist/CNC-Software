# v0.3.0 regression report

The release adds canvas drawing, graphical selection handles, keyboard movement, and offline external roughing, finishing and facing. Existing toolbar and CAD tests run alongside 19 new cases. The new cases exercise actual Qt mouse and keyboard events and numerical assertions for machining and drawing.

| Check | Linux Qt | Windows x64 compatibility |
| --- | --- | --- |
| Full regression suite | 164 passed | 164 passed under Wine |
| Frozen application | Source smoke passed | Installed drawing, DXF, project round trip and offline finishing smoke passed under Wine |
| Installer and upgrade | Builds with NSIS | Clean install, both shortcuts, reinstall, v0.2.2 upgrade, uninstall, settings and project retention passed under Wine |

New coverage includes direct creation and resize for 11 tools, snapping, live dimensions, numerical bounds, selection translation, keyboard modifiers, repeat and focus, and undo/redo. Machining covers CAD profile reference and invalidation, analytic source curves and chord tolerance, compensation, roughing depths and allowance, facing limits, travel and exclusion checks, pass visibility and playback, operation editing, and project persistence.

The original supplied spoke DXF also drove application screenshot capture. Its roughing and finishing previews produced 489 and 119 motions respectively under the documented sample configuration. The minimum physical cut-center radii were 0.354372 in for roughing and 0.328372 in for finishing. The comparison with the supplied CamBam project and NC is in the [machining guide](V030_MACHINING.md).

The alternate five-part installer download was assembled using Windows cmd under Wine and compared byte-for-byte with Setup.exe. Native Windows testing and physical cutting remain unverified. The sample contains reverse shoulders that retain inaccessible material in the radial preview. Grooving generation is pending and threading remains gated. Tool and fixture verification uses geometric envelopes, and machine-ready G-code remains disabled. The requested public manuals were blocked by HTTP 403.
