"""Uso do plano do Claude Code (janela de 5 h e semanal), sem gastar tokens.

Como funciona:

- O Claude Code roda o comando de `statusLine` a cada resposta e manda um JSON pelo stdin, que traz
  `rate_limits` (% usada e horário de reinício de cada janela). Instalamos um script pequeno como
  statusLine: ele grava um arquivo por sessão em `<pasta do sysmon>/claude-usage/<session_id>.json`.
  Um arquivo por sessão: vários terminais abertos não disputam o mesmo arquivo.
- O monitor lê esses arquivos (fora da thread da interface) e, para cada janela, fica com o dado mais
  novo: o maior `resets_at` (janela mais recente) e, dentro dela, a maior % (o uso só sobe dentro de
  uma janela). Assim um terminal parado, com número velho, nunca sobrescreve o número atual.
- A conta logada vem de `~/.claude.json` (`oauthAccount`). Cada arquivo de sessão carrega a conta de
  quando o dado chegou; o monitor só mostra arquivos da conta logada agora.

Nunca lê nem grava tokens (`.credentials.json`).
"""

import json
import os
import re
import sys
import time

from . import paths

IS_WIN = sys.platform == "win32"
SCRIPT_BASE = "sysmon-claude-statusline"
SCRIPT_NAME = SCRIPT_BASE + (".ps1" if IS_WIN else ".py")
KEEP_DAYS = 8  # arquivos de sessão mais velhos que isso são apagados
SAME_WINDOW = 3600  # resets_at a menos de 1 h um do outro = mesma janela (janelas novas distam >= 5 h)

PLANS = {"claude_pro": "Pro", "claude_max": "Max", "claude_team": "Team", "claude_enterprise": "Enterprise",
         "claude_ultra": "Ultra"}

# Expressão usada pelos scripts para achar a conta sem carregar o JSON inteiro (aceita um nível de
# objeto aninhado dentro de oauthAccount; o arquivo tem outro "accountUuid" mais adiante).
ACCOUNT_RE = r'"oauthAccount"\s*:\s*\{(?:[^{}]|\{[^{}]*\})*?"accountUuid"\s*:\s*"([^"]+)"'


# ------------------------------------------------------------------ caminhos
def claude_dir():
    """Pasta de configuração do Claude Code (settings.json fica aqui)."""
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def claude_json():
    """Arquivo com a conta logada: $CLAUDE_CONFIG_DIR/.claude.json ou ~/.claude.json."""
    d = os.environ.get("CLAUDE_CONFIG_DIR")
    return os.path.join(d, ".claude.json") if d else os.path.join(os.path.expanduser("~"), ".claude.json")


def settings_file():
    return os.path.join(claude_dir(), "settings.json")


def data_dir():
    return os.path.dirname(paths.config_file())


def sessions_dir():
    return os.path.join(data_dir(), "claude-usage")


def script_path():
    return os.path.join(data_dir(), SCRIPT_NAME)


def statusline_command():
    p = script_path().replace("\\", "/")
    if IS_WIN:
        return f'powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{p}"'
    return f'python3 "{p}"'


# ------------------------------------------------------------------ scripts do statusLine
# Os dois fazem a mesma coisa: rápidos, silenciosos em caso de erro, escrita atômica.
# Se o dado (as % e os reinícios) é igual ao gravado mas a conta mudou, é o Claude Code repetindo o
# número antigo (ex.: troca de modo de permissão num terminal velho): não troca a conta desse dado.
PS_SCRIPT = r"""# Gerado pelo Monitor do Sistema (sysmon). statusLine do Claude Code: grava o uso do plano.
$ErrorActionPreference = 'SilentlyContinue'
try {
    [Console]::InputEncoding = [Text.Encoding]::UTF8
    $d = [Console]::In.ReadToEnd() | ConvertFrom-Json
    $rl = $d.rate_limits
    $win = [ordered]@{}
    foreach ($k in 'five_hour', 'seven_day') {
        $w = $rl.$k
        if ($w -and $w.used_percentage -ne $null -and $w.resets_at -ne $null) {
            $win[$k] = [ordered]@{ used_percentage = [double]$w.used_percentage; resets_at = [long]$w.resets_at }
        }
    }
    if ($win.Count -eq 0) { exit 0 }

    $cfg = if ($env:CLAUDE_CONFIG_DIR) { Join-Path $env:CLAUDE_CONFIG_DIR '.claude.json' } else { Join-Path $env:USERPROFILE '.claude.json' }
    $acct = $null
    $m = [regex]::Match([IO.File]::ReadAllText($cfg), '__ACCOUNT_RE__')
    if ($m.Success) { $acct = $m.Groups[1].Value }

    $sid = ([string]$d.session_id) -replace '[^A-Za-z0-9_-]', ''
    if (-not $sid) { $sid = 'sem-sessao' }
    $dir = Join-Path $PSScriptRoot 'claude-usage'
    [void][IO.Directory]::CreateDirectory($dir)
    $file = Join-Path $dir "$sid.json"
    $key = ($win.Keys | ForEach-Object { "$_=$($win[$_].used_percentage)@$($win[$_].resets_at)" }) -join ';'

    $write = $true
    if (Test-Path $file) {
        $old = [IO.File]::ReadAllText($file) | ConvertFrom-Json
        if ($old -and $old.key -eq $key -and $old.account -ne $acct) { $write = $false }
    }
    if ($write) {
        $out = [ordered]@{ account = $acct; session = $sid; key = $key;
                           written_at = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() }
        foreach ($k in $win.Keys) { $out[$k] = $win[$k] }
        $tmp = "$file.$PID.tmp"
        [IO.File]::WriteAllText($tmp, ($out | ConvertTo-Json -Compress -Depth 4), (New-Object Text.UTF8Encoding $false))
        Move-Item -LiteralPath $tmp -Destination $file -Force
        if (Test-Path $tmp) { Remove-Item -LiteralPath $tmp -Force }
    }

    $parts = @()
    if ($win.Contains('five_hour')) { $parts += ('5h {0:0}%' -f $win['five_hour'].used_percentage) }
    if ($win.Contains('seven_day')) { $parts += ('7d {0:0}%' -f $win['seven_day'].used_percentage) }
    [Console]::Out.Write('Claude ' + ($parts -join ' | '))
} catch { }
""".replace("__ACCOUNT_RE__", ACCOUNT_RE.replace("'", "''"))

