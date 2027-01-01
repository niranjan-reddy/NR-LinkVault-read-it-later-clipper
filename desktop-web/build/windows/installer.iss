#define AppName "LinkVault"
#define AppVersion "1.0.0"
#define AppPublisher "LinkVault"
#define DistributionDir "dist\LinkVault"

[Setup]
AppId={{D1869087-1B85-4AF9-8C18-513522BFA47D}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\LinkVault
DefaultGroupName=LinkVault
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=LinkVault-Setup-v1.0.0
SetupIconFile=linkvault.ico
UninstallDisplayIcon={app}\LinkVault.exe
ArchitecturesInstallIn64BitMode=x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
LicenseFile=EULA.txt

[Files]
Source: "{#DistributionDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\LinkVault"; Filename: "{app}\LinkVault.exe"
Name: "{autodesktop}\LinkVault"; Filename: "{app}\LinkVault.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked

[Run]
Filename: "{app}\LinkVault.exe"; Description: "Launch LinkVault"; Flags: postinstall nowait skipifsilent