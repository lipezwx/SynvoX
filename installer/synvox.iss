; Inno Setup 6.3+ script: Windows installer for Synvox Invoice Extractor.
; Normally run by build_installer.ps1, which passes the version from src\synvox_invoice\__init__.py:
;     iscc /DAppVersion=1.4.0 installer\synvox.iss
; Needs the PyInstaller output in dist\SynvoxInvoiceExtractor and the art from scripts\make_assets.py.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName      "Synvox Invoice Extractor"
#define AppPublisher "Synvox"
#define AppURL       "https://github.com/lipezwx/synvox"
#define AppExe       "SynvoxInvoiceExtractor.exe"

[Setup]
; keep this AppId forever: it is how a new version finds and upgrades the old one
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
DefaultDirName={autopf}\Synvox\InvoiceExtractor
DefaultGroupName=Synvox
DisableProgramGroupPage=yes
DisableWelcomePage=no
UsePreviousAppDir=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

; look
WizardStyle=modern
WizardSizePercent=110
WizardImageFile=art\wizard_large_1x.bmp,art\wizard_large_2x.bmp
WizardSmallImageFile=art\wizard_small_1x.bmp,art\wizard_small_2x.bmp
WizardImageStretch=no
SetupIconFile=..\src\synvox_invoice\assets\synvox_icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}

; output
OutputDir=Output
OutputBaseFilename=Synvox-Invoice-Extractor-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes

; upgrades: close a running copy, then restart it afterwards
CloseApplications=yes
RestartApplications=yes
SetupMutex=SynvoxInvoiceExtractorSetup

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
english.DeleteData=Also delete your Synvox data (bills, income, settings and logs)?%n%nChoose No to keep it for a future install.
brazilianportuguese.DeleteData=Apagar também os seus dados do Synvox (contas, receitas, configurações e logs)?%n%nEscolha Não para mantê-los para uma instalação futura.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; a stale bundle from an older version must not mix with the new one
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\SynvoxInvoiceExtractor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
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
    DataDir := ExpandConstant('{localappdata}\Synvox\InvoiceExtractor');
    if DirExists(DataDir) and not UninstallSilent then
      if MsgBox(CustomMessage('DeleteData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
