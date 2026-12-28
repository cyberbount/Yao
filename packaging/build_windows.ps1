# Build reproducible Windows native bundles for Yao GUI + yao-cli.
# Run in Windows PowerShell from the repository root on a Windows 10/11 host.

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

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
        foreach ($Tag in @("-3.13", "-3.12", "-3.11")) {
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
    throw "No standard (GIL-enabled) Python 3.11-3.13 runtime found. Install CPython 3.12/3.13 (non-free-threaded) for PySide6 support."
}

$VenvDir = Join-Path $Root ".venv-win"
if (-not (Test-Path $VenvDir)) {
    $BasePython = Resolve-StandardPython
    Write-Host "Using base Python: $BasePython"
    Invoke-Native $BasePython -m venv $VenvDir
}

$Py = Join-Path $VenvDir "Scripts\python.exe"
Invoke-Native $Py -m pip install --upgrade pip
Invoke-Native $Py -m pip install -r (Join-Path $Root "requirements.txt")
Invoke-Native $Py -m pip install pyinstaller

# Run unit and CLI sanity checks natively on Windows before packaging
$env:QT_QPA_PLATFORM = "offscreen"
Invoke-Native $Py -m unittest discover -s tests -v

# Build GUI (onedir avoids slow single-file temp unpacking) and CLI bundles
Invoke-Native $Py -m PyInstaller --noconfirm --clean (Join-Path $Root "packaging\yao.spec")
Invoke-Native $Py -m PyInstaller --noconfirm --clean (Join-Path $Root "packaging\yao_cli.spec")

# Emit SHA-256 verification manifest for release binaries
$Checksums = Join-Path $Root "dist\SHA256SUMS.txt"
Get-ChildItem -Path (Join-Path $Root "dist") -Recurse -File |
    Where-Object { $_.Extension -in ".exe", ".dll", ".pyd" } |
    ForEach-Object {
        $Hash = (Get-FileHash -Algorithm SHA256 -Path $_.FullName).Hash.ToLowerInvariant()
        "$Hash  $($_.FullName.Substring($Root.Length + 1))"
    } | Set-Content -Encoding UTF8 $Checksums

Write-Host "Build completed. Output under $Root\dist\Yao and $Root\dist\yao-cli"
Write-Host "Checksums saved to $Checksums"
