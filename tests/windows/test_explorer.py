import sys
import uuid
from pathlib import Path

import pytest

from claude_aqui.base import MARKER, ConflictError, Context, Status
from claude_aqui.managers.explorer import KEYS, ExplorerManager

LAUNCHER = r"C:\Program Files\Claude Aqui\claude-aqui-launch.exe"


@pytest.fixture
def manager(tmp_path, monkeypatch, fake_registry):
    monkeypatch.setattr(ExplorerManager, "is_installed", lambda self: True)
    ctx = Context(home=tmp_path, launcher=LAUNCHER, registry=fake_registry)
    return ExplorerManager(ctx)


def test_enable_cria_os_tres_verbos_com_marca_e_comando(manager):
    assert manager.status() is Status.DISABLED
    manager.enable()
    reg = manager.registry
    for key in KEYS:
        assert reg.get(key, "") == "Abrir Claude Code aqui"
        assert reg.get(key, "ClaudeAqui") == MARKER
        assert reg.get(key, "Icon") == f'"{LAUNCHER}",0'
        assert reg.get(key + r"\command", "") == f'"{LAUNCHER}" "%V"'
    assert manager.status() is Status.ENABLED


def test_enable_e_idempotente_e_disable_remove_tudo(manager):
    manager.enable()
    manager.enable()
    manager.disable()
    assert not any(manager.registry.exists(k) for k in KEYS)
    assert manager.status() is Status.DISABLED


def test_chave_alheia_e_conflito_e_nunca_e_apagada(manager):
    reg = manager.registry
    reg.set(KEYS[1], "", "Outro programa")
    assert manager.status() is Status.CONFLICT
    assert manager.conflict_detail() == reg.display(KEYS[1])
    with pytest.raises(ConflictError):
        manager.enable()
    assert not reg.exists(KEYS[0])  # nada foi gravado pela metade
    manager.disable()
    assert reg.get(KEYS[1], "") == "Outro programa"


def test_ativacao_parcial_conta_como_desativado(manager):
    manager.enable()
    manager.registry.delete_tree(KEYS[2])
    assert manager.status() is Status.DISABLED


def test_nao_instalado(tmp_path, fake_registry):
    ctx = Context(home=tmp_path, registry=fake_registry)
    m = ExplorerManager(ctx)
    m.is_installed = lambda: False
    assert m.status() is Status.NOT_INSTALLED


@pytest.mark.skipif(sys.platform != "win32", reason="registro real só no Windows")
def test_registro_real_em_raiz_de_teste(tmp_path, monkeypatch):
    """Usa uma raiz própria em HKCU: nunca toca no Software\\Classes de verdade."""
    from claude_aqui.winregistry import WinRegistry

    root = rf"Software\ClaudeAquiTest-{uuid.uuid4().hex}\Classes"
    reg = WinRegistry(root)
    monkeypatch.setattr(ExplorerManager, "is_installed", lambda self: True)
    m = ExplorerManager(Context(home=Path(tmp_path), launcher=LAUNCHER, registry=reg))
    try:
        m.enable()
        assert m.status() is Status.ENABLED
        assert reg.get(KEYS[0] + r"\command", "") == f'"{LAUNCHER}" "%V"'
        m.disable()
        assert not any(reg.exists(k) for k in KEYS)
    finally:
        WinRegistry("Software").delete_tree(root.split("\\")[1])
    assert not WinRegistry("Software").exists(root.split("\\")[1])
