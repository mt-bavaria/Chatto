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

Name: "{autoprograms}\Chatto"; Filename: "{app}\developer\launcher\start_chatto.bat"; WorkingDir: "{app}\developer\launcher"; IconFilename: "{app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico"

Name: "{autodesktop}\Chatto"; Filename: "{app}\developer\launcher\start_chatto.bat"; WorkingDir: "{app}\developer\launcher"; IconFilename: "{app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico"; Tasks: desktopicon
    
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
    StatusMsg: "Aktualisiere pip ..."

; Chatto-Pakete installieren

Filename: "py.exe"; \
    Parameters: "-3.12 -m pip install -r ""{app}\requirements.txt"""; \
    Flags: runhidden waituntilterminated; \
    StatusMsg: "Installiere Chatto-Pakete ..."

; Tailscale installieren, falls nicht vorhanden

Filename: "winget.exe"; \
    Parameters: "install -e --id Tailscale.Tailscale --accept-package-agreements --accept-source-agreements"; \
    Flags: waituntilterminated; \
    StatusMsg: "Lade Tailscale herunter und installiere es ..."; \
    Check: not IsTailscaleInstalled

; Chatto starten

Filename: "{app}\developer\launcher\start_chatto.bat"; \
    Description: "Chatto starten"; \
    Flags: postinstall nowait skipifsilent

[Code]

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
