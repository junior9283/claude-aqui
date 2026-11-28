"""Lançador do Windows (claude-aqui-launch.exe): abre o Claude Code numa pasta.

    claude-aqui-launch PASTA              abre o terminal na pasta rodando o `claude`
    claude-aqui-launch --find-claude      imprime o caminho do `claude`
    claude-aqui-launch --list-terminals   ids dos terminais instalados
    claude-aqui-launch --resolve-terminal [--auto]   id do terminal efetivo

Segurança: a pasta nunca entra numa linha de comando (cmd, PowerShell ou o `wt`, que
trata `;` como separador): ela vai só como diretório de trabalho do processo.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .base import IS_WINDOWS, Context
from .config import load_terminal

TITLE = "Claude Aqui"
# Ordem = prioridade do modo automático.
TERMINALS = ("wt", "pwsh", "powershell", "cmd")
NOT_FOUND = ("O Claude Code não foi encontrado. Instale-o "
             "(https://claude.com/claude-code) e tente de novo.")
CREATE_NEW_CONSOLE = 0x10


def _say(text: str, stream=None) -> None:
    stream = stream or sys.stdout
    if stream is not None:  # num executável sem console, stdout/stderr são None
        print(text, file=stream)


def fail(message: str) -> int:
    """Mostra o erro numa caixa de diálogo (o lançador não tem console)."""
    _say(message, sys.stderr)
    if IS_WINDOWS and not os.environ.get("CLAUDE_AQUI_NO_DIALOG"):
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, TITLE, 0x10)  # MB_ICONERROR
    return 1


def find_claude(env=None, which=shutil.which) -> str | None:
    """`claude` no PATH ou nos locais de instalação conhecidos (o PATH do Explorer
    pode ser anterior à instalação do Claude Code)."""
    env = os.environ if env is None else env
    for name in ("claude.exe", "claude.cmd"):
        found = which(name)
        if found:
            return found
    home = Path(env.get("USERPROFILE") or Path.home())
    appdata = Path(env.get("APPDATA") or home / "AppData/Roaming")
    local = Path(env.get("LOCALAPPDATA") or home / "AppData/Local")
    candidates = (
        home / ".local/bin/claude.exe",
        home / ".claude/local/claude.exe",
        appdata / "npm/claude.cmd",
        home / ".bun/bin/claude.exe",
        local / "Volta/bin/claude.exe",
        local / "Microsoft/WinGet/Links/claude.exe",
    )
    return next((str(c) for c in candidates if c.is_file()), None)


def list_terminals(which=shutil.which) -> list[str]:
    return [t for t in TERMINALS if which(t)]


def resolve_terminal(ctx: Context, auto: bool = False, which=shutil.which) -> str | None:
    """Terminal efetivo; com auto=True ignora o terminal escolhido na configuração."""
    configured = None if auto else load_terminal(ctx)
    if configured and configured != "auto":
        if configured in TERMINALS and which(configured):
            return configured
        why = "não está instalado" if configured in TERMINALS else "não é compatível"
        _say(f"Aviso: o terminal configurado ({configured}) {why}; usando o automático.",
             sys.stderr)
    return next((t for t in TERMINALS if which(t)), None)  # para no primeiro achado


def normalize_dir(arg: str) -> str:
    """Pasta recebida do Explorer. Na raiz, `"%V"` vira `"D:\\"` e a barra escapa a
    aspa final: o argumento chega como `D:"`."""
    path = arg.strip().rstrip('"').strip()
    if re.fullmatch(r"[A-Za-z]:", path):
        path += "\\"
    return path


def _ps_quote(value: str) -> str:
    # Em aspas simples do PowerShell nada é interpretado; ' (e as aspas tipográficas,
    # que o PowerShell também aceita) são dobradas.
    return "'" + re.sub(r"(['\u2018\u2019\u201a\u201b])", r"\1\1", value) + "'"


def terminal_command(term: str, exe: str, claude: str) -> tuple[list[str], int]:
    """(argv, creationflags) para abrir `claude` no terminal `exe`; a pasta vai pelo cwd."""
    if term == "wt":
        # `-d .` usa o cwd herdado; no argv do wt, `;` separa comandos e `\;` é literal.
        return [exe, "-d", ".", "--title", TITLE, claude.replace(";", r"\;")], 0
    if term in ("pwsh", "powershell"):
        return [exe, "-NoLogo", "-NoExit", "-Command", "& " + _ps_quote(claude)], CREATE_NEW_CONSOLE
    return [claude], CREATE_NEW_CONSOLE  # cmd: console novo rodando o claude direto


def open_here(arg: str, ctx: Context, popen=subprocess.Popen, which=shutil.which) -> int:
    folder = normalize_dir(arg) or os.getcwd()
    if not os.path.isdir(folder):
        return fail("Selecione uma pasta.")
    term = resolve_terminal(ctx, which=which)
    if term is None:
        return fail("Nenhum terminal compatível foi encontrado (Windows Terminal, "
                    "PowerShell ou Prompt de Comando).")
    claude = find_claude(which=which)
    if claude is None:
        return fail(NOT_FOUND)
    argv, flags = terminal_command(term, which(term) or term, claude)
    try:
        popen(argv, cwd=folder, creationflags=flags, close_fds=True)
    except OSError as exc:
        return fail(f"O terminal ({term}) não pôde ser aberto: {exc}")
    return 0


def _emit(value: str | None) -> int:
    if value:
        _say(value)
    return 0 if value else 1


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    ctx = Context(home=Path.home())
    first = args[0] if args else ""
    if first == "--find-claude":
        return _emit(find_claude())
    if first == "--list-terminals":
        for t in list_terminals():
            _say(t)
        return 0
    if first == "--resolve-terminal":
        return _emit(resolve_terminal(ctx, auto=args[1:2] == ["--auto"]))
    if first.startswith("-"):
        return fail(f"Opção desconhecida: {first}")
    return open_here(first, ctx)
