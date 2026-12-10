"""Aplicação: janela, coleta a cada 1 s, controle por socket local, bandeja e atalho global (Windows)."""

import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtNetwork import QHostAddress, QTcpServer
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import claude_usage, ipc, shortcut
from .log import log
from .metrics import Collector
from .ui import MonitorWindow

IS_WIN = sys.platform == "win32"
CLAUDE_EVERY = 5  # segundos entre leituras do uso do Claude Code (arquivos locais, custo zero)
WIN_MENU_FONT_PT = 12  # menu da bandeja no Windows (a fonte padrão fica pequena com QT_FONT_DPI=96)


def make_icon():
    """Ícone desenhado em código (cartão escuro com uma curva verde), sem arquivos externos."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(size, size)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = QPainterPath()
        card.addRoundedRect(QRectF(size * .04, size * .04, size * .92, size * .92), size * .22, size * .22)
        p.fillPath(card, QColor(18, 23, 34))
        pen = QPen(QColor(52, 211, 153), max(size * .09, 1.5))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        line = QPainterPath()
        pts = [(.18, .66), (.34, .66), (.45, .30), (.58, .74), (.68, .46), (.82, .46)]
        line.moveTo(size * pts[0][0], size * pts[0][1])
        for x, y in pts[1:]:
            line.lineTo(size * x, size * y)
        p.strokePath(line, pen)
        p.end()
        icon.addPixmap(pm)
    return icon


class Controller(QObject):
    _sampled = Signal(object)  # emitido pela thread de coleta; entregue na thread da interface

    def __init__(self, app, server):
        super().__init__()
        self.app = app
        self.server = server
        self.collector = Collector()
        self.collector.sample()
        self.win = MonitorWindow(self.collector)
        self.win.setWindowIcon(app.windowIcon())
        self.win.quit_requested.connect(app.quit)
        self.win.refresh_requested.connect(lambda: self._request(force=True))
        self.win.claude_toggle_requested.connect(self._claude_toggle)

        # Uso do plano do Claude Code: lido na mesma thread da coleta, a cada CLAUDE_EVERY segundos
        self.claude = claude_usage.ClaudeUsage()
        self._claude_at = 0.0
        if claude_usage.statusline_state() == "on":
            try:
                claude_usage.install_script()  # mantém o script em dia com a versão do app
            except OSError as e:
                log(f"claude: não deu para atualizar o script: {e!r}")

        # A coleta (psutil, NVML, disco) roda numa thread própria para nunca travar a janela
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sysmon-coleta")
        self._busy = False
        self._force_next = False
        self._sampled.connect(self._on_sampled)

        self.timer = QTimer(self, interval=1000)
        self.timer.timeout.connect(self._tick)
        self.timer.start()
        server.newConnection.connect(self._on_connection)

        if not IS_WIN:  # no Windows o atalho é definido em setup_hotkey; no Linux vem do GNOME
            self.win.set_shortcut(shortcut.linux_keys())

        self.tray = None
        if not os.environ.get("SYSMON_NO_TRAY"):
            self._setup_tray()
        self.hotkey = None

    # ----------------------------------------------------------- bandeja
    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(self.app.windowIcon(), self)
        self.tray.setToolTip("Monitor do Sistema")
        menu = QMenu()
        if IS_WIN:
            menu.setFont(QFont("Segoe UI", WIN_MENU_FONT_PT))  # só a fonte: mantém o estilo nativo do Windows 11
        for label, slot in (("Mostrar / ocultar", self.win.toggle), ("Ver avançado", self.win.toggle_advanced)):
            act = QAction(label, menu)
            act.triggered.connect(slot)
            menu.addAction(act)
            if slot == self.win.toggle_advanced:
                adv_act = act
        auto = QAction("Iniciar com o sistema", menu, checkable=True)
        auto.toggled.connect(lambda on: self.win.set_autostart(on) if on != self.win.autostart_on else None)

        def refresh_menu():  # o texto acompanha o modo atual, igual ao botão do card
            auto.setChecked(self.win._autostart_state())
            adv_act.setText("Ver menos" if self.win.advanced else "Ver avançado")

        menu.aboutToShow.connect(refresh_menu)
        menu.addAction(auto)
        menu.addSeparator()
        quit_act = QAction("Sair", menu)
        quit_act.triggered.connect(self.app.quit)
        menu.addAction(quit_act)
        self._tray_menu = menu  # mantém a referência viva
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: self.win.toggle() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.show()

    # ----------------------------------------------------------- atalho global (Windows)
    def setup_hotkey(self, spec):
        if not IS_WIN:
            return
        from .winhotkey import HotkeyThread
        try:
            self.hotkey = HotkeyThread(spec, self)
        except ValueError as e:
            self._hotkey_problem(f"Atalho inválido ({e}).")
            return
        self.win.set_shortcut(shortcut.keys_from_spec(spec))
        self.hotkey.triggered.connect(self.win.toggle)
        self.hotkey.failed.connect(self._hotkey_problem)
        self.hotkey.start()

    # ----------------------------------------------------------- Claude Code
    def _claude_toggle(self, on):
        """Liga/desliga o statusLine do Claude Code (só por clique explícito do usuário)."""
        try:
            state = claude_usage.enable() if on else claude_usage.disable()
        except OSError as e:
            log(f"claude: falha ao {'ativar' if on else 'desativar'}: {e!r}")
            state = "error"
        log(f"claude: statusLine -> {state}")
        if state == "other" and self.tray:
            self.tray.showMessage("Monitor do Sistema",
                                  "O Claude Code já tem outra statusLine configurada; não foi alterada.",
                                  QSystemTrayIcon.MessageIcon.Information, 8000)
        self._request(force=True)

    def _hotkey_problem(self, text):
        log(text)
        self.win.set_shortcut([])  # não está ativo: o card não deve mostrar um atalho que não funciona
        if self.tray:
            self.tray.showMessage("Monitor do Sistema", text, QSystemTrayIcon.MessageIcon.Warning, 8000)

    # ----------------------------------------------------------- comandos
    def handle(self, cmd):
        w = self.win
        if cmd == "toggle":
            w.toggle()
        elif cmd == "show":
            w.reveal()
        elif cmd == "hide":
            w.hide()
        elif cmd == "advanced":
            w.toggle_advanced()
        elif cmd == "quit":
            self.app.quit()

    def _on_connection(self):
        while self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection()
            sock.setParent(self)
            sock.readyRead.connect(lambda s=sock: self._read(s))
            sock.disconnected.connect(sock.deleteLater)
            QTimer.singleShot(1000, sock.deleteLater)

    def _read(self, sock):
        for line in bytes(sock.readAll()).decode(errors="ignore").split():
            self.handle(line)

    def _tick(self):
        self._request()

    def _request(self, force=False):
        """Pede uma coleta em segundo plano. Se uma já está rodando, não empilha: só lembra do pedido."""
        if self._busy:
            self._force_next = self._force_next or force
            return
        with_procs = self.win.advanced and self.win.isVisible()
        force, self._force_next = force or self._force_next, False
        now = time.monotonic()
        with_claude = force or now - self._claude_at >= CLAUDE_EVERY
        if with_claude:
            self._claude_at = now
        self._busy = True
        self._pool.submit(self._work, with_procs, force, with_claude)

    def _work(self, with_procs, force, with_claude):  # roda na thread de coleta
        try:
            snap = self.collector.collect(with_procs, force)
        except Exception as e:  # noqa: BLE001 - uma coleta ruim não pode derrubar o ciclo
            log(f"coleta falhou: {e!r}")
            snap = None
        if snap is not None and with_claude:
            snap["claude"] = self.claude.read()  # já trata os próprios erros
        try:
            self._sampled.emit(snap)
        except RuntimeError:  # o aplicativo já está encerrando
            pass

    def _on_sampled(self, snap):  # roda na thread da interface
        self._busy = False
        if snap is not None:
            self.collector.apply(snap)
            if "claude" in snap:
                self.win.set_claude(snap["claude"])
            self.win.tick()
        if self._force_next:
            self._request()

    def shutdown(self):
        self._pool.shutdown(wait=False, cancel_futures=True)
        if self.hotkey:
            self.hotkey.stop()
        self.win._save_cfg()


def run(start_hidden=False, first_cmd=None, hotkey=None):
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Monitor do Sistema")
    app.setQuitOnLastWindowClosed(False)  # continua rodando mesmo com o card escondido
    app.setWindowIcon(make_icon())

    server = QTcpServer()
    if not server.listen(QHostAddress(ipc.HOST), ipc.PORT):
        # Corrida: outra instância subiu agora há pouco. Entrega o comando a ela e sai.
        ipc.send(first_cmd or "toggle")
        return 0

    ctl = Controller(app, server)
    if IS_WIN:
        ctl.setup_hotkey(hotkey or ctl.win.cfg.get("hotkey", "ctrl+pageup"))
    if not start_hidden:
        ctl.win.reveal()
    if first_cmd == "advanced":
        ctl.win.toggle_advanced()
    app.aboutToQuit.connect(ctl.shutdown)
    return app.exec()
