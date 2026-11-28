import pytest

tk = pytest.importorskip("tkinter")

from claude_aqui import gui_tk, service  # noqa: E402
from claude_aqui.base import ConflictError, Context, Status  # noqa: E402
from claude_aqui.service import AppSnapshot, ManagerRow  # noqa: E402


def _snap(status=Status.DISABLED, claude="C:\\claude.exe", configured=None, message=None):
    return AppSnapshot(
        managers=[ManagerRow("explorer", "Explorador de Arquivos", status, message)],
        terminals=["wt", "cmd"], configured_terminal=configured, auto_terminal="wt",
        terminal_fallback=configured is not None and configured not in ("wt", "cmd"),
        claude_path=claude,
    )


@pytest.fixture
def root():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display")
    r.withdraw()
    yield r
    r.destroy()


def _window(root, tmp_path, snaps):
    state = {"snap": snaps}
    win = gui_tk.MainWindow(root, Context(home=tmp_path), lambda ctx: state["snap"])
    return win, state


def test_mostra_estado_terminal_e_aviso_do_claude(root, tmp_path):
    win, state = _window(root, tmp_path, _snap(claude=None, configured="cmd"))
    assert win.banner.winfo_manager() == "pack"
    assert win.rows["explorer"][2]["text"] == "Desativado"
    assert win.terminal_box.get() == "cmd"
    assert win.terminal_box["values"][0] == "Automático (detectado: wt)"
    state["snap"] = _snap(Status.ENABLED, configured="pwsh")
    win.refresh()
    assert win.banner.winfo_manager() == ""
    assert win.rows["explorer"][0].get() is True
    assert win.terminal_box.current() == 0
    assert "foi desinstalado" in win.terminal_note["text"]


def test_conflito_e_nao_instalado(root, tmp_path):
    win, state = _window(root, tmp_path, _snap(Status.CONFLICT, message="Já existe um item: X"))
    assert "Já existe" in win.rows["explorer"][2]["text"]
    state["snap"] = _snap(Status.NOT_INSTALLED)
    win.refresh()
    assert win.rows["explorer"][1].instate(["disabled"])


def test_interruptor_chama_o_servico_e_mostra_erro(root, tmp_path, monkeypatch):
    win, _ = _window(root, tmp_path, _snap())
    calls = []

    def fake_set(ctx, manager_id, enabled):
        calls.append((manager_id, enabled))
        raise ConflictError("HKCU\\x")

    monkeypatch.setattr(service, "set_manager", fake_set)
    win.rows["explorer"][0].set(True)
    win._on_switch("explorer")
    assert calls == [("explorer", True)]
    assert "Já existe" in win.last_message
    assert win.rows["explorer"][0].get() is False  # voltou ao estado real


def test_escolher_terminal_grava(root, tmp_path, monkeypatch):
    win, _ = _window(root, tmp_path, _snap())
    saved = []
    monkeypatch.setattr(service, "set_terminal", lambda ctx, t: saved.append(t))
    win.terminal_box.current(2)
    win._on_terminal()
    win.terminal_box.current(0)
    win._on_terminal()
    assert saved == ["cmd", None]


def test_remover_tudo_pede_confirmacao(root, tmp_path, monkeypatch):
    win, _ = _window(root, tmp_path, _snap())
    removed = []
    monkeypatch.setattr(service, "remove_all",
                        lambda ctx: removed.append(1) or service.RemoveReport())
    win._on_remove(confirm=lambda *a, **k: False)
    assert removed == []
    win._on_remove(confirm=lambda *a, **k: True)
    assert removed == [1] and "foi removido" in win.last_message
