# Reproducible Windows x64 release build from PY_APP source of truth (Yao v0.2.0)
# Stages ONLY clean runtime/test/spec/packaging files (never reports/artifacts/tools/DOCX).
# Uses --no-deps against requirements-build.lock (frozen environment exact pins).

param(
    [string]$WorkDir = "",
    [string]$GitCommit = "",
    [string]$GitBranch = "",
    [string]$GitDirty = "unknown",
    [switch]$SkipTests,
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Split-Path -Parent $PSScriptRoot)).ProviderPath
$AppVersion = "0.2.0"

function Invoke-Native {
    param(
        [Parameter(Mandatory = $true)][string]$Exe,
        [Parameter(ValueFromRemainingArguments = $true)][string[]]$Args
    )
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $Exe @Args
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prev
    }
    if ($code -ne 0) {
        throw "Command failed with exit code ${code}: $Exe $($Args -join ' ')"
    }
}

function Resolve-StandardPython {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        foreach ($Tag in @("-3.13", "-3.12")) {
            $Exe = (& py $Tag -c "import sys; print(sys.executable); assert getattr(sys, '_is_gil_enabled', lambda: True)()" 2>$null) | Select-Object -First 1
            if ($LASTEXITCODE -eq 0 -and $Exe -and (Test-Path $Exe.Trim())) {
                return $Exe.Trim()
            }
        }
        foreach ($Cmd in @("python.exe", "python3.exe")) {
            $Found = Get-Command $Cmd -ErrorAction SilentlyContinue
            if ($Found -and ($Found.Source -notlike "*\WindowsApps\*")) {
                $Exe = (& $Found.Source -c "import sys; print(sys.executable); assert getattr(sys, '_is_gil_enabled', lambda: True)()" 2>$null) | Select-Object -First 1
                if ($LASTEXITCODE -eq 0 -and $Exe -and (Test-Path $Exe.Trim())) {
                    return $Exe.Trim()
                }
            }
        }
    } finally {
        $ErrorActionPreference = $prev
    }
    throw "No standard (GIL-enabled) Python 3.12/3.13 runtime found."
}

