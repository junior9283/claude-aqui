"""Explorador de Arquivos do Windows: verbos de shell em HKCU\\Software\\Classes.

São três verbos: na pasta, no fundo de uma pasta aberta e na raiz de uma unidade.
No Windows 11 o item aparece em "Mostrar mais opções" (ou Shift+clique direito):
o menu novo só aceita extensões COM empacotadas e assinadas.
"""
from __future__ import annotations

from functools import cached_property
from pathlib import Path

from ..base import MARKER, FileManager
from ._desktop import ACTION_NAME

VERB = "ClaudeAqui"
KEYS = (
    rf"Directory\shell\{VERB}",
    rf"Directory\Background\shell\{VERB}",
    rf"Drive\shell\{VERB}",
)
MARKER_VALUE = "ClaudeAqui"


def command_line(launcher: str) -> str:
    # %V é a pasta clicada (ou a aberta, no fundo). O lançador trata o `"D:\"` da raiz.
    return f'"{launcher}" "%V"'


class ExplorerManager(FileManager):
    id = "explorer"
    name = "Explorador de Arquivos"
    binaries = ("explorer",)

    @cached_property
    def registry(self):
        if self.ctx.registry is not None:  # injetado (testes)
            return self.ctx.registry
        from ..winregistry import WinRegistry

        return WinRegistry()

    def entries(self) -> list[Path]:
        return []  # não há arquivos: tudo fica no registro

    def render(self, entry: Path) -> tuple[str, int]:
        raise NotImplementedError

    def _ours(self, key: str) -> bool:
        return self.registry.get(key, MARKER_VALUE) == MARKER

    def conflict_detail(self) -> str | None:
        reg = self.registry
        found = next((k for k in KEYS if reg.exists(k) and not self._ours(k)), None)
        return None if found is None else reg.display(found)

    def is_enabled(self) -> bool:
        return all(self._ours(k) for k in KEYS)

    def enable(self) -> None:
        self.check_conflict()
        reg, launcher = self.registry, self.ctx.launcher
        for key in KEYS:
            reg.set(key, "", ACTION_NAME)
            reg.set(key, "Icon", f'"{launcher}",0')
            reg.set(key, "MultiSelectModel", "Single")  # some com várias pastas selecionadas
            reg.set(key, MARKER_VALUE, MARKER)
            reg.set(rf"{key}\command", "", command_line(launcher))

    def disable(self) -> None:
        for key in KEYS:
            if self._ours(key):
                self.registry.delete_tree(key)
