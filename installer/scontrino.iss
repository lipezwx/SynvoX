; Inno Setup 6.3+ script: Windows installer for Scontrino.
; Normally run by build_installer.ps1, which passes the version from src\scontrino\__init__.py:
;     iscc /DAppVersion=1.4.0 installer\scontrino.iss
; Needs the PyInstaller output in dist\Scontrino and the art from scripts\make_assets.py.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName      "Scontrino"
#define AppPublisher "Scontrino"
#define AppURL       "https://github.com/lipezwx/Scontrino"
#define AppExe       "Scontrino.exe"

[Setup]
; keep this AppId forever: it is how a new version finds and upgrades the old one.
; (Same id as Synvox: installing Scontrino 2.x replaces a Synvox 1.x install in place.)
AppId={{6F0D2C7A-5B1E-4C39-9A6E-2D8B7A41C5F3}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoDescription={#AppName} Setup

; per-user install by default (no admin prompt); "Install for all users" stays available
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\Scontrino
DefaultGroupName=Scontrino
DisableProgramGroupPage=yes
DisableWelcomePage=no
UsePreviousAppDir=no        ; Synvox lived in another folder: move to the new one
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

; look
WizardStyle=modern
WizardSizePercent=110
WizardImageFile=art\wizard_large_1x.bmp,art\wizard_large_2x.bmp
WizardSmallImageFile=art\wizard_small_1x.bmp,art\wizard_small_2x.bmp
WizardImageStretch=no
SetupIconFile=..\src\scontrino\assets\scontrino_icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}

; output
OutputDir=Output
OutputBaseFilename=Scontrino-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes

; upgrades: close a running copy, then restart it afterwards
CloseApplications=yes
RestartApplications=yes
SetupMutex=ScontrinoSetup

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
english.DeleteData=Also delete your Scontrino data (bills, income, settings and logs)?%n%nChoose No to keep it for a future install.
brazilianportuguese.DeleteData=Apagar também os seus dados do Scontrino (contas, receitas, configurações e logs)?%n%nEscolha Não para mantê-los para uma instalação futura.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; a stale bundle from an older version must not mix with the new one
Type: filesandordirs; Name: "{app}\_internal"
; the app was called Synvox before 2.0: take its old files and shortcuts away
Type: filesandordirs; Name: "{autopf}\Synvox\InvoiceExtractor"
Type: files; Name: "{autoprograms}\Synvox Invoice Extractor.lnk"
Type: files; Name: "{autodesktop}\Synvox Invoice Extractor.lnk"
Type: filesandordirs; Name: "{autoprograms}\Synvox"

[Files]
Source: "..\dist\Scontrino\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{app}\selftest.txt"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\Scontrino');
    if DirExists(DataDir) and not UninstallSilent then
      if MsgBox(CustomMessage('DeleteData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
