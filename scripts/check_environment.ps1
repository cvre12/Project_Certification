[CmdletBinding()]
param(
    [string]$PythonCommand = "python",
    [string]$TypstCommand = "typst",
    [string]$SkillRoot
)

if ([string]::IsNullOrWhiteSpace($SkillRoot)) {
    $SkillRoot = Split-Path -Parent $PSScriptRoot
}

function Test-CommandVersion {
    param(
        [Parameter(Mandatory = $true)][string]$Command,
        [Parameter(Mandatory = $true)][string]$Pattern,
        [Parameter(Mandatory = $true)][version]$MinimumVersion
    )

    $commandInfo = if ($Command -eq "python") {
        Get-Command python -ErrorAction SilentlyContinue
    }
    elseif ($Command -eq "typst") {
        Get-Command typst -ErrorAction SilentlyContinue
    }
    else {
        Get-Command $Command -ErrorAction SilentlyContinue
    }
    if (-not $commandInfo) {
        return [pscustomobject]@{
            usable = $false
            detected = $null
            reason = "command not found"
        }
    }

    try {
        $output = (& $Command --version 2>&1 | Out-String).Trim()
        $exitCode = $LASTEXITCODE
    }
    catch {
        return [pscustomobject]@{
            usable = $false
            detected = $null
            reason = "version command failed"
        }
    }

    if ($exitCode -ne 0) {
        return [pscustomobject]@{
            usable = $false
            detected = $null
            reason = "version command failed"
        }
    }

    $match = [regex]::Match($output, $Pattern, [Text.RegularExpressions.RegexOptions]::IgnoreCase)
    if (-not $match.Success) {
        return [pscustomobject]@{
            usable = $false
            detected = $null
            reason = "unrecognized version output"
        }
    }

    $detected = [version]$match.Groups[1].Value
    return [pscustomobject]@{
        usable = ($detected -ge $MinimumVersion)
        detected = $detected.ToString()
        reason = if ($detected -lt $MinimumVersion) { "unsupported version" } else { $null }
    }
}

$missing = @()
$python = Test-CommandVersion `
    -Command $PythonCommand `
    -Pattern '\bPython\s+(\d+\.\d+(?:\.\d+)?)' `
    -MinimumVersion ([version]'3.11')
if (-not $python.usable) {
    $missing += [pscustomobject]@{
        component = "Python"
        detected = $python.detected
        reason = $python.reason
        install = "winget install --id Python.Python.3.13 -e"
        verify = "python --version"
    }
}

$typst = Test-CommandVersion `
    -Command $TypstCommand `
    -Pattern '\btypst\s+(\d+\.\d+(?:\.\d+)?)' `
    -MinimumVersion ([version]'0.14')
if (-not $typst.usable) {
    $missing += [pscustomobject]@{
        component = "Typst"
        detected = $typst.detected
        reason = $typst.reason
        install = "winget install --id Typst.Typst -e"
        verify = "typst --version"
    }
}

$venvPython = Join-Path $SkillRoot ".venv\Scripts\python.exe"
$dependencyChecker = Join-Path $PSScriptRoot "check_runtime_dependencies.py"
$venvUsable = $false
if (Test-Path -LiteralPath $venvPython -PathType Leaf) {
    $venv = Test-CommandVersion `
        -Command $venvPython `
        -Pattern '\bPython\s+(\d+\.\d+(?:\.\d+)?)' `
        -MinimumVersion ([version]'3.11')
    if ($venv.usable) {
        & $venvPython $dependencyChecker 2>&1 | Out-Null
        $versionsOk = ($LASTEXITCODE -eq 0)
        if ($versionsOk) {
            & $venvPython -c "import pydantic, yaml, fitz, rapidfuzz, jinja2" 2>&1 | Out-Null
            $importsOk = ($LASTEXITCODE -eq 0)
            if ($importsOk) {
                & $venvPython -m pip check 2>&1 | Out-Null
                $venvUsable = ($LASTEXITCODE -eq 0)
            }
        }
    }
}

if (-not $venvUsable) {
    $missing += [pscustomobject]@{
        component = "Python environment"
        detected = $null
        reason = "virtual environment or required dependencies are unusable"
        install = @(
            "python -m venv .venv",
            ".\.venv\Scripts\python.exe -m pip install --upgrade pip",
            ".\.venv\Scripts\python.exe -m pip install -e ."
        )
        verify = @(
            ".\.venv\Scripts\python.exe --version",
            ".\.venv\Scripts\python.exe -m pip check"
        )
    }
}

if ($missing.Count -gt 0) {
    $missing | ConvertTo-Json -Depth 4
    exit 2
}
[pscustomobject]@{
    ok = $true
    python = $python.detected
    typst = $typst.detected
} | ConvertTo-Json
