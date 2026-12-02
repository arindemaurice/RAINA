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

[InstallDelete]
Type: files; Name: "{userappdata}\Microsoft\Windows\Start Menu\Programs\Startup\RYNA.vbs"
Type: files; Name: "{userappdata}\Microsoft\Windows\Start Menu\Programs\Startup\Start-RYNA.vbs"
Type: files; Name: "{autodesktop}\RYNA.lnk"
Type: filesandordirs; Name: "{userappdata}\Microsoft\Windows\Start Menu\Programs\RYNA"
Type: filesandordirs; Name: "{localappdata}\RYNA"
Type: filesandordirs; Name: "{localappdata}\Programs\RYNA"
Type: filesandordirs; Name: "{userappdata}\RYNA"

[Icons]
Name: "{group}\RAINA"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "RAINA Local Autonomous AI Robot by Arinde Maurice"
Name: "{group}\Uninstall RAINA"; Filename: "{uninstallexe}"
Name: "{autodesktop}\RAINA"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "RAINA Local Autonomous AI Robot by Arinde Maurice"; Tasks: desktopicon

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\packaging\post_install_setup.ps1"" -InstallDir ""{app}"" -TrustCert -EnableAutostart"; StatusMsg: "Removing legacy RYNA and configuring RAINA..."; Tasks: autostart trustcert; Flags: runascurrentuser runhidden
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\packaging\post_install_setup.ps1"" -InstallDir ""{app}"" -EnableAutostart"; StatusMsg: "Removing legacy RYNA and configuring RAINA startup..."; Tasks: autostart and not trustcert; Flags: runascurrentuser runhidden
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\packaging\post_install_setup.ps1"" -InstallDir ""{app}"" -TrustCert"; StatusMsg: "Removing legacy RYNA and installing publisher certificate..."; Tasks: trustcert and not autostart; Flags: runascurrentuser runhidden
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\packaging\post_install_setup.ps1"" -InstallDir ""{app}"""; StatusMsg: "Removing legacy RYNA installation..."; Tasks: not autostart and not trustcert; Flags: runascurrentuser runhidden
Filename: "{app}\{#MyAppExeName}"; Description: "Launch RAINA now"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeSetup(): Boolean;
var
  ResultCode: Integer;
begin
  Exec('taskkill.exe', '/F /IM RYNA.exe /T', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := True;
end;
