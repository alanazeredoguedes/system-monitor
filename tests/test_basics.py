import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402


def test_collector_samples():
    from sysmon.metrics import Collector
    c = Collector()
    cur = c.sample(with_procs=True)
    assert 0 <= cur["cpu"] <= 100
    assert cur["ram_total"] > 0
    assert len(c.h["cpu"]) == 60


def test_fmt():
    from sysmon.ui import br, fmt_bytes
    assert br(1.5) == "1,5"
    assert fmt_bytes(1500, True) == "1,5 KB/s"


def test_hotkey_parse():
    pytest.importorskip("PySide6")
    from sysmon.winhotkey import MOD_ALT, MOD_CONTROL, parse_hotkey
    assert parse_hotkey("ctrl+alt+m") == (MOD_CONTROL | MOD_ALT, ord("M"))
    assert parse_hotkey("Ctrl+PageUp") == (MOD_CONTROL, 0x21)
    assert parse_hotkey("ctrl+f9") == (MOD_CONTROL, 0x78)
    with pytest.raises(ValueError):
        parse_hotkey("m")
    with pytest.raises(ValueError):
        parse_hotkey("ctrl+banana")


def test_render_both_modes():
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    from sysmon.metrics import Collector
    from sysmon.ui import MonitorWindow
    app = QApplication.instance() or QApplication([])
    c = Collector()
    c.sample(with_procs=True)
    w = MonitorWindow(c)
    for adv in (False, True):
        w.advanced = adv
        size = w._measure()
        w.setFixedSize(*size)
        img = QImage(w.size(), QImage.Format.Format_ARGB32)
        w.render(img)
        assert not img.isNull()
    assert app is not None


class _FakeUser32:
    """Simula o user32 do Windows: entrega um WM_HOTKEY e depois encerra o laço."""

    def __init__(self, register_ok=True):
        self.register_ok, self.calls, self.unregistered = register_ok, 0, False

    def RegisterHotKey(self, *a):  # noqa: N802
        self.args = a
        return 1 if self.register_ok else 0

    def GetMessageW(self, ref, *a):  # noqa: N802
        self.calls += 1
        if self.calls == 1:
            from sysmon.winhotkey import HOTKEY_ID, WM_HOTKEY
            ref._obj.message, ref._obj.wParam = WM_HOTKEY, HOTKEY_ID
            return 1
        return 0

    def UnregisterHotKey(self, *a):  # noqa: N802
        self.unregistered = True


def _run_thread(fake, spec="ctrl+pageup"):
    from PySide6.QtWidgets import QApplication
    from sysmon.winhotkey import HotkeyThread

    class T(HotkeyThread):
        def _api(self):
            return fake, lambda: 1

    app = QApplication.instance() or QApplication([])
    t, got = T(spec), {"hits": 0, "errors": []}
    t.triggered.connect(lambda: got.__setitem__("hits", got["hits"] + 1))
    t.failed.connect(got["errors"].append)
    t.start()
    t.wait(3000)
    app.processEvents()
    return t, got


def test_hotkey_thread_triggers():
    fake = _FakeUser32()
    t, got = _run_thread(fake)
    assert got["hits"] == 1 and not got["errors"]
    assert fake.args[2] & 0x4000 and fake.args[3] == 0x21  # NOREPEAT + VK_PRIOR
    assert fake.unregistered


def test_hotkey_thread_reports_refusal():
    t, got = _run_thread(_FakeUser32(register_ok=False))
    assert got["hits"] == 0 and len(got["errors"]) == 1


def test_autostart_command_uses_appimage_path(monkeypatch):
    from sysmon import autostart
    monkeypatch.setenv("APPIMAGE", "/home/x/Apps/sysmon-x86_64.AppImage")
    assert autostart._command() == ["/home/x/Apps/sysmon-x86_64.AppImage"]
    monkeypatch.delenv("APPIMAGE")
    assert autostart._command()[-1].endswith("sysmon.py")


def test_collect_does_not_touch_state_until_apply():
    from sysmon.metrics import Collector
    c = Collector()
    snap = c.collect(with_procs=True, force_procs=True)
    assert c.cur == {} and c.procs == []  # collect() só lê; quem publica é apply()
    c.apply(snap)
    assert c.cur["ram_total"] > 0 and len(c.procs) == 3
    assert len(c.h["cpu"]) == 60


