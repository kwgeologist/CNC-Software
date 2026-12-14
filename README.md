# CNC Lathe CAD/CAM

Version 0.3.8 extends Job Setup, improves off-page drawing navigation and adds mixed-profile join connectors. Native projects retain drawings, stock, tool definitions and operation settings.

## Start developing

Use Python 3.12. Create a virtual environment and install requirements with `python -m pip install -r requirements.txt`. Run these commands from the repository root with the environment active.

```sh
python -m pytest -q
python -m cnc_lathe.desktop
```

On headless Linux, run `QT_QPA_PLATFORM=offscreen python -m cnc_lathe.desktop --smoke-test` to render a sample drawing and exit.

## Open, set up, and draw

Choose **New Project** from the opening screen. Job Setup controls XY page size, Z thickness, Z zero, drawing job type, units, datum, offsets and material appearance. When selected, **Scale design with job size** uses the smaller XY size ratio to scale the whole design proportionally about the datum. Pan or zoom beyond the paper edge to draw there. **Zoom Extents** fits the page and the visible off-page vectors. Native save and DXF export retain the full profile. Apply as a default if you want these settings for future drawings.

Select a vector tool, then click the points on the sheet or drag between the first two points. Finish a polyline with Enter or double-click. The context panel also takes exact dimensions and coordinates. After selecting geometry, drag the center handle to move it, drag an outer handle to resize it, or use the Properties panel for precise changes. Arrow keys move the selected geometry. **Tools → Keyboard Move Increment** sets the increment. Hold Shift for ten times the increment or Ctrl for one tenth.

**File → Import DXF** imports supported linear geometry. For the supplied wagon wheel drawing, enable **Assume inches when drawing units are unspecified** and **Flip drawing Y on import** if you want the reversed drawing orientation. Machining settings separately record the axis correspondence and controller radius or diameter setting.

## Offline machining

Select an open profile in Drawing, then open **Machining**. All visible drawing vectors appear immediately. Selected vectors appear in orange and are the profile for **Add** or **Replace Profile**. Set the CAD-to-lathe axis mapping, stock and tools, then choose **Generate Toolpaths**. If a source profile changes, return to Drawing to select it again, use **Replace Profile**, and regenerate the affected previews. Open **Simulation** to inspect the calculated motions and progressive stock. See the [machining and simulation guide](docs/V031_MACHINING.md). Machine-ready output remains restricted.

## Build on Windows

With AMD64 Python 3.12 and NSIS 3.11 or later installed, run `./packaging/build-windows.ps1` in PowerShell. It runs regressions, builds and smoke-tests the frozen application, and produces the versioned x64 installer and PE architecture audit in `dist`. To create individual portable ZIPs, run `python -m tools.package_portable dist/CncLathe release`.

See [development status](docs/DEVELOPMENT_STATUS.md) for verification and outstanding capabilities.

See [drawing help](docs/V021_HELP.md), [toolbar compliance](docs/TOOLBAR_COMPLIANCE.md), and [outstanding work](docs/V021_OUTSTANDING.md).

See the [v0.3.3 visualization guide](docs/CNC-Lathe-v0.3.3-Visualization-Guide.md) and [v0.3.3 test report](docs/CNC-Lathe-v0.3.3-Test-Report.md). For every release, put the full version in the test report title and distributed filename, for example `CNC-Lathe-v0.3.2-Test-Report.md`.

See the [v0.3.4 visualization guide](docs/CNC-Lathe-v0.3.4-Visualization-Guide.md) and [v0.3.4 test report](docs/CNC-Lathe-v0.3.4-Test-Report.md).

See the [v0.3.5 Drawing workflow](docs/CNC-Lathe-v0.3.5-Drawing-Guide.md), [v0.3.5 test report](docs/CNC-Lathe-v0.3.5-Test-Report.md), and [Windows compatibility report](docs/CNC-Lathe-v0.3.5-Windows-Compatibility.md).

## Selection and lettering

**View → Selection Color…** changes the selection highlight. Click a text object and use its editing panel to update the text, installed font family, style or dimensions. The preview uses the selected face when available. If a saved family or style is unavailable, the project retains that choice and the canvas uses a temporary display fallback. Install the saved face or choose an available one before converting text to outlines.

See the [v0.3.6 test report](docs/CNC-Lathe-v0.3.6-Test-Report.md).

Right-click a vector for selection and edit commands. Right-click a selected vector to keep any other selected vectors. **F2** renames the single selected vector and **Ctrl+D** duplicates the selection with a 0.1-inch offset. The Windows clipboard can transfer vectors between drawings. Paste uses the current unlocked, visible layer and preserves the appearance from the source.

See the [v0.3.7 test report](docs/CNC-Lathe-v0.3.7-Test-Report.md).

See the [v0.3.8 Drawing audit](docs/CNC-Lathe-v0.3.8-Drawing-Audit.md) and [v0.3.8 test report](docs/CNC-Lathe-v0.3.8-Test-Report.md).
