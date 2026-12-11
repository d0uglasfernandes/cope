"""Cope — janela de controle (fase 4): escolhe a demo, anexa ao CS2, valida e comanda o overlay.

Uso:
    .venv/Scripts/python cope.py
F8: mostra/esconde o overlay · F9: alterna entre seguir o espectado e jogador fixo.
Fechar esta janela (ou Ctrl+C no console) encerra tudo.
"""
import sys
import threading
from pathlib import Path

import psutil
import pymem.exception
from PySide6 import QtCore, QtWidgets

import overlay
from cs2mem import CS2, NotInsecure
import i18n
from i18n import LANGS, load_config, save_config, set_lang, t
from parse_demo import REPLAYS

VK_F8, VK_F9 = 0x77, 0x78
OK, BAD, DIM = "#2e9d4f", "#d23b2c", "#666666"


class Control(QtWidgets.QWidget):
    demo_loaded = QtCore.Signal(object, object)  # (Path, Demo | Exception), emitido pela thread de carga

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Cope")
        self.setMinimumWidth(520)
        self.demo = None
        self.cs = None
        self.ov = None
        self.valid = False
        self.show_overlay = True
        self.keys_down = {VK_F8: False, VK_F9: False}

        self.replays = Path(load_config().get("replays", REPLAYS))
        self.replays_label = QtWidgets.QLabel()
        self.folder_btn = QtWidgets.QPushButton(clicked=self.choose_replays)
        replays_row = QtWidgets.QHBoxLayout()
        replays_row.addWidget(self.replays_label, 1)
        replays_row.addWidget(self.folder_btn)

        self.demo_combo = QtWidgets.QComboBox()
        self.browse_btn = QtWidgets.QPushButton(clicked=self.browse)
        self.load_btn = QtWidgets.QPushButton(clicked=self.load_demo)
        demo_row = QtWidgets.QHBoxLayout()
        demo_row.addWidget(self.demo_combo, 1)
        demo_row.addWidget(self.browse_btn)
        demo_row.addWidget(self.load_btn)

        self.demo_status = QtWidgets.QLabel()
        self.demo_msg = lambda: (t("pick_demo"), DIM)  # refeito ao trocar o idioma
        self.cs_status = QtWidgets.QLabel()
        for lbl in (self.demo_status, self.cs_status):
            lbl.setWordWrap(True)
            lbl.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)  # dá para copiar o comando playdemo

        self.player_combo = QtWidgets.QComboBox(enabled=False)
        self.player_combo.currentIndexChanged.connect(self.on_player)
        self.show_check = QtWidgets.QCheckBox(checked=True)
        self.show_check.toggled.connect(self.on_show)
        self.lang_combo = QtWidgets.QComboBox()
        for code, name in LANGS.items():
            self.lang_combo.addItem(name, code)
        self.lang_combo.setCurrentIndex(self.lang_combo.findData(i18n.lang))
        self.lang_combo.currentIndexChanged.connect(self.on_lang)

        self.row_labels = {k: QtWidgets.QLabel() for k in ("row_replays", "row_demo", "row_player", "row_language")}
        form = QtWidgets.QFormLayout(self)
        form.addRow(self.row_labels["row_replays"], replays_row)
        form.addRow(self.row_labels["row_demo"], demo_row)
        form.addRow("", self.demo_status)
        form.addRow("CS2", self.cs_status)
        form.addRow(self.row_labels["row_player"], self.player_combo)
        form.addRow("", self.show_check)
        form.addRow(self.row_labels["row_language"], self.lang_combo)

        self.fill_demos()
        self.retranslate()
        self.demo_loaded.connect(self.on_loaded)
        QtCore.QTimer(self, interval=1000, timeout=self.poll_cs2).start()
        QtCore.QTimer(self, interval=30, timeout=self.poll_keys).start()

    # --- idioma ---
    def on_lang(self):
        code = self.lang_combo.currentData()
        set_lang(code)
        save_config(lang=code)
        self.retranslate()

    def retranslate(self):
        """Textos fixos da janela + status atuais no idioma escolhido (o overlay lê t() a cada quadro)."""
        for key, lbl in self.row_labels.items():
            lbl.setText(t(key))
        self.folder_btn.setText(t("btn_folder"))
        self.browse_btn.setText(t("btn_browse"))
        self.load_btn.setText(t("btn_load"))
        self.show_check.setText(t("show_overlay"))
        if self.player_combo.count():
            self.player_combo.setItemText(0, t("follow_spectated"))
        self.set_status(self.demo_status, *self.demo_msg())
        self.update_replays_label()
        self.poll_cs2()  # refaz o status do CS2 (mensagens do cs2mem também saem no idioma novo)

    def set_demo_msg(self, msg):
        self.demo_msg = msg
        self.set_status(self.demo_status, *msg())

    # --- demo ---
    def fill_demos(self):
        self.demo_combo.clear()
        demos = sorted(self.replays.glob("*.dem"), key=lambda p: p.stat().st_mtime, reverse=True)
        for p in demos:
            self.demo_combo.addItem(p.name, str(p))
        self.update_replays_label()

    def update_replays_label(self):
        if self.demo_combo.count():
            self.set_status(self.replays_label, str(self.replays), DIM)
        else:
            self.set_status(self.replays_label, t("no_demos", path=self.replays), BAD)

    def choose_replays(self):
        path = QtWidgets.QFileDialog.getExistingDirectory(self, t("dlg_replays"), str(self.replays))
        if path:
            self.replays = Path(path)
            save_config(replays=path)
            self.fill_demos()

    def browse(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, t("dlg_demo"), str(self.replays), "Demos (*.dem)")
        if path:
            self.demo_combo.insertItem(0, Path(path).name, path)
            self.demo_combo.setCurrentIndex(0)

    def load_demo(self):
        if self.demo_combo.currentData() is None:
            return
        path = Path(self.demo_combo.currentData())
        self.load_btn.setEnabled(False)
        self.set_demo_msg(lambda: (t("loading", name=path.name), DIM))

        def work():
            try:
                result = overlay.Demo(path)
            except Exception as e:  # mostrado na janela, não engolido
                result = e
            self.demo_loaded.emit(path, result)

        threading.Thread(target=work, daemon=True).start()

    def on_loaded(self, path, result):
        self.load_btn.setEnabled(True)
        if isinstance(result, Exception):
            self.set_demo_msg(lambda: (t("load_error", name=path.name, err=result), BAD))
            return
        self.demo = result
        # playdemo resolve caminhos a partir da pasta game\csgo do CS2
        csgo_dir = next((d for d in path.parents if d.name.lower() == "csgo" and d.parent.name.lower() == "game"), None)
        if csgo_dir:
            cmd = f"playdemo {path.relative_to(csgo_dir).as_posix()}"
            self.set_demo_msg(lambda: (f"{t('ready_cmd')}<br><code>{cmd}</code>", OK))
        else:
            self.set_demo_msg(lambda: (t("ready_outside"), OK))

        self.player_combo.blockSignals(True)
        self.player_combo.clear()
        self.player_combo.addItem(t("follow_spectated"), None)
        for sid, name in sorted(self.demo.names.items(), key=lambda kv: kv[1].lower()):
            self.player_combo.addItem(name, sid)
        self.player_combo.blockSignals(False)
        self.player_combo.setEnabled(True)

        if self.ov:
            self.ov.close()
            self.ov.deleteLater()
        self.ov = overlay.Overlay(self.demo, self.cs)
        self.poll_cs2()

    # --- CS2 ---
    def poll_cs2(self):
        if self.cs and not self.cs.alive():
            self.cs = None
        if self.cs is None:
            try:
                self.cs = CS2()
            except NotInsecure as e:
                return self.apply(False, str(e), BAD)
            except (RuntimeError, pymem.exception.PymemError, psutil.Error) as e:
                return self.apply(False, str(e), DIM)
        self.apply(*self.validate())

    def validate(self):
        """(válido, mensagem, cor): a demo rodando no CS2 é a carregada? Compara os steamids dos jogadores."""
        if self.demo is None:
            return False, t("attached_load"), DIM
        try:
            ids = self.cs.player_steamids()
        except pymem.exception.PymemError:
            return False, t("attached_reading"), DIM
        if not ids:
            return False, t("attached_no_demo"), DIM
        if not ids <= set(self.demo.players):
            return False, t("wrong_demo"), BAD
        if self.cs.netcon_port is None:
            return True, t("synced_no_netcon"), OK
        return True, t("synced"), OK

    def apply(self, valid, msg, color):
        self.valid = valid
        self.set_status(self.cs_status, msg, color)
        if self.ov:
            self.ov.cs = self.cs
            self.ov.enabled = valid and self.show_overlay

    # --- jogador / visibilidade / atalhos ---
    def on_player(self):
        if self.ov:
            self.ov.fixed_steamid = self.player_combo.currentData()
            self.ov.update_spectated()

    def on_show(self, checked):
        self.show_overlay = checked
        if self.ov:
            self.ov.enabled = self.valid and checked

    def toggle_fixed(self):
        if not self.ov:
            return
        if self.ov.fixed_steamid:
            self.player_combo.setCurrentIndex(0)
        else:  # trava no espectado atual
            i = self.player_combo.findData(self.ov.spectated_steamid)
            if i > 0:
                self.player_combo.setCurrentIndex(i)

    def poll_keys(self):
        for vk, action in ((VK_F8, self.show_check.toggle), (VK_F9, self.toggle_fixed)):
            down = bool(overlay.user32.GetAsyncKeyState(vk) & 0x8000)
            if down and not self.keys_down[vk]:
                action()
            self.keys_down[vk] = down

    @staticmethod
    def set_status(label, text, color):
        label.setText(f"<span style='color:{color}'>{text}</span>")

    def closeEvent(self, e):
        QtWidgets.QApplication.quit()  # o overlay é janela Tool; sem isto o app pode ficar vivo


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    overlay.kernel32.SetConsoleCtrlHandler(None, False)
    overlay.kernel32.SetConsoleCtrlHandler(overlay._console_handler, True)
    app = QtWidgets.QApplication(sys.argv)
    w = Control()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
