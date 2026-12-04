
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
PrivilegesRequired=lowest

UninstallDisplayIcon={app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico

[Tasks]
Name: "desktopicon"; Description: "Desktop-Verknüpfung erstellen"; Flags: unchecked

[Files]
Source: "{#ProjectDir}\developer\*"; DestDir: "{app}\developer"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#ProjectDir}\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Chatto"; Filename: "{app}\developer\launcher\start_chatto.bat"; WorkingDir: "{app}\developer"; IconFilename: "{app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico"

Name: "{autodesktop}\Chatto"; Filename: "{app}\developer\launcher\start_chatto.bat"; WorkingDir: "{app}\developer"; IconFilename: "{app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico"; Tasks: desktopicon

[Run]
Filename: "cmd.exe"; \
    Parameters: "/c py -3.12 --version"; \
    Flags: runhidden waituntilterminated; \
    StatusMsg: "Prüfe Python 3.12 ..."; \
    Check: not IsPython312Installed

Filename: "winget.exe"; \
    Parameters: "install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements"; \
    Flags: runhidden waituntilterminated; \
    StatusMsg: "Installiere Python 3.12 ..."; \
    Check: not IsPython312Installed

Filename: "cmd.exe"; \
    Parameters: "/c py -3.12 -m pip install --upgrade pip"; \
    Flags: runhidden waituntilterminated; \
    StatusMsg: "Aktualisiere pip ..."

Filename: "cmd.exe"; \
    Parameters: "/c py -3.12 -m pip install -r ""{app}\requirements.txt"""; \
    Flags: runhidden waituntilterminated; \
    StatusMsg: "Installiere Chatto-Pakete ..."

Filename: "{app}\developer\launcher\start_chatto.bat"; \
    Description: "Chatto starten"; \
    Flags: postinstall nowait skipifsilent

[Code]
function IsPython312Installed: Boolean;
var
  ResultCode: Integer;
begin
  Result := Exec(
    'cmd.exe',
    '/c py -3.12 --version',
    '',
    SW_HIDE,
    ewWaitUntilTerminated,
    ResultCode
  ) and (ResultCode = 0);
end;
