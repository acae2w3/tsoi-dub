; ============================================================
;  Tsoi-Dub —— 全量离线安装包（Inno Setup 6）
;  编译：ISCC.exe tsoi-dub.iss
; ============================================================

; 改成你的仓库/环境根目录（其下应有 tsoi-dub、envs、tools、.models）
#define SrcRoot "E:\vidaos"

#define AppName "崔嗓子 Tsoi-Dub"
#define AppVersion "0.1.0"
#define AppExe "runtime\main\Scripts\pythonw.exe"

[Setup]
AppId={{A7C4E2B1-9F3D-4E6A-8B2C-5D1F0A3E7C94}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Tsoi-Dub
DefaultDirName={autopf}\TsoiDub
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#SrcRoot}\dist
OutputBaseFilename=TsoiDub-Setup-{#AppVersion}
Compression=lzma2/fast
SolidCompression=yes
; >4.2GB 无法塞进单个 Setup.exe（Windows 限制），必须分卷：
; 产物 = Setup.exe + Setup-1.bin + Setup-2.bin ...，所有文件要放在一起
DiskSpanning=yes
DiskSliceSize=2100000000
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}
CloseApplications=no
RestartApplications=no
AllowNoIcons=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务:"

[Files]
; ---- 程序本体（不含输出、临时目录、本机配置）----
Source: "{#SrcRoot}\tsoi-dub\*"; DestDir: "{app}\app"; \
    Excludes: "out\*,work\*,.dsh\*,__pycache__\*,*.pyc,*.iss,config.yaml,models\silero\*"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

; ---- 基础 Python 3.10 ----
Source: "{#SrcRoot}\tools\py310\*"; DestDir: "{app}\runtime\py310"; \
    Excludes: "__pycache__\*,*.pyc"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

; ---- 主环境（torch / seed-vc / transformers）----
Source: "{#SrcRoot}\envs\tsoi\*"; DestDir: "{app}\runtime\main"; \
    Excludes: "__pycache__\*,*.pyc,Lib\site-packages\torch\lib\*.lib"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

; ---- RVC 环境（fairseq 老栈）----
Source: "{#SrcRoot}\envs\rvc\*"; DestDir: "{app}\runtime\rvc"; \
    Excludes: "__pycache__\*,*.pyc"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

; ---- 崔的声音模型 ----
Source: "{#SrcRoot}\.models\tsoi_rvc\*"; DestDir: "{app}\.models\tsoi_rvc"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

; ---- ffmpeg ----
Source: "{#SrcRoot}\tools\ffmpeg.exe"; DestDir: "{app}\tools"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; Parameters: "-m tsoi_dub.gui"; WorkingDir: "{app}\app"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Parameters: "-m tsoi_dub.gui"; WorkingDir: "{app}\app"; Tasks: desktopicon

[Run]
; 安装完修正路径（pyvenv.cfg / .pth / config.yaml）
Filename: "powershell.exe"; \
    Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\app\installer\fix_install.ps1"" -InstallDir ""{app}"""; \
    StatusMsg: "正在配置运行环境..."; Flags: runhidden waituntilterminated

Filename: "{app}\{#AppExe}"; Parameters: "-m tsoi_dub.gui"; WorkingDir: "{app}\app"; \
    Description: "启动 {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 只清理临时工作目录；out\ 里是用户的成品音频，卸载时保留
Type: filesandordirs; Name: "{app}\app\work"