@pytest.mark.skipif(sys.platform != "win32", reason="só no Windows")
def test_winprocs_matches_psutil():
    import psutil
    from sysmon.winprocs import WinProcs
    procs = WinProcs().read()
    me = psutil.Process()
    name, cpu_s, rss = procs[me.pid]
    assert name.lower().startswith("python")
    assert abs(rss - me.memory_info().rss) < 20 * 1024 * 1024
    assert cpu_s >= 0 and 0 not in procs


def test_shortcut_labels():
    from sysmon.shortcut import keys_from_gtk, keys_from_spec
    assert keys_from_spec("ctrl+pageup") == ["Ctrl", "Page Up"]
    assert keys_from_spec("Ctrl+Alt+m") == ["Ctrl", "Alt", "M"]
    assert keys_from_spec("win+f9") == ["Win", "F9"]
    assert keys_from_gtk("<Primary>Page_Up") == ["Ctrl", "Page Up"]
    assert keys_from_gtk("<Super>m") == ["Super", "M"]
    assert keys_from_gtk("<Primary><Alt>F5") == ["Ctrl", "Alt", "F5"]
    assert keys_from_gtk("") == []


def test_render_shows_shortcut_only_in_advanced():
    from PySide6.QtWidgets import QApplication
    from sysmon.metrics import Collector
    from sysmon.ui import MonitorWindow
    app = QApplication.instance() or QApplication([])
    c = Collector()
    c.sample()
    w = MonitorWindow(c)
    w.advanced = False
    short_h = w._measure()[1]
    w.advanced = True
    base = w._measure()[1]
    w.set_shortcut(["Ctrl", "Page Up"])  # com ou sem atalho, a altura é a mesma
    assert w._measure()[1] == base > short_h
    assert app is not None


# ------------------------------------------------------------------ uso do Claude Code
@pytest.fixture
def claude_env(tmp_path, monkeypatch):
    """Pastas falsas: config do sysmon e do Claude Code em tmp_path (nunca a do usuário)."""
    from sysmon import claude_usage, paths
    cdir = tmp_path / "claude"
    cdir.mkdir()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(cdir))
    monkeypatch.setattr(paths, "config_file", lambda: str(tmp_path / "sysmon" / "config.json"))
    return claude_usage, cdir


def _login(cdir, uuid, email="a@b.c"):
    import json
    (cdir / ".claude.json").write_text(json.dumps({
        "projects": {}, "oauthAccount": {"ccOnboardingFlags": {"x": 1}, "accountUuid": uuid, "emailAddress": email,
                                         "organizationType": "claude_pro"},
        "cachedArtifactRoster": {"accountUuid": "OUTRA"}}), encoding="utf-8")


def _run_script(cu, payload):
    import json
    import subprocess
    path = cu.install_script()
    cmd = (["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", path]
           if cu.IS_WIN else [sys.executable, path])
    r = subprocess.run(cmd, input=json.dumps(payload), capture_output=True, text=True, timeout=30)
    return r.stdout


def _payload(sid, p5, r5, p7=10, r7=2_000_000_000):
    return {"session_id": sid, "rate_limits": {"five_hour": {"used_percentage": p5, "resets_at": r5},
                                               "seven_day": {"used_percentage": p7, "resets_at": r7}}}


def test_merge_windows_prefers_newest_window_then_highest():
    from sysmon.claude_usage import merge_windows
    now = 1_000_000
    e = [{"five_hour": {"used_percentage": 50, "resets_at": now - 10}, "written_at": 1},  # janela velha
         {"five_hour": {"used_percentage": 12, "resets_at": now + 18000}, "written_at": 5},  # terminal parado
         {"five_hour": {"used_percentage": 30, "resets_at": now + 18010}, "written_at": 3}]  # o atual
    out = merge_windows(e, now)
    assert out["five_hour"]["pct"] == 30 and not out["five_hour"]["expired"]
    assert out["seven_day"] is None
    assert merge_windows(e[:1], now)["five_hour"]["expired"]