PY_SCRIPT = r'''#!/usr/bin/env python3
# Gerado pelo Monitor do Sistema (sysmon). statusLine do Claude Code: grava o uso do plano.
import json, os, re, sys, time

ACCOUNT_RE = __ACCOUNT_RE__


def main():
    d = json.load(sys.stdin)
    rl = d.get("rate_limits") or {}
    win = {}
    for k in ("five_hour", "seven_day"):
        w = rl.get(k) or {}
        if w.get("used_percentage") is not None and w.get("resets_at") is not None:
            win[k] = {"used_percentage": float(w["used_percentage"]), "resets_at": int(w["resets_at"])}
    if not win:
        return

    cdir = os.environ.get("CLAUDE_CONFIG_DIR")
    cfg = os.path.join(cdir, ".claude.json") if cdir else os.path.expanduser("~/.claude.json")
    acct = None
    try:
        with open(cfg, encoding="utf-8") as f:
            m = re.search(ACCOUNT_RE, f.read())
        acct = m.group(1) if m else None
    except OSError:
        pass

    sid = re.sub(r"[^A-Za-z0-9_-]", "", str(d.get("session_id") or "")) or "sem-sessao"
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "claude-usage")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, sid + ".json")
    key = ";".join(f"{k}={v['used_percentage']}@{v['resets_at']}" for k, v in win.items())

    write = True
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
        if old.get("key") == key and old.get("account") != acct:
            write = False
    except (OSError, ValueError):
        pass
    if write:
        out = {"account": acct, "session": sid, "key": key, "written_at": int(time.time()), **win}
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f)
        os.replace(tmp, path)

    parts = []
    if "five_hour" in win:
        parts.append(f"5h {win['five_hour']['used_percentage']:.0f}%")
    if "seven_day" in win:
        parts.append(f"7d {win['seven_day']['used_percentage']:.0f}%")
    sys.stdout.write("Claude " + " | ".join(parts))


try:
    main()
except Exception:
    pass
'''.replace("__ACCOUNT_RE__", repr(ACCOUNT_RE))


def script_source():
    return PS_SCRIPT if IS_WIN else PY_SCRIPT


def install_script():
    """Grava (ou atualiza) o script do statusLine na pasta do sysmon."""
    src = script_source()
    path = script_path()
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == src:
                return path
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # PowerShell 5.1 lê .ps1 sem BOM como ANSI; o script é só ASCII, então tanto faz
    _atomic_write(path, src)
    return path


# ------------------------------------------------------------------ settings.json do Claude Code
def _read_settings():
    """Devolve o dict do settings.json ({} se não existe). Levanta ValueError se está inválido."""
    try:
        with open(settings_file(), encoding="utf-8") as f:
            raw = f.read()
    except FileNotFoundError:
        return {}
    data = json.loads(raw) if raw.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("settings.json não é um objeto")
    return data


def is_ours(statusline):
    return isinstance(statusline, dict) and SCRIPT_BASE in str(statusline.get("command", ""))


def statusline_state():
    """'on' (o nosso), 'off' (nenhum), 'other' (o usuário já tem outro) ou 'error' (arquivo inválido)."""
    try:
        sl = _read_settings().get("statusLine")
    except (OSError, ValueError):
        return "error"
    if not sl:
        return "off"
    return "on" if is_ours(sl) else "other"


