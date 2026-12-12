# Post-install fix-up.
# IMPORTANT: keep this file pure ASCII. PowerShell 5.1 reads BOM-less files as ANSI,
# so non-ASCII characters would break parsing.
param(
    [Parameter(Mandatory = $true)][string]$InstallDir
)

$ErrorActionPreference = 'Stop'
$log = Join-Path $InstallDir 'install_log.txt'

function Log([string]$m) {
    $line = '[' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '] ' + $m
    Add-Content -Path $log -Value $line -Encoding UTF8
}

function Write-Utf8NoBom([string]$path, [string]$text) {
    $dir = Split-Path $path -Parent
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    [System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))
}

try {
    Set-Content -Path $log -Value ("InstallDir: " + $InstallDir) -Encoding UTF8

    $pyBase = Join-Path $InstallDir 'runtime\py310'
    Log ("base python: " + $pyBase)

    # 1) both venvs: point 'home' at the bundled py310
    foreach ($v in @('main', 'rvc')) {
        $cfg = Join-Path $InstallDir ('runtime\' + $v + '\pyvenv.cfg')
        if (Test-Path $cfg) {
            $lines = Get-Content -Path $cfg
            $new = foreach ($l in $lines) {
                if ($l -match '^\s*home\s*=') { 'home = ' + $pyBase } else { $l }
            }
            Set-Content -Path $cfg -Value $new -Encoding ASCII
            Log ("patched pyvenv.cfg: " + $v)
        }
        else {
            Log ("MISSING pyvenv.cfg: " + $v)
        }
    }

    # 2) rvc env shares torch with main env via .pth
    $pth = Join-Path $InstallDir 'runtime\rvc\Lib\site-packages\_shared_tsoi.pth'
    $mainSp = Join-Path $InstallDir 'runtime\main\Lib\site-packages'
    Write-Utf8NoBom $pth $mainSp
    Log ("wrote _shared_tsoi.pth -> " + $mainSp)

    # 3) generate config.yaml from template
    $appDir = Join-Path $InstallDir 'app'
    $tpl = Join-Path $appDir 'installer\config.template.yaml'
    if (-not (Test-Path $tpl)) { $tpl = Join-Path $appDir 'config.template.yaml' }
    if (Test-Path $tpl) {
        $txt = Get-Content -Path $tpl -Raw -Encoding UTF8
        $txt = $txt.Replace('@APPDIR@', ($InstallDir -replace '\\', '/'))
        Write-Utf8NoBom (Join-Path $appDir 'config.yaml') $txt
        Log ("wrote config.yaml from " + $tpl)
    }
    else {
        Log 'MISSING config.template.yaml'
    }

    # 4) sanity check: can each interpreter start?
    foreach ($pair in @(@('main', 'runtime\main\Scripts\python.exe'),
                        @('rvc', 'runtime\rvc\Scripts\python.exe'))) {
        $name = $pair[0]
        $exe = Join-Path $InstallDir $pair[1]
        if (Test-Path $exe) {
            $out = & $exe -c "import sys;print(sys.prefix)" 2>&1
            Log ($name + " prefix: " + $out)
        }
        else {
            Log ("MISSING python.exe: " + $name)
        }
    }

    Log 'done'
    exit 0
}
catch {
    Log ('ERROR: ' + $_.Exception.Message)
    exit 1
}
