; Inno Setup 6 script for Tunnel Vision.
; Build: ISCC.exe installer\installer.iss   (optionally /DAppVersion=1.2.3)
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "Tunnel Vision"
#define AppPublisher "CaptainLanolin"
#define AppExe "TunnelVision.exe"
#define AppURL "https://github.com/CaptainLanolin/tunnel-vision"

[Setup]
; AppId is fixed forever: it identifies this app for upgrades and uninstall.
AppId={{42A758A8-8642-48E5-8A49-AFA880654A10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=commandline
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile=..\LICENSE
InfoBeforeFile=system-changes.txt
OutputDir=..\dist
OutputBaseFilename=TunnelVision-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
VersionInfoVersion={#AppVersion}.0
VersionInfoProductName={#AppName}
VersionInfoProductVersion={#AppVersion}.0
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} Setup

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
InfoBeforeLabel=Please read what Tunnel Vision changes on this PC before you continue.
InfoBeforeClickLabel=When you are ready to continue with Setup, click Next.
WizardInfoBefore=System changes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\TunnelVision\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Removes the hosts block and both scheduled tasks. Refuses (exit 3) while a session is running,
; but InitializeUninstall has already stopped the uninstall in that case.
Filename: "{app}\{#AppExe}"; Parameters: "--uninstall-cleanup"; Flags: runhidden waituntilterminated; RunOnceId: "TunnelVisionCleanup"

[Code]
const
  SessionActiveExit = 3;
  SessionMsg = 'A focus session is running. You can uninstall after it ends.';

function SessionRunning(const Exe: String): Boolean;
var
  Code: Integer;
begin
  Result := False;
  if FileExists(Exe) then
    if Exec(Exe, '--uninstall-check', '', SW_HIDE, ewWaitUntilTerminated, Code) then
      Result := (Code = SessionActiveExit);
end;

function PreviousInstallDir(): String;
var
  Key: String;
begin
  Result := '';
  Key := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{42A758A8-8642-48E5-8A49-AFA880654A10}_is1';
  if not RegQueryStringValue(HKLM64, Key, 'InstallLocation', Result) then
    if not RegQueryStringValue(HKLM32, Key, 'InstallLocation', Result) then
      if not RegQueryStringValue(HKCU, Key, 'InstallLocation', Result) then
        Result := '';
end;

function InitializeSetup(): Boolean;
var
  Dir: String;
begin
  Result := True;
  Dir := PreviousInstallDir();
  if (Dir <> '') and SessionRunning(AddBackslash(Dir) + '{#AppExe}') then
  begin
    SuppressibleMsgBox(SessionMsg, mbError, MB_OK, IDOK);
    Result := False;
  end;
end;

function InitializeUninstall(): Boolean;
begin
  Result := True;
  if SessionRunning(ExpandConstant('{app}\{#AppExe}')) then
  begin
    SuppressibleMsgBox(SessionMsg, mbError, MB_OK, IDOK);
    Result := False;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{commonappdata}\TunnelVision');
    if (not UninstallSilent) and DirExists(DataDir) then
      if MsgBox('Also delete your Tunnel Vision presets and settings in ' + DataDir + '?',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
