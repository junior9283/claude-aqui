"""Interface gráfica do Windows (tkinter/ttk): os mesmos recursos da versão GTK."""
from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from . import service
from .base import ConflictError, Context, Status

TITLE = "Claude Aqui"
WIN11_HINT = ('No Windows 11 o item aparece em "Mostrar mais opções" '
              "(ou com Shift + botão direito).")
MUTED, WARN = "#666", "#9a5b00"


class MainWindow:
    def __init__(self, root: tk.Tk, ctx: Context, snapshot_fn=service.snapshot):
        self.root = root
        self.ctx = ctx
        self.snapshot_fn = snapshot_fn
        self.last_message: str | None = None
        self._terminals: list[str] = []
        root.title(TITLE)
        root.minsize(460, 0)

        frame = ttk.Frame(root, padding=16)
        frame.pack(fill="both", expand=True)
        self.banner = ttk.Label(frame, foreground=WARN, wraplength=420,
                                text="⚠ " + service.CLAUDE_MISSING)

        snap = snapshot_fn(ctx)
        self.managers = ttk.LabelFrame(frame, text="Gerenciadores de arquivos", padding=10)
        self.managers.pack(fill="x")
        # id -> (variável do interruptor, checkbutton, rótulo de estado)
        self.rows: dict[str, tuple[tk.BooleanVar, ttk.Checkbutton, ttk.Label]] = {}
        for row in snap.managers:
            var = tk.BooleanVar()
            check = ttk.Checkbutton(self.managers, text=row.name, variable=var,
                                    command=lambda i=row.id: self._on_switch(i))
            check.pack(anchor="w")
            sub = ttk.Label(self.managers, foreground=MUTED, wraplength=400)
            sub.pack(anchor="w", padx=(22, 0), pady=(0, 6))
            self.rows[row.id] = (var, check, sub)
        ttk.Label(self.managers, text=WIN11_HINT, foreground=MUTED,
                  wraplength=420).pack(anchor="w")

        terminal = ttk.LabelFrame(frame, text="Terminal", padding=10)
        terminal.pack(fill="x", pady=(12, 0))
        # Só a escolha do usuário dispara <<ComboboxSelected>> (current() não dispara).
        self.terminal_box = ttk.Combobox(terminal, state="readonly")
        self.terminal_box.pack(fill="x")
        self.terminal_box.bind("<<ComboboxSelected>>", self._on_terminal)
        self.terminal_note = ttk.Label(terminal, foreground=WARN, wraplength=420)
        self.terminal_note.pack(anchor="w")

        ttk.Button(frame, text="Remover tudo", command=self._on_remove).pack(pady=(16, 0))
        self.message = ttk.Label(frame, wraplength=420)
        self.message.pack(fill="x", pady=(10, 0))
        self._apply(snap)

    # -- estado ---------------------------------------------------------
    def refresh(self) -> None:
        self._apply(self.snapshot_fn(self.ctx))

    def _apply(self, snap: service.AppSnapshot) -> None:
        if snap.claude_path is None:
            self.banner.pack(before=self.managers, fill="x", pady=(0, 10))
        else:
            self.banner.pack_forget()
        for row in snap.managers:
            var, check, sub = self.rows[row.id]
            sub.configure(text=service.status_text(row))
            var.set(row.status is Status.ENABLED)
            check.state(["disabled"] if row.status is Status.NOT_INSTALLED else ["!disabled"])
        self._terminals = snap.terminals
        labels, selected, note = service.terminal_choices(snap)
        self.terminal_box["values"] = labels
        self.terminal_box.current(selected)
        self.terminal_note.configure(text=note)

    def show(self, message: str) -> None:
        self.last_message = message
        self.message.configure(text=message)

    # -- ações ----------------------------------------------------------
    def _on_switch(self, manager_id: str) -> None:
        try:
            service.set_manager(self.ctx, manager_id, self.rows[manager_id][0].get())
        except (ConflictError, OSError) as e:
            self.show(str(e))
        self.refresh()  # sempre reflete o estado real

    def _on_terminal(self, _event=None) -> None:
        index = self.terminal_box.current()
        service.set_terminal(self.ctx, self._terminals[index - 1] if index > 0 else None)
        self.refresh()

    def _on_remove(self, confirm=messagebox.askyesno) -> None:
        if not confirm(TITLE, "Remover tudo?\n\nIsso remove os itens de menu e a "
                              "configuração criados pelo Claude Aqui.",
                       icon="warning", default="no", parent=self.root):
            return
        report = service.remove_all(self.ctx)
        self.refresh()
        self.show(report.summary())


def _set_icon(root: tk.Tk) -> None:
    # Instalado (PyInstaller), os dados ficam em sys._MEIPASS (a pasta _internal).
    icon = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "claude-aqui.ico"
    if icon.is_file():
        try:
            root.iconbitmap(default=str(icon))
        except tk.TclError:
            pass


def run() -> int:
    try:  # nitidez em telas com escala (sem isso o Windows estica a janela borrada)
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    _set_icon(root)
    MainWindow(root, Context(home=Path.home()))
    root.mainloop()
    return 0
