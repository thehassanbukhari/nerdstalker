; Inno Setup script. Build from the repo root after PyInstaller has produced dist-win\nerdstalker:
;   ISCC.exe /DAppVersion=0.1.0 packaging\windows\installer.iss
; Needs packaging\windows\MicrosoftEdgeWebview2Setup.exe (Microsoft's Evergreen bootstrapper).

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{7D3E5B2A-91C4-4F68-A0B7-3C2E8D1F6A54}
AppName=Nerd Stalker
AppVersion={#AppVersion}
AppPublisher=Syed Hassan Ali Bukhari
AppPublisherURL=https://github.com/thehassanbukhari/nerdstalker
DefaultDirName={autopf}\Nerd Stalker
DefaultGroupName=Nerd Stalker
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\..\dist-installer
OutputBaseFilename=NerdStalker-Setup-{#AppVersion}
SetupIconFile=..\..\src\nerdstalker\assets\icon.ico
UninstallDisplayIcon={app}\nerdstalker.exe
LicenseFile=..\..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\..\dist-win\nerdstalker\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: WebView2Missing

[Icons]
Name: "{group}\Nerd Stalker"; Filename: "{app}\nerdstalker.exe"
Name: "{autodesktop}\Nerd Stalker"; Filename: "{app}\nerdstalker.exe"; Tasks: desktopicon

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Installing the Microsoft WebView2 runtime..."; Flags: waituntilterminated; Check: WebView2Missing
Filename: "{app}\nerdstalker.exe"; Description: "Launch Nerd Stalker"; Flags: nowait postinstall skipifsilent

[Code]
function WebView2RegVersionOk(RootKey: Integer; const SubKey: String): Boolean;
var
  Version: String;
begin
  Result := RegQueryStringValue(RootKey, SubKey, 'pv', Version)
            and (Version <> '') and (Version <> '0.0.0.0');
end;

function WebView2Missing: Boolean;
begin
  Result := not (
    WebView2RegVersionOk(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}') or
    WebView2RegVersionOk(HKLM, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}') or
    WebView2RegVersionOk(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'));
end;