function Resolve-ISCC {
    $Found = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
    if ($Found) { return $Found.Source }
    foreach ($Path in @(
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        "C:\Program Files\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    )) {
        if (Test-Path $Path) { return $Path }
    }
    return ""
}

# Always stage a clean runtime-only tree into native NTFS BuildRoot so non-release academic/dev
# directories (reports/, artifacts/, tools/, document/, *.docx) can NEVER enter the build context.
if ($WorkDir -eq "") {
    $WorkDir = Join-Path $env:LOCALAPPDATA "Temp\yao-pyapp-release-build"
}
Write-Host "Staging clean core tree from source of truth ($RepoRoot) -> $WorkDir"
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

foreach ($Sub in @("yao", "ui", "tests", "packaging")) {
    $DestSub = Join-Path $WorkDir $Sub
    if (Test-Path $DestSub) { Remove-Item -Recurse -Force $DestSub }
    Copy-Item -Recurse -Force (Join-Path $RepoRoot $Sub) $DestSub
    Get-ChildItem -Path $DestSub -Directory -Recurse -Filter "__pycache__" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
}
$DestDocs = Join-Path $WorkDir "docs"
if (Test-Path $DestDocs) { Remove-Item -Recurse -Force $DestDocs }
New-Item -ItemType Directory -Force -Path $DestDocs | Out-Null
foreach ($Doc in @("YAF_FORMAT_SPEC.md", "reference_yaf_reader.py", "BUILD_AND_RECOVERY.md", "WINDOWS_NATIVE_CHECKLIST.md")) {
    Copy-Item -Force (Join-Path $RepoRoot "docs\$Doc") (Join-Path $DestDocs $Doc)
}
foreach ($File in @("app.py", "LICENSE", "README.md", "AGENTS.md", "pyproject.toml", "requirements.txt", "requirements-build.lock")) {
    Copy-Item -Force (Join-Path $RepoRoot $File) (Join-Path $WorkDir $File)
}

$BuildRoot = $WorkDir
Set-Location $BuildRoot

$VenvDir = Join-Path $BuildRoot ".venv-win"
if (-not (Test-Path $VenvDir)) {
    $BasePython = Resolve-StandardPython
    Write-Host "Creating clean Windows venv with: $BasePython"
    Invoke-Native $BasePython -m venv $VenvDir
}

$Py = Join-Path $VenvDir "Scripts\python.exe"
$PyVer = (& $Py -c "import platform; print(platform.python_version())").Trim()
Write-Host "Active build Python: $PyVer ($Py)"

Invoke-Native $Py -m pip install --upgrade pip
# Install strictly from locked full graph using --no-deps so no floating version can slip in
Invoke-Native $Py -m pip install --no-deps -r (Join-Path $BuildRoot "requirements-build.lock")
Invoke-Native $Py -m pip check

# Verify core decoupling before testing/packaging
Invoke-Native $Py -c "import sys, yao.archive, yao.cli, yao.folder_backup; assert 'PySide6' not in sys.modules; print('WIN_CORE_DECOUPLING_OK')"

# Generate ICO and wizard BMP assets if missing
$IconFile = Join-Path $BuildRoot "packaging\assets\yao.ico"
if (-not (Test-Path $IconFile)) {
    $env:QT_QPA_PLATFORM = "offscreen"
    Invoke-Native $Py (Join-Path $BuildRoot "packaging\generate_assets.py")
}

# Run full Windows native unit test suite
if (-not $SkipTests) {
    $env:QT_QPA_PLATFORM = "offscreen"
    Invoke-Native $Py -m unittest discover -s tests -v
}

# Clean old build/dist/release inside BuildRoot
foreach ($CleanDir in @("build", "dist", "release")) {
    $Target = Join-Path $BuildRoot $CleanDir
    if (Test-Path $Target) { Remove-Item -Recurse -Force $Target }
}
New-Item -ItemType Directory -Force -Path (Join-Path $BuildRoot "release") | Out-Null

# Build GUI and headless CLI bundles
Invoke-Native $Py -m PyInstaller --noconfirm --clean (Join-Path $BuildRoot "packaging\yao.spec")
Invoke-Native $Py -m PyInstaller --noconfirm --clean (Join-Path $BuildRoot "packaging\yao_cli.spec")

# Verify PE import closure (hard & delay imports) + GUI required assets + zero Qt files/PE imports in CLI
Invoke-Native $Py (Join-Path $BuildRoot "packaging\check_pe_closure.py") --gui-dir (Join-Path $BuildRoot "dist\Yao") --cli-dir (Join-Path $BuildRoot "dist\yao-cli")

# Assemble Portable ZIP (Yao + isolated cli + docs + README + LICENSE)
$PortableStage = Join-Path $BuildRoot "build\portable_stage\Yao-$AppVersion-Portable-x64"
New-Item -ItemType Directory -Force -Path $PortableStage | Out-Null
Copy-Item -Recurse -Force (Join-Path $BuildRoot "dist\Yao\*") $PortableStage
New-Item -ItemType Directory -Force -Path (Join-Path $PortableStage "cli") | Out-Null
Copy-Item -Recurse -Force (Join-Path $BuildRoot "dist\yao-cli\*") (Join-Path $PortableStage "cli")
New-Item -ItemType Directory -Force -Path (Join-Path $PortableStage "docs") | Out-Null
foreach ($Doc in @("YAF_FORMAT_SPEC.md", "reference_yaf_reader.py", "BUILD_AND_RECOVERY.md")) {
    Copy-Item -Force (Join-Path $BuildRoot "docs\$Doc") (Join-Path $PortableStage "docs\$Doc")
}
Copy-Item -Force (Join-Path $BuildRoot "README.md") (Join-Path $PortableStage "README.md")
Copy-Item -Force (Join-Path $BuildRoot "LICENSE") (Join-Path $PortableStage "LICENSE")

$PortableZip = Join-Path $BuildRoot "release\Yao-$AppVersion-Portable-x64.zip"
Compress-Archive -Path $PortableStage -DestinationPath $PortableZip -CompressionLevel Optimal -Force
Write-Host "Created Portable ZIP: $PortableZip"

# Build standard Windows Setup installer with Inno Setup 6
$SetupExe = Join-Path $BuildRoot "release\Yao-$AppVersion-Setup-x64.exe"
$IsccVersion = ""
if (-not $SkipInstaller) {
    $Iscc = Resolve-ISCC
    if (-not $Iscc) {
        throw "Inno Setup 6 (ISCC.exe) not found. Install via: winget install --id JRSoftware.InnoSetup -e"
    }
    foreach ($RegKey in @(
        "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1",
        "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1",
        "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1"
    )) {
        if (Test-Path $RegKey) {
            $IsccVersion = (Get-ItemProperty -Path $RegKey -Name DisplayVersion -ErrorAction SilentlyContinue).DisplayVersion
            if ($IsccVersion) { break }
        }
    }
    Write-Host "Compiling Windows installer with ISCC ($IsccVersion): $Iscc"
    Invoke-Native $Iscc (Join-Path $BuildRoot "packaging\yao_setup.iss")
    if (-not (Test-Path $SetupExe)) {
        throw "Expected installer was not produced: $SetupExe"
    }
    Write-Host "Created Setup installer: $SetupExe"
}

# Capture exact frozen pip dependencies
$FrozenLock = Join-Path $BuildRoot "release\requirements-frozen-win313.txt"
& $Py -m pip freeze | Set-Content -Encoding UTF8 $FrozenLock

# Emit SHA-256 checksums and full source-traceable provenance
Invoke-Native $Py (Join-Path $BuildRoot "packaging\emit_provenance.py") `
    --root $BuildRoot `
    --source-of-truth $RepoRoot `
    --version $AppVersion `
    --inno-version $IsccVersion `
    --git-commit $GitCommit `
    --git-branch $GitBranch `
    --git-dirty $GitDirty

# Publish built release deliverables & fresh dist bundles back into PY_APP\release and PY_APP\dist (both gitignored)
$DestRelease = Join-Path $RepoRoot "release"
if (Test-Path $DestRelease) { Remove-Item -Recurse -Force $DestRelease }
New-Item -ItemType Directory -Force -Path $DestRelease | Out-Null
Copy-Item -Recurse -Force (Join-Path $BuildRoot "release\*") $DestRelease

$DestDist = Join-Path $RepoRoot "dist"
if (Test-Path $DestDist) { Remove-Item -Recurse -Force $DestDist }
New-Item -ItemType Directory -Force -Path $DestDist | Out-Null
Copy-Item -Recurse -Force (Join-Path $BuildRoot "dist\*") $DestDist
Copy-Item -Force (Join-Path $BuildRoot "release\SHA256SUMS.txt") (Join-Path $DestDist "SHA256SUMS.txt")

Write-Host "=== YAO $AppVersion WINDOWS RELEASE BUILD COMPLETED (SOURCE OF TRUTH: $RepoRoot) ==="
Get-Content (Join-Path $DestRelease "SHA256SUMS.txt")
