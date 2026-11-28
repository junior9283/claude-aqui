"""Núcleo: contexto, gerenciador de arquivos base e stub do menu."""
from __future__ import annotations

import enum
import os
import shutil
import sys
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

MARKER = "claude-aqui-managed"
DEFAULT_LAUNCHER = "/usr/bin/claude-aqui-launch"
IS_WINDOWS = sys.platform == "win32"


def _default_launcher() -> str:
    """No Windows o lançador é o executável instalado ao lado deste programa."""
    if IS_WINDOWS:
        return str(Path(sys.executable).with_name("claude-aqui-launch.exe"))
    return DEFAULT_LAUNCHER


class Status(enum.Enum):
    NOT_INSTALLED = "not_installed"
    DISABLED = "disabled"
    ENABLED = "enabled"
    CONFLICT = "conflict"


class ConflictError(Exception):
    """Um arquivo que não é nosso já ocupa o lugar de um entry."""

    def __init__(self, path: Path | str):
        super().__init__(f"Já existe um item que não é do Claude Aqui: {path}")
        self.path = path


def atomic_write(path: Path, content: str, mode: int) -> None:
    """Grava via arquivo temporário no mesmo diretório + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def is_managed(path: Path) -> bool:
    try:
        return MARKER in path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def _sh_quote(value: str) -> str:
    return "'" + value.replace("'", "'\\''") + "'"


@dataclass
class Context:
    home: Path
    launcher: str = os.environ.get("CLAUDE_AQUI_LAUNCHER") or _default_launcher()
    registry: object = None  # só Windows: backend do registro (None = HKCU real)

    def _base_dir(self, xdg: str, linux: str, win_var: str, win: str) -> Path:
        default = (os.environ.get(win_var) or self.home / win) if IS_WINDOWS else self.home / linux
        return Path(os.environ.get(xdg) or default)

    @property
    def data_dir(self) -> Path:
        return self._base_dir("XDG_DATA_HOME", ".local/share", "LOCALAPPDATA", "AppData/Local")

    @property
    def config_dir(self) -> Path:
        return self._base_dir("XDG_CONFIG_HOME", ".config", "APPDATA", "AppData/Roaming")

    @property
    def stub_path(self) -> Path:
        return self.data_dir / "claude-aqui" / "menu-stub"

    def ensure_stub(self) -> Path:
        """Cria/atualiza o stub que os itens de menu chamam."""
        launcher = _sh_quote(self.launcher)
        text = (
            "#!/bin/sh\n"
            f"# {MARKER}\n"
            f"if [ ! -x {launcher} ]; then\n"
            '    notify-send "Claude Aqui" '
            '"O Claude Aqui foi desinstalado; remova este item do menu."\n'
            "    exit 1\n"
            "fi\n"
            f'exec {launcher} "$@"\n'
        )
        atomic_write(self.stub_path, text, 0o755)
        return self.stub_path


class FileManager(ABC):
    id: str
    name: str
    binaries: tuple[str, ...]

    def __init__(self, ctx: Context):
        self.ctx = ctx

    def is_installed(self) -> bool:
        return any(shutil.which(b) for b in self.binaries)

    @abstractmethod
    def entries(self) -> list[Path]:
        """Arquivos que o app cria para este gerenciador."""

    @abstractmethod
    def render(self, entry: Path) -> tuple[str, int]:
        """Conteúdo e modo do entry (deve conter MARKER)."""

    def preserved(self) -> list[Path]:
        """Arquivos do usuário que o disable mantém de propósito (ex.: backups)."""
        return []

    def conflict_detail(self) -> Path | str | None:
        """Onde está o item alheio que impede ativar (None se não houver)."""
        return next((e for e in self.entries() if e.exists() and not is_managed(e)), None)

    def is_enabled(self) -> bool:
        """Todos os itens existem (a ausência de conflito já foi verificada)."""
        entries = self.entries()
        return bool(entries) and all(e.exists() for e in entries)

    def status(self) -> Status:
        if not self.is_installed():
            return Status.NOT_INSTALLED
        if self.conflict_detail() is not None:
            return Status.CONFLICT
        return Status.ENABLED if self.is_enabled() else Status.DISABLED

    def check_conflict(self) -> None:
        conflict = self.conflict_detail()
        if conflict is not None:
            raise ConflictError(conflict)

    def enable(self) -> None:
        self.check_conflict()
        self.ctx.ensure_stub()
        for entry in self.entries():
            content, mode = self.render(entry)
            atomic_write(entry, content, mode)

    def disable(self) -> None:
        for entry in self.entries():
            if entry.is_file() and is_managed(entry):
                entry.unlink()
