; Build the Windows x64 setup package from a PyInstaller onedir distribution.
; Define APP_DIR as the absolute directory containing CncLathe.exe.
Target amd64-unicode
Unicode true
RequestExecutionLevel user
SetCompressor /SOLID lzma

!include "MUI2.nsh"
!ifndef APP_DIR
    !define APP_DIR "..\dist\CncLathe"
!endif
!ifndef SETUP_FILE
    !define SETUP_FILE "..\dist\Setup.exe"
!endif
!define APP_KEY "Software\CNC Lathe\CAD-CAM"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\CncLathe"

Name "CNC Lathe CAD/CAM"
OutFile "${SETUP_FILE}"
InstallDir "$LOCALAPPDATA\Programs\CncLathe"
InstallDirRegKey HKCU "${APP_KEY}" "InstallDir"
!define MUI_ICON "lathe.ico"
!define MUI_UNICON "lathe.ico"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\CncLathe.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

VIProductVersion "0.3.8.0"
VIAddVersionKey "ProductName" "CNC Lathe CAD/CAM"
VIAddVersionKey "FileDescription" "CNC Lathe CAD/CAM Setup"
VIAddVersionKey "FileVersion" "0.3.8"

Section "CNC Lathe CAD/CAM (required)" Core
    SectionIn RO
    SetShellVarContext current
    SetOutPath "$INSTDIR"
    File /r "${APP_DIR}/*"
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    WriteRegStr HKCU "${APP_KEY}" "InstallDir" "$INSTDIR"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "CNC Lathe CAD/CAM"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "0.3.8"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\CncLathe.exe"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
    CreateShortcut "$SMPROGRAMS\CNC Lathe CAD-CAM.lnk" "$INSTDIR\CncLathe.exe"
SectionEnd

Section "Desktop shortcut" DesktopShortcut
    SetShellVarContext current
    CreateShortcut "$DESKTOP\CNC Lathe CAD-CAM.lnk" "$INSTDIR\CncLathe.exe"
SectionEnd

Section "Uninstall"
    SetShellVarContext current
    Delete "$DESKTOP\CNC Lathe CAD-CAM.lnk"
    Delete "$SMPROGRAMS\CNC Lathe CAD-CAM.lnk"
    Delete "$INSTDIR\CncLathe.exe"
    RMDir /r "$INSTDIR\_internal"
    RMDir /r "$INSTDIR\Third-party notices"
    Delete "$INSTDIR\START-HERE.txt"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir "$INSTDIR"
    DeleteRegKey HKCU "${UNINSTALL_KEY}"
    DeleteRegValue HKCU "${APP_KEY}" "InstallDir"
SectionEnd
