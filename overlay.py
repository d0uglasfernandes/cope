"""Fase 3 — overlay transparente sobre o replay do CS2: velocidade ±2 s, limite 34%, teclas, tiros e tags.

Uso (CS2 aberto com -insecure, rodando a mesma demo):
    .venv/Scripts/python overlay.py [demo.dem]
Sem demo: a mais recente da pasta replays. Ctrl+C no console fecha.
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time
from pathlib import Path

import numpy as np
import pymem.exception
import pyqtgraph as pg
from demoparser2 import DemoParser
from PySide6 import QtCore, QtGui, QtWidgets

from cs2mem import CS2
from i18n import t
from parse_demo import (ACCURACY_FRACTION, MAX_SPEED, REPLAYS, TICKRATE, WEAPON_BY_DISPLAY,
                        load_ticks, server_tick_offset, shots)

# Escala do overlay inteiro em tempo real: Alt+roda do mouse sobre ele (não persiste). Layout abaixo é na escala 1.
ESCALA, ESCALA_MIN, ESCALA_MAX, ESCALA_PASSO = 0.7, 0.4, 1.5, 0.05
VK_MENU = 0x12  # Alt

# --- layout (px) ---
W, H = 880, 330
PANEL_Y = 104                # acima disto: teclado flutuando sem fundo
GRAPH_Y = PANEL_Y + 96       # abaixo do bloco de status
STATUS_W = 300               # bloco de status à direita
KEY, WIDE, GAP = 30, 50, 6   # tecla, tecla larga (WALK/DUCK/JUMP), espaço
BOTTOM_MARGIN = 110          # px acima da borda inferior do CS2 (livra a barra do replay)
WINDOW_TICKS = 2 * TICKRATE  # ±2 s
HIT_SIZE = 13                # px do X de tiro que acertou (bolinha = 8; o X fino some nesse tamanho)
HOVER_SNAP = 4               # ticks (~14 px): cursor perto de tiro/tag gruda no evento
DRAG_THRESHOLD = 4           # px: abaixo disto é clique (seek), acima é arrasto
NOTICE_S = 3                 # duração do aviso na linha de info
Y_MAX = 260
FONT = "Bahnschrift"

KEYS = [("W", "FORWARD"), ("A", "LEFT"), ("S", "BACK"), ("D", "RIGHT"),
        ("WALK", "is_walking"), ("DUCK", "DUCK"), ("JUMP", "JUMP"), ("M1", "FIRE"), ("M2", "RIGHTCLICK")]
LIME, RED, ORANGE, YELLOW = "#8fd14f", "#ff5243", "#f0a04b", "#ffd54a"
GREEN, GRAY = "#3ddc84", "#8a8a8a"


def _key_rects():
    """Teclas em layout de teclado: W / A S D / WALK DUCK JUMP, mouse à direita de A S D. Centralizado em W."""
    wide_row = 3 * WIDE + 2 * GAP
    letters = 3 * KEY + 2 * GAP
    x0 = (W - (wide_row + 16 + 2 * KEY + GAP)) / 2
    y0 = (PANEL_Y - 3 * KEY - 2 * GAP) / 2
    lx = x0 + (wide_row - letters) / 2
    step = KEY + GAP
    r = {"W": QtCore.QRectF(lx + step, y0, KEY, KEY)}
    for i, k in enumerate("ASD"):
        r[k] = QtCore.QRectF(lx + i * step, y0 + step, KEY, KEY)
    for i, k in enumerate(("WALK", "DUCK", "JUMP")):
        r[k] = QtCore.QRectF(x0 + i * (WIDE + GAP), y0 + 2 * step, WIDE, KEY)
    mx = x0 + wide_row + 16
    r["M1"] = QtCore.QRectF(mx, y0 + step, KEY, KEY)
    r["M2"] = QtCore.QRectF(mx + step, y0 + step, KEY, KEY)
    return r


KEY_RECTS = _key_rects()


def font(px, weight=QtGui.QFont.DemiBold, spacing=0.0):
    f = QtGui.QFont(FONT)
    f.setPixelSize(px)
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QtGui.QFont.AbsoluteSpacing, spacing)
    return f


class Player:
    """Dados de um jogador em arrays densos indexados pelo tick da demo (NaN/False/'' onde não há linha)."""

    def __init__(self, df, n, shots_df, hurt_df):
        t = df["tick"].to_numpy()
        self.speed = np.full(n, np.nan)
        self.speed[t] = df["speed"].to_numpy()

        self.weapon = np.full(n, "", dtype=object)
        self.weapon[t] = df["active_weapon_name"].fillna("").to_numpy()
        weapon = df["active_weapon_name"].map(WEAPON_BY_DISPLAY)
        normal = weapon.map({k: v[0] for k, v in MAX_SPEED.items()}).astype(float)
        scoped = weapon.map({k: v[1] for k, v in MAX_SPEED.items()}).astype(float)
        use_scoped = df["is_scoped"].eq(True) & scoped.notna()
        self.limit = np.full(n, np.nan)  # NaN = arma fora da v1, sem linha
        self.limit[t] = np.where(use_scoped, scoped, normal) * ACCURACY_FRACTION

        self.keys = {}
        for label, col in KEYS:
            a = np.zeros(n, bool)
            a[t] = df[col].eq(True).to_numpy()
            self.keys[label] = a

        self.shot_ticks = shots_df["tick"].to_numpy()
        self.shot_speed = np.nan_to_num(shots_df["speed"].to_numpy(float))
        self.shot_status = shots_df["status"].tolist()
        self.shot_limit = shots_df["limit"].to_numpy(float)
        self.shot_color = [GREEN if s == "preciso" else RED if s == "impreciso" else GRAY for s in self.shot_status]
        self.shot_symbol = ["x" if hit else "o" for hit in shots_df["hit"]]  # x = acertou alguém
        self.hurt_ticks = hurt_df["tick"].to_numpy()
        self.hurt_dmg = hurt_df["dmg_health"].to_numpy()


class Demo:
    def __init__(self, dem: Path):
        ticks = load_ticks(dem)
        self.n = int(ticks["tick"].max()) + 1
        self.names = ticks.drop_duplicates("steamid", keep="last").set_index("steamid")["name"].to_dict()
        self.offset = server_tick_offset(dem)
        sh = shots(dem, ticks)
        hurt = DemoParser(str(dem)).parse_event("player_hurt")
        hurt["user_steamid"] = hurt["user_steamid"].astype(str)
        # tiro acertou = player_hurt do mesmo atirador no mesmo tick (conferido: 100% dos acertos de arma caem no tick do tiro)
        # (exclui utilitária: dano de HE/molotov do mesmo jogador pode cair no tick de um tiro; M4A1-S vem como "m4a1")
        gun = ~hurt["weapon"].isin(["hegrenade", "inferno", "molotov", "incgrenade", "flashbang", "smokegrenade", "decoy"])
        hits = set(zip(hurt.loc[gun, "attacker_steamid"].astype(str), hurt.loc[gun, "tick"]))
        sh["hit"] = [(sid, t) in hits for sid, t in zip(sh["steamid"], sh["tick"])]
        self.players = {
            sid: Player(g, self.n, sh[sh["steamid"] == sid], hurt[hurt["user_steamid"] == sid])
            for sid, g in ticks.groupby("steamid")
        }


# --- janela do CS2 (Win32) ---
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
# Roda numa thread do Windows; o SIGINT do Python não é confiável com o loop do Qt. Referência global evita GC.
_console_handler = ctypes.WINFUNCTYPE(wt.BOOL, wt.DWORD)(lambda event: os._exit(0))


def cs2_client_rect():
    """(x, y, w, h) da área cliente do CS2 em pixels físicos, ou None se fechada/minimizada."""
    hwnd = user32.FindWindowW(None, "Counter-Strike 2")
    if not hwnd or user32.IsIconic(hwnd):
        return None
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    p = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(p))
    return p.x, p.y, r.right, r.bottom


class Overlay(QtWidgets.QWidget):
    def __init__(self, demo: Demo, cs: CS2):
        # Recebe o mouse (arrastável), mas WindowDoesNotAcceptFocus (WS_EX_NOACTIVATE) mantém o foco no CS2.
        super().__init__(None, QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint
                         | QtCore.Qt.Tool | QtCore.Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating)
        self.demo, self.cs = demo, cs
        self.player = None
        self.spectated_name = "?"
        self.spectated_steamid = None
        self.enabled = True          # False: escondido (F8, demo inválida ou CS2 ausente — decidido pelo cope.py)
        self.fixed_steamid = None    # None = segue o espectado; senão jogador fixo (F9)
        self.info_text = ""
        self.state = None  # o que o paintEvent desenha no tick atual
        self.drag_offset = QtCore.QPoint(0, 0)  # deslocamento arrastado em relação à posição padrão (não persiste)
        self.drag_start = None
        self.dragging = False
        self.hover_pos = None   # cursor sobre o overlay (coords locais), p/ o tooltip do gráfico
        self.hover_tick = None  # tick sob o cursor no gráfico (já grudado em tiro/tag); clique vai para ele
        self.notice = ("", 0.0)  # (texto, expira em time.monotonic())
        self.setMouseTracking(True)

        # gráfico: único widget filho; teclas e status são desenhados no paintEvent
        self.plot = pg.PlotWidget(self, background=None)
        self.plot.setStyleSheet("background: transparent; border: none;")  # senão o viewport pinta fundo opaco
        self.plot.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)     # clique no gráfico também arrasta
        self.plot.setMouseEnabled(False, False)
        self.plot.hideButtons()
        self.plot.hideAxis("left")
        self.plot.getPlotItem().layout.setContentsMargins(6, 0, 6, 2)
        self.plot.setYRange(0, Y_MAX, padding=0)
        self.plot.showGrid(x=True, alpha=0.12)
        ax = self.plot.getAxis("bottom")
        ax.enableAutoSIPrefix(False)
        ax.setTickSpacing(50, 50)  # tick da demo a cada 50
        ax.setPen(pg.mkPen(255, 255, 255, 50))
        ax.setTextPen(GRAY)
        ax.setStyle(tickFont=font(9, QtGui.QFont.Normal))

        self.limit_curve = self.plot.plot(pen=pg.mkPen(255, 255, 255, 110, width=1, style=QtCore.Qt.DashLine),
                                          connect="finite")
        self.speed_curve = self.plot.plot(pen=pg.mkPen("w", width=1.6), connect="finite")
        self.over_curve = self.plot.plot(pen=pg.mkPen(ORANGE, width=2), connect="finite")  # trechos acima do limite
        self.now_line = pg.InfiniteLine(angle=90, pen=pg.mkPen(255, 255, 255, 90, width=1))
        self.plot.addItem(self.now_line)
        self.shot_scatter = pg.ScatterPlotItem(size=8, pen=pg.mkPen(0, 0, 0, 160))
        self.hurt_scatter = pg.ScatterPlotItem(size=10, symbol="t", pen=None, brush=YELLOW)
        self.plot.addItem(self.shot_scatter)
        self.plot.addItem(self.hurt_scatter)
        self.hover_line = pg.InfiniteLine(angle=90, pen=pg.mkPen(255, 255, 255, 60, width=1, style=QtCore.Qt.DotLine))
        self.hover_dot = pg.ScatterPlotItem(size=11, pen=pg.mkPen("w", width=1.5), brush=None)
        self.hover_text = pg.TextItem(fill=pg.mkBrush(12, 12, 14, 225), border=pg.mkPen(255, 255, 255, 50))
        for item in (self.hover_line, self.hover_dot, self.hover_text):
            item.setZValue(10)
            item.hide()
            self.plot.addItem(item)

        self.timer = QtCore.QTimer(self, interval=15, timeout=self.tick)
        self.timer.start()
        self.spec_timer = QtCore.QTimer(self, interval=250, timeout=self.update_spectated)
        self.spec_timer.start()
        self.update_spectated()
        self.plot_geoms = [(self.plot, (0, GRAPH_Y, W, H - GRAPH_Y))]
        self.set_escala(ESCALA)

    # --- escala (Alt+roda) ---
    def set_escala(self, s):
        self.escala = min(max(round(s, 2), ESCALA_MIN), ESCALA_MAX)
        self.setFixedSize(round(W * self.escala), round(H * self.escala))
        for plot, (x, y, w, h) in self.plot_geoms:
            plot.setGeometry(*(round(v * self.escala) for v in (x, y, w, h)))
            # cena do gráfico fica no tamanho da escala 1 e a view a estica: fontes/traços escalam junto
            pg.GraphicsView.setRange(plot, QtCore.QRectF(0, 0, w, h), padding=0)
        self.update()

    def wheelEvent(self, e):
        # Alt lido por GetAsyncKeyState (o foco é do CS2); com Alt o Qt entrega a roda como horizontal
        if not user32.GetAsyncKeyState(VK_MENU) & 0x8000:
            return
        d = e.angleDelta().y() or e.angleDelta().x()
        if d:
            self.set_escala(self.escala + (ESCALA_PASSO if d > 0 else -ESCALA_PASSO))

    # --- posição / arrasto ---
    def follow_cs2(self):
        r = cs2_client_rect()
        if r is None:
            self.hide()
            return False
        dpr = self.screen().devicePixelRatio() if self.screen() else 1.0
        x, y, w, h = (v / dpr for v in r)
        W_, H_ = self.width(), self.height()
        self.move(QtCore.QPoint(int(x + (w - W_) / 2), int(y + h - H_ - BOTTOM_MARGIN * self.escala))
                  + self.drag_offset)
        if not self.isVisible():
            self.show()
        return True

    def mousePressEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton:
            self.drag_start = (e.globalPosition().toPoint(), self.drag_offset)
            self.dragging = False

    def mouseMoveEvent(self, e):
        self.hover_pos = e.position().toPoint()
        if self.drag_start:
            start, offset = self.drag_start
            delta = e.globalPosition().toPoint() - start
            self.dragging = self.dragging or delta.manhattanLength() >= DRAG_THRESHOLD
            if self.dragging:
                self.drag_offset = offset + delta  # follow_cs2 aplica no próximo frame

    def mouseReleaseEvent(self, e):
        if self.drag_start and not self.dragging and self.hover_tick is not None:
            self.seek(self.hover_tick)
        self.drag_start, self.dragging = None, False

    def seek(self, tick):
        try:
            self.cs.command(f"demo_gototick {tick}")
            self.notice = (f"→ tick {tick}", time.monotonic() + NOTICE_S)
        except (RuntimeError, OSError) as e:
            self.notice = (t("seek_failed", err=e), time.monotonic() + NOTICE_S)

    def leaveEvent(self, e):
        self.hover_pos = None

    # --- dados ---
    def update_spectated(self):
        if self.cs is None:
            return
        try:
            spec = self.cs.spectated()
        except pymem.exception.PymemError:
            return
        if spec is None:
            self.player, self.spectated_name, self.spectated_steamid = None, t("no_spectated"), None
        else:
            name, steamid, _mode = spec
            self.spectated_steamid = str(steamid)
            self.player = self.demo.players.get(self.spectated_steamid)
            self.spectated_name = name if self.player else t("not_in_demo", name=name)
        if self.fixed_steamid:
            self.player = self.demo.players.get(self.fixed_steamid)
            self.spectated_name = t("fixed", name=self.demo.names.get(self.fixed_steamid, '?'))

    def tick(self):
        if self.cs is None or not self.enabled:
            self.hide()
            return
        if not self.follow_cs2():
            return
        try:
            tick = self.cs.server_tick() - self.demo.offset
        except pymem.exception.PymemError:
            self.info_text, self.state = t("read_error"), None
            self.update()
            return
        self.info_text = f"tick {tick} · {self.spectated_name}"
        if time.monotonic() < self.notice[1]:
            self.info_text += f"   {self.notice[0]}"
        p = self.player
        if p is None or not 0 <= tick < self.demo.n:
            self.state = None
            for item in (self.speed_curve, self.over_curve, self.limit_curve, self.shot_scatter, self.hurt_scatter):
                item.setData([], [])
            self.update_hover(None, tick)
            self.update()
            return

        lo, hi = max(tick - WINDOW_TICKS, 0), min(tick + WINDOW_TICKS + 1, self.demo.n)
        x = np.arange(lo, hi)
        sp, lim = p.speed[lo:hi], p.limit[lo:hi]
        above = sp > lim  # NaN -> False
        near = above | np.r_[above[1:], False] | np.r_[False, above[:-1]]  # inclui vizinhos p/ ligar o trecho
        self.plot.setXRange(tick - WINDOW_TICKS, tick + WINDOW_TICKS, padding=0)
        self.speed_curve.setData(x, sp)
        self.over_curve.setData(x, np.where(near, sp, np.nan))
        self.limit_curve.setData(x, lim)
        self.now_line.setPos(tick)

        m = (p.shot_ticks >= lo) & (p.shot_ticks < hi)
        self.shot_scatter.setData(x=p.shot_ticks[m], y=p.shot_speed[m],
                                  brush=[c for c, keep in zip(p.shot_color, m) if keep],
                                  symbol=[s for s, keep in zip(p.shot_symbol, m) if keep],
                                  size=[HIT_SIZE if s == "x" else 8 for s, keep in zip(p.shot_symbol, m) if keep])
        h = p.hurt_ticks[(p.hurt_ticks >= lo) & (p.hurt_ticks < hi)]
        self.hurt_scatter.setData(x=h, y=np.full(len(h), Y_MAX - 12))
        self.update_hover(p, tick)

        self.state = {"speed": p.speed[tick], "limit": p.limit[tick], "weapon": p.weapon[tick],
                      "keys": {label: bool(p.keys[label][tick]) for label, _ in KEYS}}
        self.update()

    def update_hover(self, p, tick):
        """Tooltip do gráfico: tiro/tag mais próximo (até HOVER_SNAP ticks) ou a velocidade da linha no tick do cursor."""
        items = (self.hover_line, self.hover_dot, self.hover_text)
        vb = self.plot.getPlotItem().vb
        scene = self.plot.mapToScene(self.plot.mapFrom(self, self.hover_pos)) if self.hover_pos else None
        self.hover_tick = None
        if p is None or self.dragging or scene is None or not vb.sceneBoundingRect().contains(scene):
            for item in items:
                item.hide()
            return
        t = int(round(vb.mapSceneToView(scene).x()))
        t = min(max(t, 0), self.demo.n - 1)

        def nearest(arr):
            if len(arr) == 0:
                return None
            i = int(np.argmin(np.abs(arr - t)))
            return i if abs(int(arr[i]) - t) <= HOVER_SNAP else None

        dim = f"color:{GRAY}"
        if (i := nearest(p.shot_ticks)) is not None:
            t = int(p.shot_ticks[i])
            status, speed, limit = p.shot_status[i], p.shot_speed[i], p.shot_limit[i]
            color = p.shot_color[i]
            body = t("no_speed") if status == "?" else t("speed_limit", speed=f"{speed:.0f}", limit=f"{limit:.0f}")
            label = {"preciso": t("shot_accurate"), "impreciso": t("shot_inaccurate")}.get(status, status)
            html = f"<b style='color:{color}'>{t('shot', status=label)}</b><br>{body}"
            y = speed
        elif (i := nearest(p.hurt_ticks)) is not None:
            t = int(p.hurt_ticks[i])
            y = p.speed[t]
            html = (f"<b style='color:{YELLOW}'>TAG −{p.hurt_dmg[i]} HP</b><br>"
                    + (t("no_speed") if np.isnan(y) else f"{y:.0f} u/s"))
        else:
            y = p.speed[t]
            html = t("no_speed") if np.isnan(y) else f"<b>{y:.0f} u/s</b>"
        html += f"<br><span style='{dim}'>{p.weapon[t]} · tick {t}</span>"

        y = 0.0 if np.isnan(y) else float(y)
        self.hover_tick = t
        self.hover_line.setPos(t)
        self.hover_dot.setData([t], [y])
        self.hover_text.setHtml(f"<div style='color:white; font-family:{FONT}; font-size:11px'>{html}</div>")
        self.hover_text.setAnchor((1, 0) if t > tick else (0, 0))  # abre para o lado do centro
        self.hover_text.setPos(t, Y_MAX - 2)
        for item in items:
            item.show()

    # --- desenho ---
    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.scale(self.escala, self.escala)  # desenho todo em coordenadas da escala 1
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.fillRect(QtCore.QRectF(0, PANEL_Y, W, H - PANEL_Y), QtGui.QColor(12, 12, 14, 175))
        keys = self.state["keys"] if self.state else {}
        for label, rect in KEY_RECTS.items():
            self.draw_key(p, label, rect, keys.get(label, False))
        p.setFont(font(11, QtGui.QFont.Normal))
        p.setPen(QtGui.QColor(GRAY))
        p.drawText(QtCore.QRectF(12, PANEL_Y + 4, 400, 16), QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter,
                   self.info_text)
        if self.state and not np.isnan(self.state["speed"]):
            self.draw_status(p, **{k: self.state[k] for k in ("speed", "limit", "weapon")})

    @staticmethod
    def draw_key(p, label, rect, on):
        p.setPen(QtCore.Qt.NoPen if on else QtGui.QPen(QtGui.QColor(255, 255, 255, 40), 1))
        p.setBrush(QtGui.QColor(LIME) if on else QtGui.QColor(28, 28, 30, 225))
        p.drawRoundedRect(rect, 3, 3)
        fg = QtGui.QColor("#132008") if on else QtGui.QColor("#d8d8d8")
        if label in ("M1", "M2"):
            Overlay.draw_mouse(p, rect, label == "M1", fg)
            return
        p.setPen(fg)
        p.setFont(font(11 if len(label) == 1 else 9, QtGui.QFont.Bold, 0.5))
        p.drawText(rect, QtCore.Qt.AlignCenter, label)

    @staticmethod
    def draw_mouse(p, rect, left, fg):
        """Ícone de mouse com o botão correspondente (esquerdo/direito) preenchido."""
        b = QtCore.QRectF(0, 0, 12, 18)
        b.moveCenter(rect.center())
        mid_y = b.top() + b.height() * 0.45
        cx = b.center().x()
        p.save()
        path = QtGui.QPainterPath()
        path.addRoundedRect(b, 6, 6)
        p.setClipPath(path)
        p.fillRect(QtCore.QRectF(b.left() if left else cx, b.top(), b.width() / 2, mid_y - b.top()), fg)
        p.restore()
        p.setPen(QtGui.QPen(fg, 1.2))
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawRoundedRect(b, 6, 6)
        p.drawLine(QtCore.QPointF(cx, b.top()), QtCore.QPointF(cx, mid_y))
        p.drawLine(QtCore.QPointF(b.left(), mid_y), QtCore.QPointF(b.right(), mid_y))

    @staticmethod
    def draw_status(p, speed, limit, weapon):
        right, left = W - 16, W - 16 - STATUS_W
        has_limit = not np.isnan(limit)
        moving = has_limit and speed >= limit
        AL, AR, AC, AV = QtCore.Qt.AlignLeft, QtCore.Qt.AlignRight, QtCore.Qt.AlignCenter, QtCore.Qt.AlignVCenter

        p.setFont(font(11, QtGui.QFont.Normal))
        p.setPen(QtGui.QColor(GRAY))
        p.drawText(QtCore.QRectF(left, PANEL_Y + 4, STATUS_W, 16), AR | AV,
                   t("weapon_limit", weapon=weapon, limit=f"{limit:.0f}") if has_limit else weapon)

        p.setFont(font(44))
        p.setPen(QtGui.QColor(RED if moving else "white"))
        p.drawText(QtCore.QRectF(left, PANEL_Y + 20, STATUS_W - 34, 48), AR | AV, f"{speed:.0f}")
        p.setFont(font(10, QtGui.QFont.Normal, 1))
        p.setPen(QtGui.QColor(GRAY))
        p.drawText(QtCore.QRectF(right - 30, PANEL_Y + 20, 30, 42), AR | QtCore.Qt.AlignBottom, "U/S")

        if moving:
            p.setFont(font(14, QtGui.QFont.Bold, 1.5))
            p.setPen(QtGui.QColor(RED))
            p.drawText(QtCore.QRectF(left, PANEL_Y + 26, 160, 18), AL | AV, t("moving"))
            p.setFont(font(11, QtGui.QFont.Normal))
            p.setPen(QtGui.QColor("#e0e0e0"))
            p.drawText(QtCore.QRectF(left + 18, PANEL_Y + 46, 160, 16), AL | AV, t("over_limit", n=f"{speed - limit:.0f}"))

        # barra 0..velocidade máxima da arma; marca no limite (34%)
        bar_y = PANEL_Y + 74
        max_speed = limit / ACCURACY_FRACTION if has_limit else Y_MAX
        p.fillRect(QtCore.QRectF(left, bar_y, STATUS_W, 5), QtGui.QColor(255, 255, 255, 45))
        p.fillRect(QtCore.QRectF(left, bar_y, STATUS_W * min(speed / max_speed, 1.0), 5),
                   QtGui.QColor(RED if moving else "white"))
        if has_limit:
            lx = left + STATUS_W * ACCURACY_FRACTION
            p.fillRect(QtCore.QRectF(lx - 1, bar_y - 4, 2, 13), QtGui.QColor("white"))
            p.setFont(font(9, QtGui.QFont.Normal))
            p.setPen(QtGui.QColor("#cfcfcf"))
            p.drawText(QtCore.QRectF(lx - 20, bar_y + 9, 40, 12), AC, f"{limit:.0f}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    dem = Path(sys.argv[1]) if len(sys.argv) > 1 else max(REPLAYS.glob("*.dem"), key=lambda p: p.stat().st_mtime)
    cs = CS2()  # recusa sem -insecure
    print(t("console_loading", name=dem.name), flush=True)
    demo = Demo(dem)
    print(t("console_ready", n=len(demo.players), offset=demo.offset), flush=True)

    # Ctrl+C / fechar o console encerra. Handler Win32 próprio (registrado por último = chamado primeiro),
    # e limpa o "ignorar Ctrl+C" que o processo pode herdar de quem o abriu.
    kernel32.SetConsoleCtrlHandler(None, False)
    kernel32.SetConsoleCtrlHandler(_console_handler, True)
    app = QtWidgets.QApplication(sys.argv)
    ov = Overlay(demo, cs)
    ov.follow_cs2()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
