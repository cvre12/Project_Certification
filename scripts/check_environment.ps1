$missing = @()
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    $missing += [pscustomobject]@{
        component = "Python"
        install = "winget install --id Python.Python.3.13 -e"
        verify = "python --version"
    }
}
if (-not (Get-Command typst -ErrorAction SilentlyContinue)) {
    $missing += [pscustomobject]@{
        component = "Typst"
        install = "winget install --id Typst.Typst -e"
        verify = "typst --version"
    }
}
if ($missing.Count -gt 0) {
    $missing | ConvertTo-Json -Depth 3
    exit 2
}
[pscustomobject]@{
    ok = $true
    python = (python --version 2>&1)
    typst = (typst --version 2>&1)
} | ConvertTo-Json
