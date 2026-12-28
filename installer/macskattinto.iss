#define MyAppName "Macskattintó"
#define MyAppVersion "1.2.1"
#define MyAppPublisher "farkasszte"
#define MyAppURL "https://github.com/farkasszte/macskattinto"
#define MyAppExeName "Macskattinto.exe"

[Setup]
AppId={{B7F4E29A-6C4E-4C4B-8D9A-9F2C1E5A3D10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\Macskattinto
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Macskattinto-Setup-{#MyAppVersion}
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
LicenseFile=..\LICENSE
#ifdef MyIconFile
SetupIconFile={#MyIconFile}
#endif

[Languages]
Name: "hungarian"; MessagesFile: "compiler:Languages\Hungarian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "Indulás a Windows-zal"; GroupDescription: "További beállítások:"; Flags: unchecked

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\LICENSE_TOON_CAT_CC_BY.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\pets\orange\*"; DestDir: "{app}\pets\orange"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\pets\calico\*"; DestDir: "{app}\pets\calico"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\pets\siamese\*"; DestDir: "{app}\pets\siamese"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\pets\tuxedo\*"; DestDir: "{app}\pets\tuxedo"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\pets\silver\*"; DestDir: "{app}\pets\silver"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\pets\white\*"; DestDir: "{app}\pets\white"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Macskattintó"; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CloseRunningApp();
var
  Wnd: HWND;
  I: Integer;
begin
  Wnd := FindWindowByClassName('CatCursorCtl');
  if Wnd <> 0 then
  begin
    PostMessage(Wnd, $0010, 0, 0); // WM_CLOSE: szabályos leállítás + kurzor visszaállítás
    for I := 1 to 15 do
    begin
      Sleep(100);
      if FindWindowByClassName('CatCursorCtl') = 0 then
        Break;
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  CloseRunningApp();
  Result := '';
end;

function InitializeUninstall(): Boolean;
begin
  CloseRunningApp();
  Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Macskattintó');
  end;
end;
