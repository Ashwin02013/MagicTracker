; MagicTracker installer (Inno Setup 6). Built by build-installer.bat, which passes these defines:
;   AppVersion, SourceExe, IconFile, OutDir
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef SourceExe
  #error SourceExe is required (path to MagicTracker.exe)
#endif

[Setup]
AppId={{6F0B8A52-3C1D-4E7A-9B64-A1C2D3E4F5A6}
AppName=MagicTracker
AppVersion={#AppVersion}
AppVerName=MagicTracker {#AppVersion}
AppPublisher=Hawk
DefaultDirName={autopf}\MagicTracker
DefaultGroupName=MagicTracker
DisableProgramGroupPage=yes
OutputDir={#OutDir}
OutputBaseFilename=MagicTracker-Setup-{#AppVersion}
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\MagicTracker.exe
UninstallDisplayName=MagicTracker
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#AppVersion}
VersionInfoProductName=MagicTracker
VersionInfoDescription=MagicTracker setup

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup"; Description: "Start MagicTracker when Windows starts"; GroupDescription: "Options:"; Flags: unchecked

[Files]
Source: "{#SourceExe}"; DestDir: "{app}"; DestName: "MagicTracker.exe"; Flags: ignoreversion

[Icons]
Name: "{group}\MagicTracker"; Filename: "{app}\MagicTracker.exe"
Name: "{autodesktop}\MagicTracker"; Filename: "{app}\MagicTracker.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "AirTrack"; Flags: deletevalue
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "MagicTracker"; ValueData: """{app}\MagicTracker.exe"" --minimized"; Tasks: startup; Flags: uninsdeletevalue

[Run]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""AIRTRACK"""; Flags: runhidden
; Let a phone reach MagicTracker on Wi-Fi, a phone hotspot or USB tethering (local network only).
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""MagicTracker"""; Flags: runhidden
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""MagicTracker"" dir=in action=allow protocol=TCP localport=8765 profile=any remoteip=LocalSubnet"; Flags: runhidden
Filename: "{app}\MagicTracker.exe"; Description: "Open MagicTracker now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""MagicTracker"""; Flags: runhidden; RunOnceId: "DelFirewall"
