# CNC Lathe CAD/CAM v0.3.6 test report

## Beta corrections

| Area | Verification |
| --- | --- |
| Vector selection | Selected lines, curves, and lettering use the highlight color directly. The default is red. Changing the setting updates the current selection, and deselecting restores the original colors. The test checks the project objects for changes. The rectangle capture shows a mouse selection with manipulation handles. |
| System fonts | Qt supplies the host's registered scalable font families, including TrueType. The list is alphabetical. The style list uses the available faces for the selected family, including bold and italic where installed. Tests verify the list, bold preview, outline differences, text editing, and project round trips. |
| Font portability | If a saved font or style is unavailable, text remains readable with a fallback and retains the saved font information. The text editor identifies the fallback and outline conversion requires the saved face or an available replacement. Older projects can omit the style field. |
| Workspace activation | Startup previously disabled Machining and Simulation until Drawing was active. A fresh session now opens both workspaces with their controls visible and guidance on missing prerequisites. Tests exercise startup navigation, workspace controls, and return to Drawing. |
| Wagon wheel spoke | Imported the supplied DXF into the running Qt app, selected the profile, generated external roughing and finishing paths, and inspected progressive stock removal with diagnostics visible. The automated spoke fixture checks calculated paths and a numerical decrease in remaining stock area. The demonstration uses sample offline setup values. |

## Regression and release verification

- Linux with Qt offscreen: **192 passed**, including all 187 existing tests and five new regressions. The application smoke test passed.
- Windows x64 Python and Qt under Wine: **192 passed**, including the system font regression with the Windows Qt backend.
- The Windows x64 portable build passed the frozen application smoke test under Wine after extracting all eight ordinary ZIPs into one folder. The smoke test exercises startup access to both workspaces, font enumeration, DXF round-trip, and calculated machining and simulation.
- Under Wine, the Setup executable passed clean install, desktop and Start menu shortcut checks, installed launch, reinstall, upgrade from v0.3.5, retention of settings and projects on upgrade, and uninstall. The PE audit verified x64 application binaries.
- Eight screenshots were captured from the running Qt application on Linux. They cover startup workspaces, selection, lettering, and the supplied spoke workflow.
- Machining calculations, stock simulation, and the project serializer are identical to v0.3.5. Existing machine-ready G-code export restrictions remain in effect.

## Verification limits

Forcing the Windows Qt backend for the entire suite under Wine reproduced 13 synthetic Drawing mouse/keyboard event failures on both v0.3.5 and v0.3.6. The standard suite uses the offscreen backend for Drawing interaction tests. The Windows font regression runs in a separate process with the Windows backend because the offscreen backend exposes no Windows system font families.

Native Windows was unavailable. The user’s exact Windows font inventory and original installation were unavailable for reproduction. Spoke observations cover offline simulation. They do not establish machine clearance or readiness.