def enable():
    """Instala o script e liga o statusLine. Preserva o resto do settings.json e nunca sobrescreve
    um statusLine que não seja nosso. Retorna o novo estado ('on', 'other' ou 'error')."""
    try:
        data = _read_settings()
    except (OSError, ValueError):
        return "error"
    sl = data.get("statusLine")
    if sl and not is_ours(sl):
        return "other"
    install_script()
    data["statusLine"] = {"type": "command", "command": statusline_command(), "padding": 0}
    path = settings_file()
    if os.path.exists(path):
        backup = path + ".antes-do-sysmon"
        if not os.path.exists(backup):
            with open(path, "rb") as src, open(backup, "wb") as dst:
                dst.write(src.read())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _atomic_write(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return "on"


def disable():
    """Remove o statusLine se for o nosso. Retorna o novo estado."""
    try:
        data = _read_settings()
    except (OSError, ValueError):
        return "error"
    if not is_ours(data.get("statusLine")):
        return statusline_state()
    del data["statusLine"]
    _atomic_write(settings_file(), json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return "off"


def _atomic_write(path, text):
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


# ------------------------------------------------------------------ leitura (thread de coleta)
def merge_windows(entries, now):
    """entries: dicts dos arquivos de sessão (já filtrados pela conta). Para cada janela devolve
    {pct, resets_at, written_at, expired} ou None."""
    out = {}
    for k in ("five_hour", "seven_day"):
        cands = []
        for e in entries:
            w = e.get(k)
            if isinstance(w, dict):
                try:
                    cands.append((float(w["used_percentage"]), int(w["resets_at"]), int(e.get("written_at", 0))))
                except (KeyError, TypeError, ValueError):
                    pass
        if not cands:
            out[k] = None
            continue
        newest = max(r for _, r, _ in cands)
        same = [c for c in cands if c[1] >= newest - SAME_WINDOW]
        pct, resets, written = max(same, key=lambda c: (c[0], c[2]))
        out[k] = {"pct": max(0.0, min(pct, 100.0)), "resets_at": resets, "written_at": written,
                  "expired": resets <= now}
    return out


class ClaudeUsage:
    """Lê a conta logada e os arquivos de sessão. Barato: só relê o que mudou (mtime)."""

    def __init__(self):
        self._acct_mtime = None
        self._acct = None
        self._settings_mtime = None
        self._sl_state = "off"
        self._files = {}  # caminho -> (mtime, dados)
        self._cleaned_at = 0.0

    def _account(self):
        path = claude_json()
        try:
            mt = os.stat(path).st_mtime_ns
        except OSError:
            self._acct_mtime, self._acct = None, None
            return None
        if mt != self._acct_mtime:
            self._acct_mtime = mt
            try:
                with open(path, encoding="utf-8") as f:
                    o = json.load(f).get("oauthAccount") or None
            except (OSError, ValueError):
                return self._acct  # meio gravado: mantém o último bom e tenta de novo na próxima
            self._acct = None if not o or not o.get("accountUuid") else {
                "uuid": o["accountUuid"],
                "email": o.get("emailAddress") or "",
                "plan": PLANS.get(o.get("organizationType") or "", ""),
                "org": o.get("organizationName") or "",
            }
        return self._acct

    def _statusline(self):
        try:
            mt = os.stat(settings_file()).st_mtime_ns
        except OSError:
            mt = None
        if mt != self._settings_mtime:
            self._settings_mtime = mt
            self._sl_state = statusline_state() if mt is not None else "off"
        return self._sl_state

    def _sessions(self, now):
        folder = sessions_dir()
        try:
            names = [n for n in os.listdir(folder) if n.endswith(".json")]
        except OSError:
            self._files = {}
            return []
        clean = now - self._cleaned_at > 3600
        if clean:
            self._cleaned_at = now
        seen, out = set(), []
        for n in names:
            path = os.path.join(folder, n)
            try:
                mt = os.stat(path).st_mtime_ns
            except OSError:
                continue
            seen.add(path)
            cached = self._files.get(path)
            if cached and cached[0] == mt:
                data = cached[1]
            else:
                try:
                    with open(path, encoding="utf-8") as f:
                        data = json.load(f)
                except (OSError, ValueError):
                    continue  # meio gravado ou corrompido: ignora nesta rodada
                if not isinstance(data, dict):
                    continue
                self._files[path] = (mt, data)
            if clean and now - float(data.get("written_at") or 0) > KEEP_DAYS * 86400:
                try:
                    os.remove(path)
                except OSError:
                    pass
                continue
            out.append(data)
        for gone in set(self._files) - seen:
            del self._files[gone]
        return out

    def read(self, now=None):
        """Estado para a interface (dict). Nunca levanta exceção."""
        now = time.time() if now is None else now
        try:
            installed = os.path.isdir(claude_dir()) or os.path.exists(claude_json())
            if not installed:
                return {"installed": False}
            st = {"installed": True, "statusline": self._statusline(), "account": self._account(),
                  "five_hour": None, "seven_day": None, "updated": None}
            acct = st["account"]
            if acct:
                mine = [e for e in self._sessions(now) if e.get("account") == acct["uuid"]]
                st.update(merge_windows(mine, now))
                times = [int(e.get("written_at") or 0) for e in mine]
                st["updated"] = max(times) if times else None
            return st
        except Exception as e:  # noqa: BLE001 - o card do Claude nunca pode derrubar a coleta
            from .log import log
            log(f"claude_usage: {e!r}")
            return {"installed": False}
