[Setup]
AppId={{603AD80C-0385-4C63-BE37-5EA74134CD2B}
AppName=CNC Lathe CAD/CAM
AppVersion=0.3.8
DefaultDirName={localappdata}\Programs\CncLathe
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
OutputDir=..\dist
OutputBaseFilename=CNC-Lathe-v0.3.8-Setup-x64
SetupIconFile=lathe.ico
UninstallDisplayIcon={app}\CncLathe.exe
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"

[Files]
Source: "..\dist\CncLathe\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\CNC Lathe CAD-CAM"; Filename: "{app}\CncLathe.exe"
Name: "{userdesktop}\CNC Lathe CAD-CAM"; Filename: "{app}\CncLathe.exe"; Tasks: desktopicon
