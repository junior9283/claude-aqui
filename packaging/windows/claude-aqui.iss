; Instalador do Claude Aqui para Windows (Inno Setup 6). Gerado por build.py, que passa
; /DAppVersion, /DSourceDir (saída do PyInstaller) e /DIconFile.
; Instala só para o usuário atual: não pede administrador, e os itens de menu ficam em HKCU.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F0D6C5E-2B7A-4C59-9D3E-6A8F1C2B9E47}
AppName=Claude Aqui
AppVersion={#AppVersion}
AppVerName=Claude Aqui {#AppVersion}
AppPublisher=Claude Aqui
AppPublisherURL=https://junior9283.github.io/claude-aqui/
AppSupportURL=https://github.com/junior9283/claude-aqui/issues
DefaultDirName={autopf}\Claude Aqui
DefaultGroupName=Claude Aqui
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=ClaudeAqui-{#AppVersion}-setup
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\ClaudeAqui.exe
UninstallDisplayName=Claude Aqui
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
ChangesEnvironment=yes
CloseApplications=yes
LicenseFile=..\..\LICENSE

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "addtopath"; Description: "Adicionar o comando claude-aqui ao PATH (para usar no terminal)"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Claude Aqui"; Filename: "{app}\ClaudeAqui.exe"
Name: "{group}\Desinstalar o Claude Aqui"; Filename: "{uninstallexe}"

[Run]
; Ativa o item "Abrir Claude Code aqui" uma única vez (quem desativar não o vê ligado de novo).
Filename: "{app}\claude-aqui.exe"; Parameters: "--auto-enable"; Flags: runhidden waituntilterminated; StatusMsg: "Ativando o item no menu do Explorador de Arquivos..."
Filename: "{app}\ClaudeAqui.exe"; Description: "Abrir o Claude Aqui"; Flags: postinstall nowait skipifsilent

[UninstallRun]
; Remove os itens de menu (HKCU) e a configuração antes de apagar os arquivos.
Filename: "{app}\claude-aqui.exe"; Parameters: "--remove-all"; Flags: runhidden waituntilterminated; RunOnceId: "RemoveAll"

[Code]
const
  EnvKey = 'Environment';

function PathWithout(Path, Dir: string): string;
var
  Rest, Item: string;
  P: Integer;
begin
  Result := '';
  Rest := Path;
  while Rest <> '' do
  begin
    P := Pos(';', Rest);
    if P = 0 then
    begin
      Item := Rest;
      Rest := '';
    end else begin
      Item := Copy(Rest, 1, P - 1);
      Delete(Rest, 1, P);
    end;
    if (Item <> '') and (CompareText(RemoveBackslashUnlessRoot(Item), RemoveBackslashUnlessRoot(Dir)) <> 0) then
    begin
      if Result <> '' then
        Result := Result + ';';
      Result := Result + Item;
    end;
  end;
end;

procedure SetUserPath(Value: string);
begin
  RegWriteExpandStringValue(HKEY_CURRENT_USER, EnvKey, 'Path', Value);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Path, Dir: string;
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('addtopath') then
  begin
    Dir := ExpandConstant('{app}');
    if not RegQueryStringValue(HKEY_CURRENT_USER, EnvKey, 'Path', Path) then
      Path := '';
    Path := PathWithout(Path, Dir);
    if Path <> '' then
      Path := Path + ';';
    SetUserPath(Path + Dir);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Path: string;
begin
  if (CurUninstallStep = usPostUninstall) and
     RegQueryStringValue(HKEY_CURRENT_USER, EnvKey, 'Path', Path) then
  begin
    Path := PathWithout(Path, ExpandConstant('{app}'));
    if Path = '' then
      RegDeleteValue(HKEY_CURRENT_USER, EnvKey, 'Path')
    else
      SetUserPath(Path);
  end;
end;
