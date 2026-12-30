; Inno Setup 6 Script — Yao Encrypted Backup (v0.2.0, Windows x64)
; Policy compliance:
; - Per-user install by default (%LOCALAPPDATA%\Programs\Yao), optional All Users (Program Files)
; - add_cli_path is UNCHECKED by default (never mutates PATH unless user opts in)
; - Uninstall removes binaries, shortcuts, .yaf registry keys, and CLI PATH entry,
;   while preserving user data (%LOCALAPPDATA%\Yao\state.sqlite3)

#define MyAppName "Yao Encrypted Backup"
#define MyAppShortName "Yao"
#define MyAppVersion "0.2.0"
#define MyAppPublisher "Yao Project"
#define MyAppURL "https://github.com/cyberbount/Yao"
#define MyAppExeName "Yao.exe"
#define MyAppAssocExt ".yaf"
#define MyAppAssocKey "Yao.Archive.v2"
#define MyAppAssocName "Yao Archive Format (YAF v2)"

[Setup]
AppId={{8E9B7D2A-4F31-4C9A-9D5E-1A6F8E2C0B74}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}/releases
VersionInfoVersion=0.2.0.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Installer
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
VersionInfoCopyright=Copyright (c) 2026 {#MyAppPublisher} (MIT License)

ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\{#MyAppShortName}
DefaultGroupName={#MyAppShortName}
AllowNoIcons=yes
DisableProgramGroupPage=auto

LicenseFile=..\LICENSE
SetupIconFile=assets\yao.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#MyAppVersion}
WizardStyle=modern
WizardImageFile=assets\wizard_banner.bmp
WizardSmallImageFile=assets\wizard_small.bmp

CloseApplications=yes
RestartApplications=no
ChangesAssociations=yes
ChangesEnvironment=yes

Compression=lzma2/ultra64
SolidCompression=yes
OutputDir=..\release
OutputBaseFilename=Yao-{#MyAppVersion}-Setup-x64

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "assoc_yaf"; Description: "Associate {#MyAppAssocExt} archive files with {#MyAppShortName}"; GroupDescription: "Windows integration:"
Name: "add_cli_path"; Description: "Add headless yao-cli to PATH (for PowerShell / Command Prompt)"; GroupDescription: "Windows integration:"; Flags: unchecked

[Files]
Source: "..\dist\Yao\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\yao-cli\*"; DestDir: "{app}\cli"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\docs\YAF_FORMAT_SPEC.md"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "..\docs\reference_yaf_reader.py"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "..\docs\BUILD_AND_RECOVERY.md"; DestDir: "{app}\docs"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\YAF Format Specification"; Filename: "{app}\docs\YAF_FORMAT_SPEC.md"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppShortName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocExt}\OpenWithProgids"; ValueType: string; ValueName: "{#MyAppAssocKey}"; ValueData: ""; Flags: uninsdeletevalue; Tasks: assoc_yaf
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocKey}"; ValueType: string; ValueName: ""; ValueData: "{#MyAppAssocName}"; Flags: uninsdeletekey; Tasks: assoc_yaf
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocKey}\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"; Tasks: assoc_yaf
Root: HKA; Subkey: "Software\Classes\{#MyAppAssocKey}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: assoc_yaf

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
const
  EnvKeyUser = 'Environment';
  EnvKeySystem = 'SYSTEM\CurrentControlSet\Control\Session Manager\Environment';

function GetEnvRootKey: Integer;
begin
  if IsAdminInstallMode then
    Result := HKEY_LOCAL_MACHINE
  else
    Result := HKEY_CURRENT_USER;
end;

function GetEnvSubKey: string;
begin
  if IsAdminInstallMode then
    Result := EnvKeySystem
  else
    Result := EnvKeyUser;
end;

function NormalizePathSegment(const Value: string): string;
begin
  Result := RemoveBackslashUnlessRoot(Trim(Value));
end;

procedure AddDirToPath(const DirPath: string);
var
  Paths, Target, LowerPaths, LowerTarget: string;
begin
  Target := NormalizePathSegment(DirPath);
  if Target = '' then
    Exit;
  if not RegQueryStringValue(GetEnvRootKey, GetEnvSubKey, 'Path', Paths) then
    Paths := '';
  LowerPaths := ';' + Lowercase(Paths) + ';';
  LowerTarget := ';' + Lowercase(Target) + ';';
  if Pos(LowerTarget, LowerPaths) > 0 then
    Exit;
  if (Paths <> '') and (Copy(Paths, Length(Paths), 1) <> ';') then
    Paths := Paths + ';';
  Paths := Paths + Target;
  RegWriteExpandStringValue(GetEnvRootKey, GetEnvSubKey, 'Path', Paths);
end;

procedure RemoveDirFromPath(const DirPath: string);
var
  Paths, Target, Segment, NewPaths: string;
  P: Integer;
begin
  Target := Lowercase(NormalizePathSegment(DirPath));
  if Target = '' then
    Exit;
  if not RegQueryStringValue(GetEnvRootKey, GetEnvSubKey, 'Path', Paths) then
    Exit;
  NewPaths := '';
  while Paths <> '' do
  begin
    P := Pos(';', Paths);
    if P > 0 then
    begin
      Segment := Copy(Paths, 1, P - 1);
      Delete(Paths, 1, P);
    end
    else
    begin
      Segment := Paths;
      Paths := '';
    end;
    if (Trim(Segment) <> '') and (Lowercase(NormalizePathSegment(Segment)) <> Target) then
    begin
      if NewPaths <> '' then
        NewPaths := NewPaths + ';';
      NewPaths := NewPaths + Segment;
    end;
  end;
  RegWriteExpandStringValue(GetEnvRootKey, GetEnvSubKey, 'Path', NewPaths);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('add_cli_path') then
    AddDirToPath(ExpandConstant('{app}\cli'));
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RemoveDirFromPath(ExpandConstant('{app}\cli'));
end;