def test_enable_preserves_settings_and_respects_other_statusline(claude_env):
    import json
    cu, cdir = claude_env
    (cdir / "settings.json").write_text('{"model": "opus", "theme": "dark"}', encoding="utf-8")
    assert cu.statusline_state() == "off"
    assert cu.enable() == "on"
    data = json.loads((cdir / "settings.json").read_text(encoding="utf-8"))
    assert data["model"] == "opus" and cu.is_ours(data["statusLine"])
    assert (cdir / "settings.json.antes-do-sysmon").exists()
    assert cu.disable() == "off"
    assert json.loads((cdir / "settings.json").read_text(encoding="utf-8")) == {"model": "opus", "theme": "dark"}
    other = {"statusLine": {"type": "command", "command": "meu-script"}}
    (cdir / "settings.json").write_text(json.dumps(other), encoding="utf-8")
    assert cu.enable() == "other" and cu.disable() == "other"
    assert json.loads((cdir / "settings.json").read_text(encoding="utf-8")) == other
    (cdir / "settings.json").write_text("{quebrado", encoding="utf-8")
    assert cu.enable() == "error"


@pytest.mark.parametrize("win_script", [True, False], ids=["powershell", "python"])
def test_statusline_script_and_reader_follow_account(claude_env, monkeypatch, win_script):
    """Roda o script de verdade: o do Windows (PowerShell) e o do Linux (Python, roda em qualquer SO)."""
    cu, cdir = claude_env
    if win_script and sys.platform != "win32":
        pytest.skip("PowerShell só no Windows")
    monkeypatch.setattr(cu, "IS_WIN", win_script)
    monkeypatch.setattr(cu, "SCRIPT_NAME", cu.SCRIPT_BASE + (".ps1" if win_script else ".py"))
    _login(cdir, "conta-A")
    out = _run_script(cu, _payload("s1", 23.5, 2_000_000_000))
    assert "5h 24%" in out or "5h 23%" in out
    assert _run_script(cu, {"session_id": "s2"}) == ""  # sem rate_limits: não grava nada

    reader = cu.ClaudeUsage()
    st = reader.read()
    assert st["account"]["uuid"] == "conta-A" and st["account"]["plan"] == "Pro"
    assert st["five_hour"]["pct"] == 23.5 and st["seven_day"]["pct"] == 10

    # Troca de conta: o terminal velho repete o mesmo número (ex.: mudou o modo de permissão).
    # Não pode virar dado da conta B.
    _login(cdir, "conta-B", "b@b.c")
    _run_script(cu, _payload("s1", 23.5, 2_000_000_000))
    st = reader.read()
    assert st["account"]["uuid"] == "conta-B" and st["five_hour"] is None and st["seven_day"] is None

    # Resposta nova (número novo) já sob a conta B: vale para B
    _run_script(cu, _payload("s3", 5, 2_000_000_000 + 9 * 3600))
    st = reader.read()
    assert st["five_hour"]["pct"] == 5

    # Logout
    import json
    (cdir / ".claude.json").write_text(json.dumps({"oauthAccount": None}), encoding="utf-8")
    assert reader.read()["account"] is None


def test_short_mode_shows_only_checked_tiles():
    from PySide6.QtWidgets import QApplication
    from sysmon.metrics import Collector
    from sysmon.ui import DEFAULT_SHORT, MonitorWindow
    app = QApplication.instance() or QApplication([])
    c = Collector()
    c.sample()
    w = MonitorWindow(c)
    w.cfg.pop("short_tiles", None)
    w.short_tiles = set(DEFAULT_SHORT)
    w.advanced = False
    full = w._measure()[1]
    w.toggle_short_tile("net")
    assert "net" not in w.short_tiles and w._measure()[1] < full
    assert w.cfg["short_tiles"] == ["cpu", "gpu", "ram", "disk"]
    for k in ("cpu", "gpu", "ram", "disk"):
        w.toggle_short_tile(k)
    assert w.short_tiles == {"disk"}  # o último não sai
    w.advanced = True
    assert w._measure()[1] > full  # no avançado aparecem todos
    assert app is not None
