```iss
#define ProjectDir SourcePath
#define MyAppName "Chatto"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Chatto"

#define LogoPath ProjectDir + "\developer\launcher\Chatto-Logo mit Sprachblasen.ico"

[Setup]
AppId={{A3D27B9C-8F41-4B5E-A625-1D9C73E4B210}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}

DefaultDirName={localappdata}\Programs\Chatto
DefaultGroupName=Chatto
DisableProgramGroupPage=yes

OutputDir=installer_output
OutputBaseFilename=Chatto-Setup

Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

UninstallDisplayIcon={app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico

[Tasks]
Name: "desktopicon"; Description: "Desktop-Verknüpfung erstellen"; Flags: unchecked

[Files]
; Gesamten Developer-Ordner übernehmen
Source: "{#ProjectDir}\developer\*"; DestDir: "{app}\developer"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Startmenü
Name: "{autoprograms}\Chatto"; Filename: "{app}\developer\launcher\start_chatto.bat"; WorkingDir: "{app}\developer"; IconFilename: "{app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico"

; Desktop
Name: "{autodesktop}\Chatto"; Filename: "{app}\developer\launcher\start_chatto.bat"; WorkingDir: "{app}\developer"; IconFilename: "{app}\developer\launcher\Chatto-Logo mit Sprachblasen.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\developer\launcher\start_chatto.bat"; Description: "Chatto starten"; Flags: postinstall nowait skipifsilent
```
