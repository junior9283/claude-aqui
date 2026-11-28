import pytest

from claude_aqui import winlaunch
from claude_aqui.base import Context
from claude_aqui.config import save_terminal

HOSTILE = "a;b & c %x% 'q' ^!"


def which_from(installed: dict):
    return lambda name: installed.get(name)


@pytest.fixture(autouse=True)
def _sem_dialogo(monkeypatch):
    monkeypatch.setenv("CLAUDE_AQUI_NO_DIALOG", "1")


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    return Context(home=tmp_path)


@pytest.mark.parametrize("arg, expected", [
    ('D:"', "D:\\"),  # raiz: "%V" vira "D:\" e a barra escapa a aspa
    ("D:", "D:\\"),
    ("D:\\", "D:\\"),
    ("  C:\\Users\\a b  ", "C:\\Users\\a b"),
    ("", ""),
])
def test_normalize_dir(arg, expected):
    assert winlaunch.normalize_dir(arg) == expected


def test_find_claude_prefere_o_path(tmp_path):
    which = which_from({"claude.exe": r"C:\bin\claude.exe", "claude.cmd": r"C:\npm\claude.cmd"})
    assert winlaunch.find_claude(env={}, which=which) == r"C:\bin\claude.exe"


def test_find_claude_procura_locais_conhecidos(tmp_path):
    exe = tmp_path / ".local/bin/claude.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    env = {"USERPROFILE": str(tmp_path)}
    assert winlaunch.find_claude(env=env, which=which_from({})) == str(exe)


def test_find_claude_npm(tmp_path):
    cmd = tmp_path / "roaming/npm/claude.cmd"
    cmd.parent.mkdir(parents=True)
    cmd.write_text("")
    env = {"USERPROFILE": str(tmp_path / "vazio"), "APPDATA": str(tmp_path / "roaming")}
    assert winlaunch.find_claude(env=env, which=which_from({})) == str(cmd)


def test_find_claude_ausente(tmp_path):
    assert winlaunch.find_claude(env={"USERPROFILE": str(tmp_path)}, which=which_from({})) is None


def test_list_terminals_na_ordem_de_prioridade():
    which = which_from({"cmd": "cmd.exe", "wt": "wt.exe", "powershell": "ps.exe"})
    assert winlaunch.list_terminals(which) == ["wt", "powershell", "cmd"]


def test_resolve_terminal_respeita_a_escolha_e_o_auto(ctx):
    which = which_from({"wt": "wt.exe", "cmd": "cmd.exe"})
    assert winlaunch.resolve_terminal(ctx, which=which) == "wt"
    save_terminal(ctx, "cmd")
    assert winlaunch.resolve_terminal(ctx, which=which) == "cmd"
    assert winlaunch.resolve_terminal(ctx, auto=True, which=which) == "wt"


@pytest.mark.parametrize("configured", ["pwsh", "xterm"])
def test_resolve_terminal_cai_no_automatico(ctx, capsys, configured):
    save_terminal(ctx, configured)
    assert winlaunch.resolve_terminal(ctx, which=which_from({"cmd": "cmd.exe"})) == "cmd"
    assert "usando o automático" in capsys.readouterr().err


def test_resolve_terminal_sem_nenhum(ctx):
    assert winlaunch.resolve_terminal(ctx, which=which_from({})) is None


def test_comando_do_wt_usa_cwd_e_escapa_ponto_e_virgula():
    argv, flags = winlaunch.terminal_command("wt", "W", r"C:\a;b\claude.exe")
    assert argv == ["W", "-d", ".", "--title", "Claude Aqui", r"C:\a\;b\claude.exe"]
    assert flags == 0


@pytest.mark.parametrize("term", ["pwsh", "powershell"])
def test_comando_do_powershell_cita_o_caminho(term):
    argv, flags = winlaunch.terminal_command(term, term, r"C:\it's\claude.exe")
    assert argv == [term, "-NoLogo", "-NoExit", "-Command", r"& 'C:\it''s\claude.exe'"]
    assert flags == winlaunch.CREATE_NEW_CONSOLE


def test_comando_do_cmd_roda_o_claude_direto():
    assert winlaunch.terminal_command("cmd", "cmd.exe", "C:\\claude.exe") == (
        ["C:\\claude.exe"], winlaunch.CREATE_NEW_CONSOLE)


@pytest.fixture
def ambiente(tmp_path, ctx, monkeypatch):
    claude = tmp_path / "claude.exe"
    claude.write_bytes(b"")
    which = which_from({"wt": "wt.exe", "claude.exe": str(claude)})
    calls = []

    def popen(argv, **kwargs):
        calls.append((argv, kwargs))

    return which, popen, calls


def test_abre_na_pasta_hostil_sem_ela_no_argv(tmp_path, ctx, ambiente):
    which, popen, calls = ambiente
    folder = tmp_path / HOSTILE
    folder.mkdir()
    assert winlaunch.open_here(str(folder), ctx, popen=popen, which=which) == 0
    (argv, kwargs), = calls
    assert kwargs["cwd"] == str(folder)
    assert not any(HOSTILE in a for a in argv)


def test_raiz_de_unidade_com_aspa_escapada(tmp_path, ctx, ambiente):
    which, popen, calls = ambiente
    drive = tmp_path.anchor.rstrip("\\/")  # "C:" no Windows, "" no Linux
    if not drive:
        pytest.skip("só há letra de unidade no Windows")
    assert winlaunch.open_here(drive + '"', ctx, popen=popen, which=which) == 0
    assert calls[0][1]["cwd"] == drive + "\\"


def test_nao_pasta_avisa_e_nao_abre(tmp_path, ctx, ambiente, capsys):
    which, popen, calls = ambiente
    arquivo = tmp_path / "arquivo.txt"
    arquivo.write_text("")
    assert winlaunch.open_here(str(arquivo), ctx, popen=popen, which=which) == 1
    assert calls == [] and "Selecione uma pasta." in capsys.readouterr().err


def test_sem_claude_avisa(tmp_path, ctx, monkeypatch, capsys):
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    rc = winlaunch.open_here(str(tmp_path), ctx, popen=lambda *a, **k: None,
                             which=which_from({"wt": "wt.exe"}))
    assert rc == 1 and "não foi encontrado" in capsys.readouterr().err


def test_sem_terminal_avisa(tmp_path, ctx, capsys):
    assert winlaunch.open_here(str(tmp_path), ctx, which=which_from({})) == 1
    assert "Nenhum terminal" in capsys.readouterr().err


def test_falha_ao_abrir_o_terminal_avisa(tmp_path, ctx, ambiente, capsys):
    which, _popen, _calls = ambiente

    def broken(*a, **k):
        raise OSError("acesso negado")

    assert winlaunch.open_here(str(tmp_path), ctx, popen=broken, which=which) == 1
    assert "não pôde ser aberto" in capsys.readouterr().err


def test_opcao_desconhecida(capsys):
    assert winlaunch.main(["--xyz"]) == 1
    assert "Opção desconhecida" in capsys.readouterr().err
