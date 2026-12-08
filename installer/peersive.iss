; Inno Setup script: turns the PyInstaller folder build (dist\Peersive\) into a normal Windows installer.
;   iscc /DAppVersion=2.3.1 installer\peersive.iss        ->  dist\Peersive-Setup-2.3.1.exe

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Peersive"
#define AppExe "Peersive.exe"
#define RunKey "Software\Microsoft\Windows\CurrentVersion\Run"

[Setup]
AppId={{58D06F30-8312-4E46-9B54-BBA6B4E68584}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Peersive contributors
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
AllowNoIcons=yes
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=no
DisableReadyPage=no
UsePreviousAppDir=yes
DirExistsWarning=auto
AppPublisherURL=https://github.com/
UninstallFilesDir={app}\uninstall
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=Peersive-Setup-{#AppVersion}
SetupIconFile=..\packaging\peersive.ico
WizardImageFile=..\packaging\wizard_large.bmp
WizardSmallImageFile=..\packaging\wizard_small.bmp
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
WelcomeLabel2=This will install [name/ver] on your computer.%n%nPeersive tracks your screen time, helps you focus and keeps everything private: your data is encrypted and stays on this computer.%n%nIt is recommended that you close other programs before continuing.
SelectDirBrowseLabel=To continue, click Next. To choose a different folder, click Browse.

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startmenuicon"; Description: "Add Peersive to the &Start menu (and Windows search)"; GroupDescription: "Shortcuts:"
Name: "autostart"; Description: "Start Peersive when I sign in to Windows, so screen time is counted from the moment I open my laptop (you still sign in to Peersive itself)"; GroupDescription: "Startup:"

[Dirs]
; your data lives here, outside the program folder, so updating or reinstalling never touches it
Name: "{userappdata}\Peersive"

[Files]
Source: "..\dist\Peersive\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "Screen time, focus and wellbeing"; Tasks: startmenuicon
Name: "{group}\{#AppName} data folder"; Filename: "{userappdata}\Peersive"; Tasks: startmenuicon
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"; Tasks: startmenuicon
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "{#RunKey}"; ValueType: string; ValueName: "Peersive"; ValueData: """{app}\{#AppExe}"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#AppExe}"; Description: "Start Peersive now"; Flags: nowait postinstall skipifsilent

[Code]
procedure StopPeersive();
var rc: Integer;
begin
  { tracking runs in the background after the window is closed, so make sure it is really stopped before files are replaced or removed }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM {#AppExe}', '', SW_HIDE, ewWaitUntilTerminated, rc);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopPeersive();
  Result := '';
end;

function InitializeUninstall(): Boolean;
begin
  StopPeersive();
  Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
  Wipe: Boolean;
begin
  if CurUninstallStep <> usPostUninstall then Exit;
  { also remove a start-up entry that was added from Peersive's own tray menu }
  RegDeleteValue(HKCU, '{#RunKey}', 'Peersive');
  DataDir := ExpandConstant('{userappdata}\Peersive');
  if not DirExists(DataDir) then Exit;
  { silent uninstall keeps your data unless it is asked for:  unins000.exe /VERYSILENT /DELETEDATA=1 }
  Wipe := ExpandConstant('{param:DELETEDATA|0}') = '1';
  if (not Wipe) and (not UninstallSilent) then
    Wipe := MsgBox('Also delete your Peersive data (usage history, notes, settings and the encrypted database) in:' + #13#10 + DataDir + #13#10#13#10 +
                   'This cannot be undone. Choose No to keep it, for example to reinstall later.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
  if Wipe then DelTree(DataDir, True, True, True);
end;
