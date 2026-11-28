# PyInstaller: três executáveis numa só pasta (onedir), compartilhando o Python.
#   pyinstaller --noconfirm --distpath build/windows/dist --workpath build/windows/work \
#       packaging/windows/claude-aqui.spec
# O ícone (build/windows/claude-aqui.ico) é gerado antes por make_icon.py.
import os

HERE = os.path.abspath(SPECPATH)
ROOT = os.path.dirname(os.path.dirname(HERE))
ICON = os.path.join(ROOT, "build", "windows", "claude-aqui.ico")
VERSION_FILE = os.path.join(ROOT, "build", "windows", "version.txt")


def analysis(script, excludes=()):
    return Analysis([os.path.join(HERE, script)], pathex=[ROOT], excludes=list(excludes))


gui = analysis("entry_gui.py")
cli = analysis("entry_cli.py")
launch = analysis("entry_launch.py", excludes=["tkinter"])


def exe(a, name, console):
    return EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name=name,
               console=console, icon=ICON, version=VERSION_FILE, upx=False)


coll = COLLECT(
    exe(gui, "ClaudeAqui", False), gui.binaries, gui.datas,
    exe(cli, "claude-aqui", True), cli.binaries, cli.datas,
    exe(launch, "claude-aqui-launch", False), launch.binaries, launch.datas,
    [("claude-aqui.ico", ICON, "DATA")],
    name="ClaudeAqui", upx=False,
)
