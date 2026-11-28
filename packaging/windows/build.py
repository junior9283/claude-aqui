"""Gera o instalador do Windows: ícone → PyInstaller → Inno Setup.

    python packaging/windows/build.py VERSÃO      # ex.: 1.2.0 (padrão 0.0.0)

Saída: dist/ClaudeAqui-VERSÃO-setup.exe. Precisa de PyInstaller e Pillow no Python
atual e do Inno Setup 6 (ISCC.exe no PATH ou na pasta padrão).
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
BUILD = ROOT / "build" / "windows"

VERSION_INFO = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}),
  kids=[
    StringFileInfo([StringTable('041604B0', [
      StringStruct('CompanyName', 'Claude Aqui'),
      StringStruct('FileDescription', 'Claude Aqui'),
      StringStruct('FileVersion', '{v}'),
      StringStruct('ProductName', 'Claude Aqui'),
      StringStruct('ProductVersion', '{v}')])]),
    VarFileInfo([VarStruct('Translation', [0x0416, 1200])])
  ]
)
"""


def iscc() -> str:
    found = shutil.which("ISCC")
    if found:
        return found
    local = os.environ.get("LOCALAPPDATA")
    bases = (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
             local and os.path.join(local, "Programs"))
    for base in filter(None, bases):
        candidate = Path(base) / "Inno Setup 6" / "ISCC.exe"
        if candidate.is_file():
            return str(candidate)
    sys.exit("Inno Setup 6 (ISCC.exe) não encontrado.")


def main() -> None:
    version = sys.argv[1] if len(sys.argv) > 1 else "0.0.0"
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)([-+][0-9A-Za-z.-]+)?", version)
    if not match:
        sys.exit(f"Versão inválida: {version}")
    numbers = [int(n) for n in match.groups()[:3]]
    BUILD.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(HERE / "make_icon.py"), str(BUILD / "claude-aqui.ico")],
                   check=True)
    (BUILD / "version.txt").write_text(
        VERSION_INFO.format(t=tuple(numbers + [0]), v=version), encoding="utf-8")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--distpath", str(BUILD / "dist"), "--workpath", str(BUILD / "work"),
                    str(HERE / "claude-aqui.spec")], check=True, cwd=ROOT)
    subprocess.run([iscc(), f"/DAppVersion={version}", f"/DSourceDir={BUILD / 'dist' / 'ClaudeAqui'}",
                    f"/DIconFile={BUILD / 'claude-aqui.ico'}", f"/O{ROOT / 'dist'}",
                    str(HERE / "claude-aqui.iss")], check=True)


if __name__ == "__main__":
    main()
