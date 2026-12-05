
#define ProjectDir SourcePath
#define MyAppName "Chatto"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Chatto"

[Setup]
AppId={{A3D27B9C-8F41-4B5E-A625-1D9C73E4B210}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}

DefaultDirName={localappdata}\Programs\Chatto
DefaultGroupName=Chatto
DisableProgramGroupPage=yes

OutputDir={#SourcePath}
OutputBaseFilename=Chatto-Setup

SetupIconFile={#ProjectDir}\developer\launcher\Chatto-Logo mit Sprachblasen.ico

Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin

UninstallDisplayIcon={app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico

[Tasks]
Name: "desktopicon"; Description: "Desktop-Verknüpfung erstellen"; Flags: unchecked

[Files]
Source: "{#ProjectDir}\developer\*"; DestDir: "{app}\developer"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#ProjectDir}\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Chatto"; \
    Filename: "{app}\developer\launcher\start_chatto.bat"; \
    WorkingDir: "{app}\developer\launcher"; \
    IconFilename: "{app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico"; \
    AppUserModelID: "Chatto.Application"

Name: "{autodesktop}\Chatto"; \
    Filename: "{app}\developer\launcher\start_chatto.bat"; \
    WorkingDir: "{app}\developer\launcher"; \
    IconFilename: "{app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico"; \
    AppUserModelID: "Chatto.Application"; \
    Tasks: desktopicon
    
[Run]

; Python installieren, falls notwendig

Filename: "winget.exe"; \
    Parameters: "install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements"; \
    Flags: waituntilterminated; \
    StatusMsg: "Installiere Python 3.12 ..."; \
    Check: not IsPython312Installed

; pip aktualisieren

Filename: "py.exe"; \
    Parameters: "-3.12 -m pip install --upgrade pip"; \
    Flags: runhidden waituntilterminated; \
    StatusMsg: "Aktualisiere pip ..."; \
    Check: IsPython312Installed

; Chatto-Pakete installieren

Filename: "py.exe"; \
    Parameters: "-3.12 -m pip install -r ""{app}\requirements.txt"""; \
    Flags: runhidden waituntilterminated; \
    StatusMsg: "Installiere Chatto-Pakete ..."; \
    Check: IsPython312Installed

; Tailscale installieren

Filename: "winget.exe"; \
    Parameters: "install -e --id Tailscale.Tailscale --accept-package-agreements --accept-source-agreements"; \
    Flags: waituntilterminated; \
    StatusMsg: "Installiere Tailscale ..."; \
    Check: not IsTailscaleInstalled

[Code]

var
  DependenciesInstalled: Boolean;

function IsPython312Installed: Boolean;
var
  ResultCode: Integer;
begin
  Result := Exec(
    'py.exe',
    '-3.12 --version',
    '',
    SW_HIDE,
    ewWaitUntilTerminated,
    ResultCode
  ) and (ResultCode = 0);
end;

function IsTailscaleInstalled: Boolean;
begin
  Result := FileExists(
    ExpandConstant('{pf}\Tailscale\tailscale.exe')
  );
end;

function InstallDependencies: Boolean;
var
  ResultCode: Integer;
begin
  Result := False;

  if not IsPython312Installed then
  begin
    MsgBox(
      'Python 3.12 wurde nicht gefunden.',
      mbError,
      MB_OK
    );
    exit;
  end;

  if not Exec(
    'py.exe',
    '-3.12 -m pip install --upgrade pip',
    '',
    SW_HIDE,
    ewWaitUntilTerminated,
    ResultCode
  ) or (ResultCode <> 0) then
  begin
    MsgBox(
      'pip konnte nicht aktualisiert werden.',
      mbError,
      MB_OK
    );
    exit;
  end;

  if not Exec(
    'py.exe',
    '-3.12 -m pip install -r "' +
    ExpandConstant('{app}\requirements.txt') + '"',
    '',
    SW_HIDE,
    ewWaitUntilTerminated,
    ResultCode
  ) or (ResultCode <> 0) then
  begin
    MsgBox(
      'Die Chatto-Pakete konnten nicht installiert werden.',
      mbError,
      MB_OK
    );
    exit;
  end;

  Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';

  if not IsPython312Installed then
  begin
    Result :=
      'Python 3.12 ist nicht installiert. ' +
      'Bitte installiere Python 3.12 und starte die Installation erneut.';
    exit;
  end;

  if not InstallDependencies then
  begin
    Result :=
      'Die benötigten Chatto-Abhängigkeiten konnten nicht installiert werden.';
    exit;
  end;
end;

