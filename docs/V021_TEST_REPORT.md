# v0.2.1 test report

- Linux Python 3.12 with Qt offscreen produced 29 passing automated tests.
- Windows x64 Python under Wine produced 29 passing automated tests.
- The frozen Windows x64 application passed normal opening-window launch and close. Its smoke test exercised DXF, native project save/reopen, and rendering.
- Setup.exe installed v0.2.0 into a fresh per-user test directory, then upgraded it to v0.2.1. Both installed executable smoke tests passed. The v0.2.1 registration, Start menu and desktop shortcuts, a user setting, and an existing project file were checked. Uninstall removed the executable and shortcuts and preserved the project file.
- Twelve visual evidence images and 73 individual icon PNGs were archived. Seven portable ZIPs were checked against the full build file for file.
- Native Windows execution, maximization and OS-level DPI remain unverified. The Windows runtime uses PySide6 Essentials 6.8.3 and NumPy 2.0.2 for Wine compatibility.
