import shutil
import stat
import sys
from pathlib import Path

import pytest

from claude_aqui.winregistry import CLASSES_ROOT

ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = ROOT / "bin" / "claude-aqui-launch"

# Utilitários do sistema que o lançador pode usar. O PATH dos testes contém só
# estes (via links simbólicos) e o fakebin, para que terminais, notify-send,
# zenity e claude reais da máquina não interfiram nos resultados.
SYSTEM_TOOLS = ("sh", "bash", "sed", "awk", "head", "tr", "cat", "dirname", "mkdir", "touch", "sleep", "cut", "grep", "env", "mktemp", "rm", "rmdir", "ls")


@pytest.fixture
def launcher_env(tmp_path):
    """Devolve (env, fakebin, log); o PATH do env só enxerga fakebin e sysbin."""
    fakebin = tmp_path / "fakebin"
    sysbin = tmp_path / "sysbin"
    fakebin.mkdir()
    sysbin.mkdir()
    for tool in SYSTEM_TOOLS:
        found = shutil.which(tool, path="/usr/bin:/bin")
        if found:
            (sysbin / tool).symlink_to(found)
    home = tmp_path / "home"
    home.mkdir()
    log = tmp_path / "terminal.log"
    env = {
        "PATH": f"{fakebin}:{sysbin}",
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "LANG": "C.UTF-8",
        "CLAUDE_AQUI_ROOT": str(tmp_path / "root"),
    }
    return env, fakebin, log


def write_executable(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def make_fake_terminal(fakebin: Path, log: Path, name: str) -> None:
    """Terminal falso: grava o cwd e cada argumento (ARG<...>) em `log`."""
    write_executable(
        fakebin / name,
        f'printf "PWD<%s>\\n" "$PWD" >> "{log}"\n'
        f'for a in "$@"; do printf "ARG<%s>\\n" "$a" >> "{log}"; done\n',
    )


def make_fake_claude(path: Path, log: Path) -> None:
    write_executable(path, f'printf "CLAUDE<%s>\\n" "$PWD" >> "{log}"\n')


@pytest.fixture(autouse=True)
def _sem_config_do_sistema(tmp_path, monkeypatch):
    """Os testes não podem depender do /etc/xdg da máquina (semente do uca.xml do Thunar)."""
    monkeypatch.setenv("XDG_CONFIG_DIRS", str(tmp_path / "xdg-sistema-inexistente"))


# A suíte de Linux depende de sh, links simbólicos e permissões POSIX: no Windows
# só rodam os testes de tests/windows (que também rodam no Linux, com registro falso).
if sys.platform == "win32":
    collect_ignore_glob = ["test_*.py", "managers/*", "launcher/*"]


class FakeRegistry:
    """Mesma interface do WinRegistry, em memória; chaves sem diferença de caixa."""

    def __init__(self):
        self.keys: dict[str, dict[str, str]] = {}

    def display(self, key: str) -> str:
        return f"HKEY_CURRENT_USER\\{CLASSES_ROOT}\\{key}"

    def exists(self, key: str) -> bool:
        return key.lower() in self.keys

    def get(self, key: str, name: str):
        return self.keys.get(key.lower(), {}).get(name)

    def set(self, key: str, name: str, value: str) -> None:
        parts = key.lower().split("\\")
        for i in range(1, len(parts)):  # como no registro, os pais passam a existir
            self.keys.setdefault("\\".join(parts[:i]), {})
        self.keys.setdefault(key.lower(), {})[name] = value

    def delete_tree(self, key: str) -> None:
        prefix = key.lower()
        for k in [k for k in self.keys if k == prefix or k.startswith(prefix + "\\")]:
            del self.keys[k]


@pytest.fixture
def fake_registry():
    return FakeRegistry()
