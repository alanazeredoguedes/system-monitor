"""Descobre o atalho de mostrar/esconder para exibi-lo no card (só informativo; não altera nada).

Windows: vem do próprio app (ex.: "ctrl+pageup"). Linux/GNOME: lido da configuração de atalhos
personalizados (gsettings), onde o install-linux.sh registra o comando `sysmon --toggle`.
"""

import re
import subprocess

_NICE = {"ctrl": "Ctrl", "control": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win", "super": "Win",
         "pageup": "Page Up", "pgup": "Page Up", "page_up": "Page Up", "prior": "Page Up",
         "pagedown": "Page Down", "pgdn": "Page Down", "page_down": "Page Down", "next": "Page Down",
         "esc": "Esc", "escape": "Esc", "enter": "Enter", "return": "Enter", "space": "Espaço",
         "tab": "Tab", "delete": "Del", "insert": "Ins", "home": "Home", "end": "End",
         "left": "←", "right": "→", "up": "↑", "down": "↓"}

_GTK_MODS = {"primary": "Ctrl", "control": "Ctrl", "ctrl": "Ctrl", "shift": "Shift", "alt": "Alt",
             "super": "Super", "mod1": "Alt", "mod4": "Super", "meta": "Alt"}

_MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"


def _label(name):
    low = name.lower()
    if low in _NICE:
        return _NICE[low]
    if re.fullmatch(r"f\d{1,2}", low):
        return low.upper()
    return name.upper() if len(name) == 1 else name.capitalize()


def keys_from_spec(spec):
    """'ctrl+pageup' -> ['Ctrl', 'Page Up']."""
    return [_label(p.strip()) for p in spec.split("+") if p.strip()]


def keys_from_gtk(binding):
    """'<Primary><Alt>m' -> ['Ctrl', 'Alt', 'M'];  '<Primary>Page_Up' -> ['Ctrl', 'Page Up']."""
    keys = []
    for mod in re.findall(r"<([^>]+)>", binding):
        keys.append(_GTK_MODS.get(mod.lower(), mod.capitalize()))
    key = re.sub(r"<[^>]+>", "", binding).strip()
    if key:
        keys.append(_label(key))
    return keys


def _gsettings(*args):
    out = subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=2, check=True).stdout
    return out.strip()


def linux_keys():
    """Atalho do `sysmon --toggle` no GNOME, ou [] se não houver (ou se não for GNOME)."""
    try:
        paths = re.findall(r"'([^']+)'", _gsettings("get", _MEDIA_KEYS, "custom-keybindings"))
        for path in paths:
            schema = f"{_MEDIA_KEYS}.custom-keybinding:{path}"
            command = _gsettings("get", schema, "command")
            if "sysmon" in command and "--toggle" in command:
                binding = _gsettings("get", schema, "binding").strip("'")
                return keys_from_gtk(binding) if binding else []
    except (OSError, subprocess.SubprocessError):
        pass
    return []
