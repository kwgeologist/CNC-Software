# CNC Lathe CAD/CAM v0.3.5 Windows Architecture and Security

## Supported build and verification across editions

| Environment | Delivery and verification |
| --- | --- |
| Windows 10 Home x64 and Pro x64 | Targeted by the per-user AMD64 installer. Native installation and application-control behavior remain unverified. |
| Windows 11 x64 | Targeted by the same installer. Native verification is outstanding. |
| Windows 10 x86, Home or Pro | No installer. The current complete Qt application has no verified 32-bit runtime. |
| Windows on ARM | Unverified. The distributed application targets AMD64. |
| Wine, 64-bit Windows user space | The actual release files were exercised in Wine. See the v0.3.5 Test Report for test results. |

The Windows build uses CPython 3.12.10 AMD64, PySide6 Essentials and Shiboken 6.8.3, Qt 6.8.3, NumPy 2.0.2, Shapely 2.2.0, ezdxf 1.4.5, and the PyInstaller 6.22.3 onedir bootloader. The PE inventory identifies the architecture and certificate-table size of each bundled EXE, DLL and PYD, plus the installer and build interpreter. Non-native data files such as artwork, Python bytecode and help have no PE architecture.

## Why the x86 installer is blocked

The published Windows PySide6, PySide6 Essentials and Shiboken6 distributions provide AMD64 or ARM64 builds. Their PyPI release indexes contained no Win32 wheel. Python, current NumPy, Shapely and PyInstaller have Win32 options, which do not fill the Qt and Shiboken gap. A candidate 32-bit build would need a compatible Qt and binding build and end-to-end verification of drawing, rendering, DXF interchange and simulation. It would also need measured address-space limits for large projects, especially NumPy mesh arrays, GEOS geometry and Qt graphics. No 32-bit performance target was qualified. A custom port or GUI migration needs an explicit architectural decision and approval. [PySide6](https://pypi.org/project/PySide6/#files) · [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/#files) · [Shiboken6](https://pypi.org/project/shiboken6/#files)

## Installation and security

The delivered AMD64 NSIS installer uses per-user scope, requests user privileges and defaults to the current user's local application directory. It bundles Python, Qt and the application dependencies. It creates Start menu and desktop shortcuts and retains projects and settings during the verified upgrade from v0.3.4. The build recipe now uses the same installer family as the delivered artifact.

The v0.3.4 split installer BAT assembled an installer from byte chunks. It did not launch the program directly. The separate BAT reported by the beta user and its exact command line were unavailable for comparison. The v0.3.5 portable ZIPs restore the v0.2 workflow. Extract every part into one destination and start the same frozen executable from its versioned folder. The portable layout needs no install step and creates no shortcuts. Windows provenance markers and application policy may still affect the extracted executable.

The application and setup are unsigned. A zero certificate table establishes the absence of an embedded signature. A nonzero table on a dependency is an inventory result and does not validate its signature. An Authenticode release needs an organization-approved code-signing certificate or signing service, controlled key access, and a trusted timestamp. A signature may help establish publisher identity. It does not guarantee SmartScreen reputation or policy approval.

SmartScreen can warn about an unsigned download. Defender antivirus, SmartScreen, downloaded-file provenance, and Windows Pro application control are separate checks. The report of one failed installation has no error dialog, policy event, protection-history entry or detection name attached, so its cause remains undetermined. Wine does not reproduce the native security checks. To diagnose a native failure, capture the exact error, Windows edition and system type, and the file SHA-256. Check Windows Security Protection History and the AppLocker or Code Integrity event logs. If the installer is blocked by an organization policy, provide those records to the administrator. Keep Windows protections enabled. No Defender false-positive result was verified for these artifacts. [SmartScreen](https://learn.microsoft.com/windows/security/operating-system-security/virus-and-threat-protection/microsoft-defender-smartscreen/) · [App Control event logs](https://learn.microsoft.com/windows/security/application-security/application-control/app-control-for-business/operations/event-id-explanations)
