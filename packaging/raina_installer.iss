; RAINA Local Autonomous AI Robot - Official Windows Setup Script
; Copyright (c) 2026 Arinde Maurice. All rights reserved.

#define MyAppName "RAINA Local Autonomous AI Robot"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Arinde Maurice"
#define MyAppExeName "RAINA.exe"

[Setup]
AppId={{9E7C5A2D-3B8F-4E0A-A21F-8C64B93582D1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppCopyright=Copyright (c) 2026 Arinde Maurice. All rights reserved.
VersionInfoVersion=1.0.0.0
VersionInfoCompany=Arinde Maurice
VersionInfoDescription=RAINA Local Autonomous AI Robot Setup
VersionInfoProductName=RAINA Local Autonomous AI Robot
VersionInfoCopyright=Copyright (c) 2026 Arinde Maurice
DefaultDirName={localappdata}\Programs\RAINA
DefaultGroupName=RAINA
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile=..\LICENSE
SetupIconFile=..\robot\appearance\assets\raina_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=..\dist\windows
OutputBaseFilename=RAINA-Setup-1.0.0
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a RAINA shortcut on your Desktop"; GroupDescription: "Shortcuts:"
Name: "autostart"; Description: "Start RAINA automatically with Windows (always-on desktop robot)"; GroupDescription: "Always-On Behavior:"
Name: "trustcert"; Description: "Trust Arinde Maurice code-signing certificate (Current User)"; GroupDescription: "Security & Verification:"

[Files]
Source: "..\dist\RAINA\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\packaging\post_install_setup.ps1"; DestDir: "{app}\packaging"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\RAINA"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "RAINA Local Autonomous AI Robot by Arinde Maurice"
Name: "{group}\Uninstall RAINA"; Filename: "{uninstallexe}"
Name: "{autodesktop}\RAINA"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "RAINA Local Autonomous AI Robot by Arinde Maurice"; Tasks: desktopicon

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\packaging\post_install_setup.ps1"" -InstallDir ""{app}"" -TrustCert -EnableAutostart"; StatusMsg: "Configuring RAINA certificate and Windows startup..."; Tasks: autostart trustcert; Flags: runascurrentuser
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\packaging\post_install_setup.ps1"" -InstallDir ""{app}"" -EnableAutostart"; StatusMsg: "Configuring RAINA Windows startup..."; Tasks: autostart and not trustcert; Flags: runascurrentuser
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\packaging\post_install_setup.ps1"" -InstallDir ""{app}"" -TrustCert"; StatusMsg: "Installing Arinde Maurice publisher certificate..."; Tasks: trustcert and not autostart; Flags: runascurrentuser
Filename: "{app}\{#MyAppExeName}"; Description: "Launch RAINA now"; Flags: nowait postinstall skipifsilent
