#ifndef RPCSVersion
  #define RPCSVersion "0.3.0-dev"
#endif

[Setup]
AppId={{8F9CF3A3-91C0-43D3-AD65-697D465789CF}
AppName=RPCS - Rehearsal, Performance & Chord System
AppVersion={#RPCSVersion}
SetupIconFile=..\..\assets\rpcs.ico
AppPublisher=Rasmus Sülau Duevang
DefaultDirName={autopf}\RPCS
DefaultGroupName=RPCS
OutputDir=..\..\artifacts
OutputBaseFilename=RPCS-Windows-x64-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\RPCS.exe

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "..\..\dist\RPCS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\RPCS"; Filename: "{app}\RPCS.exe"
Name: "{autodesktop}\RPCS"; Filename: "{app}\RPCS.exe"; Tasks: desktopicon
