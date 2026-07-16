from pathlib import Path


def test_powershell_launcher_can_guide_missing_python_and_typst() -> None:
    script = Path("scripts/check_environment.ps1").read_text(encoding="utf-8")
    assert "Get-Command python" in script
    assert "Get-Command typst" in script
    assert "winget install --id Python.Python.3.13 -e" in script
    assert "winget install --id Typst.Typst -e" in script
