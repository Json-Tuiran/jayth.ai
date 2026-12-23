# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Identidad visual de Jayth: carbón verdoso con el verde solo como acento (basado en el sistema de diseño
de Reality Engine, con verdes más sutiles), en claro y oscuro. Incluye el logo, los iconos teñibles,
tooltips propios y el pulido de ventanas emergentes (esquinas redondeadas y sombra nativas de Windows 11)."""
import os, re, ctypes
from PySide6.QtCore import Qt, QRectF, QObject, QEvent
from shiboken6 import isValid
from PySide6.QtGui import QIcon, QPixmap, QPainter, QPen, QColor, QPalette, QGuiApplication, QImage, QTransform
from PySide6.QtWidgets import (QProxyStyle, QStyle, QWidget, QComboBox, QAbstractSpinBox, QLineEdit, QAbstractButton, QFocusFrame,
                               QPlainTextEdit, QTextEdit)
from . import paths, osys
from . import i18n as _i18n

ICON_DIR = os.path.join(paths.ASSETS, "icons")
LOGO = os.path.join(paths.ASSETS, "logo.svg")
UI_FONT = osys.ui_font()
_CJK_FONT = {"ja": {"win": "'Yu Gothic UI', 'Meiryo UI', 'Meiryo'", "mac": "'Hiragino Sans', 'Hiragino Kaku Gothic ProN'",
                    "linux": "'Noto Sans CJK JP', 'Source Han Sans JP', 'IPAexGothic'"},
             "zh": {"win": "'Microsoft YaHei UI', 'Microsoft YaHei'", "mac": "'PingFang SC', 'Hiragino Sans GB'",
                    "linux": "'Noto Sans CJK SC', 'Source Han Sans SC', 'WenQuanYi Micro Hei'"}}
if _i18n.LANG in _CJK_FONT:                 # sin esto, Windows puede dibujar los kanji japoneses con la fuente china
    UI_FONT += ", " + _CJK_FONT[_i18n.LANG]["win" if osys.WIN else "mac" if osys.MAC else "linux"]
MONO_FONT = osys.mono_font()
_cache = {}

PALETTES = {
    # Reality Engine: Fondo #141716 · Panel #171B1A · Hundida #121715 · Texto #EBF2F0 · Secundario #7A8F85 · Acento #3EBE78 (aquí, más sutil)
    "dark": {"bg": "#141716", "side": "#111413", "panel": "#1A1F1D", "panel2": "#222926", "hover": "#1E2622", "line": "#27302C",
             "tx": "#EBF2F0", "mut": "#97A69E", "faint": "#7A8C83", "acc": "#52B788", "acc_hi": "#6CC99C", "acc_bg": "#1A2D23",
             "on_acc": "#0B140F", "ok": "#5CC98C", "bad": "#F07A7A", "bad_bg": "#2A1618", "warn": "#E9B54E", "warn_bg": "#2A2313",
             "info": "#5BB8E8", "code": "#0F1211", "send": "#EBF2F0", "on_send": "#141716", "close": "#C42B35", "glow": "#6CC99C"},
    "light": {"bg": "#FBFCFB", "side": "#F2F5F3", "panel": "#EFF3F1", "panel2": "#E4EBE7", "hover": "#E9EFEB", "line": "#DAE2DE",
              # todo lo que lleva letra, a 4,5:1 o más sobre los tres fondos (con los tonos de antes, el texto pequeño costaba)
              "tx": "#16201B", "mut": "#4A5A52", "faint": "#62706A", "acc": "#277953", "acc_hi": "#1F6E4A", "acc_bg": "#E1F1E8",
              "on_acc": "#FFFFFF", "ok": "#197E4A", "bad": "#C43535", "bad_bg": "#FCEDED", "warn": "#94610C", "warn_bg": "#FBF2E1",
              "info": "#1A72A4", "code": "#F4F7F5", "send": "#16201B", "on_send": "#FFFFFF", "close": "#C42B35", "glow": "#3AA572"},
}
C = dict(PALETTES["dark"])
MODE = "dark"
SCALE = [1.0]                 # tamaño de letra elegido en Ajustes (1.0 = normal)


def css(style):
    """Un estilo escrito a mano, con el tamaño de letra elegido: «font-size:9pt» crece como el resto. (La hoja general ya lo
    hacía; lo escrito a mano —respuestas, código, tablas— se quedaba siempre igual de pequeño.)"""
    return _PT.sub(lambda m: "%.1fpt" % (float(m.group(1)) * SCALE[0]), style) if SCALE[0] != 1.0 else style


def fs(points):
    """Un tamaño de letra en puntos (para QFont), con la escala elegida."""
    return points * SCALE[0]


_PT = re.compile(r"(\d+(?:\.\d+)?)pt\b")

QSS_T = """
* { font-family: 'Segoe UI'; font-size: 10pt; color: %(tx)s; }
QMainWindow, QDialog, #central, #chatHolder, #main { background: %(bg)s; }
QWidget#sidebar { background: %(side)s; }
QFrame#recBar { background: %(panel2)s; border-radius: 10px; }
QFrame#quickBox { background: %(panel)s; border: 1px solid %(line)s; border-radius: 16px; }
QLineEdit#quickEdit { background: transparent; border: none; font-size: 13pt; padding: 4px 0; }
QWidget#canvas { background: %(bg)s; border-left: 1px solid %(line)s; }
QFrame#docCard { background: %(panel)s; border: 1px solid %(line)s; border-radius: 10px; }
QLabel#preview { border: 1px solid %(line)s; border-radius: 6px; }
QLabel#dropHint { background: %(acc_bg)s; color: %(acc)s; border: 2px dashed %(acc)s; border-radius: 14px; font-size: 12pt; font-weight: 600; }
QWidget#sidebar[peek="true"] { border-right: 1px solid %(line)s; border-top-right-radius: 10px; border-bottom-right-radius: 10px; }
QWidget#titlebar { background: %(bg)s; }
QLabel#h1 { font-size: 13pt; font-weight: 600; }
QLabel#greeting { font-size: 20pt; font-weight: 600; }
QLabel#muted { color: %(mut)s; }
QLabel#faint, QLabel#stats { color: %(faint)s; font-size: 9pt; }
QLabel#section { color: %(faint)s; font-size: 8.5pt; padding: 10px 8px 2px 8px; }
QPushButton#sectionBtn { background: transparent; border: none; color: %(faint)s; font-size: 8.5pt; padding: 4px 6px; text-align: left; border-radius: 6px; }
QPushButton#sectionBtn:hover { color: %(tx)s; background: %(hover)s; }
QPushButton { background: %(panel)s; border: 1px solid %(line)s; border-radius: 8px; padding: 6px 12px; }
QPushButton:hover { background: %(hover)s; border-color: %(faint)s; }
QPushButton:pressed { background: %(panel2)s; }
QPushButton:disabled { color: %(faint)s; }
QPushButton[kind="primary"], QPushButton[kind="ok"] { background: %(acc)s; color: %(on_acc)s; border-color: %(acc)s; font-weight: 600; }
QPushButton[kind="primary"]:hover, QPushButton[kind="ok"]:hover { background: %(acc_hi)s; border-color: %(acc_hi)s; }
QPushButton[kind="primary"]:disabled, QPushButton[kind="ok"]:disabled { background: %(panel2)s; color: %(faint)s; border-color: %(line)s; }
QPushButton[kind="danger"] { background: transparent; color: %(bad)s; border-color: %(bad)s; }
QPushButton[kind="danger"]:hover { background: %(bad_bg)s; }
QPushButton[kind="flat"] { background: transparent; border: none; color: %(mut)s; padding: 4px 8px; }
QFrame#listenMark { background: %(panel)s; border: 1px solid %(line)s; border-radius: 14px; }
QFrame#listenMark QToolButton { background: transparent; border: none; border-radius: 11px; padding: 4px 6px; }
QFrame#listenMark QToolButton:hover { background: %(hover)s; }
QFrame#listenRule { background: %(line)s; border: none; }
QPushButton[kind="flat"]:hover { color: %(tx)s; background: %(hover)s; }
QPushButton#nav { background: transparent; border: none; text-align: left; padding: 7px 8px; color: %(tx)s; border-radius: 8px; }
QPushButton#nav:hover { background: %(hover)s; }
QFrame#segment { background: %(panel)s; border: 1px solid %(line)s; border-radius: 10px; }
QPushButton#segBtn { background: transparent; border: none; border-radius: 7px; padding: 5px 8px; color: %(mut)s; }
QPushButton#segBtn:hover { color: %(tx)s; }
QPushButton#segBtn:checked { background: %(panel2)s; color: %(tx)s; font-weight: 600; }
QPushButton#winBtn, QPushButton#winClose { background: transparent; border: none; border-radius: 0; padding: 0; color: %(mut)s;
  font-family: 'Segoe Fluent Icons', 'Segoe MDL2 Assets'; font-size: 7.5pt; min-width: 46px; max-width: 46px; }
QPushButton#winBtn:hover { background: %(hover)s; color: %(tx)s; }
QPushButton#winClose:hover { background: %(close)s; color: #FFFFFF; }
QPushButton#suggestion { background: transparent; border: 1px solid %(line)s; border-radius: 12px; padding: 10px 14px; text-align: left; color: %(mut)s; }
QPushButton#suggestion:hover { background: %(panel)s; color: %(tx)s; border-color: %(faint)s; }
QPushButton#suggestion { padding: 0; }
QPushButton#suggestion QLabel { color: %(mut)s; background: transparent; border: none; }
QPushButton#optionRow { background: %(panel)s; border: 1px solid %(line)s; border-radius: 8px; padding: 0; text-align: left; }
QPushButton#optionRow QLabel { color: %(tx)s; background: transparent; border: none; }
QPushButton#optionRow:hover, QPushButton#optionRow:focus { border-color: %(acc)s; background: %(hover)s; }
QPushButton#optionRow QLabel:disabled { color: %(faint)s; }
QTextBrowser#textView { background: transparent; border: none; padding: 0; }
QToolButton#helpBtn { background: transparent; border: none; border-radius: 9px; padding: 2px; }
QToolButton#helpBtn:hover, QToolButton#helpBtn:checked { background: %(hover)s; }
QToolButton#expandBtn { background: %(panel2)s; border: 1px solid %(line)s; border-radius: 13px; padding: 0; }
QToolButton#expandBtn:hover { border-color: %(acc)s; background: %(hover)s; }
QPushButton#updateBtn { background: %(acc_bg)s; color: %(acc)s; border: 1px solid %(acc)s; border-radius: 8px; padding: 6px 10px; text-align: left; }
QPushButton#updateBtn:hover { background: %(acc)s; color: %(on_acc)s; }
QTabWidget::pane { border: none; }
QTabBar::tab { background: transparent; padding: 7px 14px; color: %(mut)s; }
QTabBar::tab:selected { color: %(tx)s; border-bottom: 2px solid %(acc)s; }
QTabBar::tab:!selected:hover { color: %(tx)s; }
QTreeView { outline: 0; }
QToolButton { background: transparent; border: none; border-radius: 8px; padding: 4px; color: %(mut)s; }
QToolButton:hover { background: %(hover)s; color: %(tx)s; }
QToolButton::menu-indicator { image: none; width: 0; }
QToolButton#paneBtn:checked { background: %(acc_bg)s; }
QToolButton#modelBtn { font-size: 11pt; font-weight: 600; color: %(tx)s; padding: 5px 10px; }
QToolButton#chip { border: 1px solid %(line)s; border-radius: 13px; padding: 3px 10px; color: %(mut)s; font-size: 9pt; }
QToolButton#chip:checked { background: %(acc_bg)s; color: %(acc)s; border-color: %(acc)s; }
QToolButton#chip:hover { color: %(tx)s; border-color: %(faint)s; }
QToolButton#round { border: 1px solid %(line)s; border-radius: 14px; }
QToolButton#sendBtn { background: %(send)s; border-radius: 16px; }
QToolButton#sendBtn:hover { background: %(acc_hi)s; }
QToolButton#sendBtn:disabled { background: %(panel2)s; }
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
  background: %(panel)s; border: 1px solid %(line)s; border-radius: 8px; padding: 5px 8px; selection-background-color: %(acc)s; selection-color: %(on_acc)s; }
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover { border-color: %(faint)s; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus { border-color: %(acc)s; }
QLineEdit#search { background: %(bg)s; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: %(panel)s; border: 1px solid %(line)s; padding: 4px; outline: 0;
  selection-background-color: %(acc_bg)s; selection-color: %(tx)s; }
QFrame#composerBox { background: %(panel)s; border: 1px solid %(line)s; border-radius: 18px; }
QFrame#composerBox[focus="true"] { border-color: %(acc)s; }
QPlainTextEdit#composerEdit { background: transparent; border: none; padding: 2px 4px; font-size: 10.5pt; }
QListWidget#history { background: transparent; border: none; outline: 0; }
QListWidget#history::item { padding: 7px 8px; border-radius: 8px; color: %(tx)s; }
QListWidget#history::item:selected { background: %(panel2)s; color: %(tx)s; }
QListWidget#history::item:hover:!selected { background: %(hover)s; }
QTableView { background: %(panel)s; border: 1px solid %(line)s; border-radius: 8px; gridline-color: %(line)s; }
QHeaderView::section { background: %(panel2)s; border: none; padding: 5px; color: %(mut)s; }
QTableView::item:selected { background: %(acc_bg)s; color: %(tx)s; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: %(line)s; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: %(faint)s; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar:horizontal { height: 0; }
QPlainTextEdit#codeEditor QScrollBar:horizontal, QPlainTextEdit#mono QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QPlainTextEdit#codeEditor QScrollBar::handle:horizontal, QPlainTextEdit#mono QScrollBar::handle:horizontal { background: %(faint)s; border-radius: 4px; min-width: 30px; }
QPlainTextEdit#codeEditor QScrollBar::handle:horizontal:hover, QPlainTextEdit#mono QScrollBar::handle:horizontal:hover { background: %(mut)s; }
QPlainTextEdit#codeEditor QScrollBar::add-line:horizontal, QPlainTextEdit#codeEditor QScrollBar::sub-line:horizontal,
QPlainTextEdit#mono QScrollBar::add-line:horizontal, QPlainTextEdit#mono QScrollBar::sub-line:horizontal { width: 0; }
QProgressBar { background: %(panel)s; border: 1px solid %(line)s; border-radius: 6px; text-align: center; height: 16px; }
QProgressBar::chunk { background: %(acc)s; border-radius: 5px; }
QToolTip { background: %(panel2)s; border: 1px solid %(line)s; color: %(tx)s; padding: 6px 9px; font-size: 9pt; }
QMenu { background: %(panel)s; border: 1px solid %(line)s; padding: 6px; }
QMenu::item { padding: 7px 26px 7px 10px; border-radius: 6px; }
QMenu::item:selected { background: %(hover)s; }
QMenu::item:disabled { color: %(faint)s; }
QMenu::separator { height: 1px; background: %(line)s; margin: 5px 8px; }
QMenu::indicator { width: 14px; height: 14px; }
QMenu::icon { padding-left: 6px; }
QFrame#userBubble { background: %(panel2)s; border-radius: 16px; }
QWidget#fileBar { background: %(bg)s; border-bottom: 1px solid %(line)s; }
QFrame#stepsBox { background: transparent; border: none; }
QWidget#stepHead { background: transparent; border-radius: 8px; }
QWidget#stepHead:hover { background: %(hover)s; }
QLabel#thinkPeek { color: %(faint)s; font-size: 9pt; font-style: italic; padding-left: 30px; }
QFrame#codeBlock { background: %(code)s; border: 1px solid %(line)s; border-radius: 10px; }
QWidget#codeHead { background: transparent; border: none; border-bottom: 1px solid %(line)s; }
QLabel#codeLang { color: %(faint)s; font-size: 8.5pt; }
QToolButton#codeBtn { color: %(mut)s; font-size: 8.5pt; padding: 3px 7px; border-radius: 6px; }
QToolButton#codeBtn:hover { background: %(hover)s; color: %(tx)s; }
QFrame#cmdRow { background: %(acc_bg)s; border: 1px solid %(acc_bg)s; border-radius: 10px; }
QFrame#cmdRow:hover { border-color: %(acc)s; }
QFrame#approval { background: %(panel)s; border-radius: 8px; }
QFrame#changesCard { background: transparent; border: 1px solid %(line)s; border-radius: 10px; }
QWidget#changeRow { background: transparent; border-radius: 6px; }
QWidget#changeRow:hover { background: %(hover)s; }
QFrame#queueBox { background: %(panel)s; border: 1px solid %(line)s; border-radius: 12px; }
QPlainTextEdit#mono { background: %(code)s; border: 1px solid %(line)s; border-radius: 8px; font-family: Consolas; font-size: 9.5pt; }
QPlainTextEdit#mono[kind="add"] { border-left: 3px solid %(ok)s; } QPlainTextEdit#mono[kind="del"] { border-left: 3px solid %(bad)s; }
QFrame#noteBox { background: %(panel)s; border-radius: 10px; }
QFrame#errBox { background: %(bad_bg)s; border: 1px solid %(bad)s; border-radius: 10px; }
QFrame#banner { background: %(warn_bg)s; border: 1px solid %(warn)s; border-radius: 10px; }
QFrame#banner QLabel { color: %(warn)s; }
QFrame#toast { background: %(panel2)s; border: 1px solid %(line)s; border-radius: 12px; }
QFrame#findBar { background: %(panel)s; border: none; border-bottom: 1px solid %(line)s; }
QFrame#planBox { background: %(panel)s; border: 1px solid %(line)s; border-radius: 12px; }
QLabel#badgeWarn { color: %(warn)s; font-size: 9pt; }
QLabel#badge { color: %(acc)s; background: %(acc_bg)s; border-radius: 8px; padding: 1px 7px; font-size: 8.5pt; }
QLabel#status[kind="ok"] { color: %(ok)s; } QLabel#status[kind="bad"] { color: %(bad)s; } QLabel#status[kind="run"] { color: %(warn)s; }
QLabel#avatar { background: %(acc_bg)s; color: %(acc)s; border-radius: 13px; font-weight: 600; font-size: 9pt; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator, QRadioButton::indicator { width: 16px; height: 16px; }
QDialog#settings { background: %(bg)s; }
QWidget#setSide { background: %(side)s; border-right: 1px solid %(line)s; }
QListWidget#setNav { background: transparent; border: none; outline: 0; }
QListWidget#setNav::item { padding: 7px 10px; margin: 1px 0; border-radius: 8px; color: %(mut)s; }
QListWidget#setNav::item:selected { background: %(acc_bg)s; color: %(tx)s; font-weight: 600; }
QListWidget#setNav::item:hover:!selected { background: %(hover)s; color: %(tx)s; }
QLabel#setTitle { font-size: 15pt; font-weight: 600; }
QLabel#setSub { color: %(mut)s; }
QLabel#setSection { color: %(mut)s; font-size: 9.5pt; font-weight: 600; padding: 0 4px; }
QFrame#setCard { background: %(panel)s; border: 1px solid %(line)s; border-radius: 12px; }
QFrame#setSep { background: %(line)s; border: none; min-height: 1px; max-height: 1px; }
QLabel#setLabel { color: %(tx)s; }
QLabel#setHelp { color: %(faint)s; font-size: 9pt; }
QFrame#setCard QLineEdit, QFrame#setCard QComboBox, QFrame#setCard QSpinBox, QFrame#setCard QDoubleSpinBox,
QFrame#setCard QPlainTextEdit { background: %(bg)s; }
QFrame#setCard QFrame#noteBox, QFrame#setCard QFrame#docCard { background: %(bg)s; border: 1px solid %(line)s; border-radius: 10px; }
QWidget#setFoot { border-top: 1px solid %(line)s; }
"""
# flechas de listas desplegables y campos numéricos y la marca de las casillas (imágenes teñidas con el color del tema)
QSS_ARROWS = """
QComboBox { padding-right: 26px; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; border: none; width: 26px; }
QComboBox::down-arrow { image: url(%(down)s); width: 10px; height: 10px; }
QComboBox::down-arrow:on { image: url(%(up)s); }
QSpinBox, QDoubleSpinBox { padding-left: 8px; padding-right: 24px; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 22px;
  border: none; border-top-right-radius: 8px; background: transparent; margin: 1px 1px 0 0; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 22px;
  border: none; border-bottom-right-radius: 8px; background: transparent; margin: 0 1px 1px 0; }
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover { background: %(hover)s; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url(%(up)s); width: 8px; height: 8px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url(%(down)s); width: 8px; height: 8px; }
QCheckBox::indicator { border: 1px solid %(faint)s; border-radius: 4px; background: transparent; }
QCheckBox::indicator:hover { border-color: %(acc)s; }
QCheckBox::indicator:checked { background: %(acc)s; border-color: %(acc)s; image: url(%(check)s); }
QCheckBox::indicator:disabled { border-color: %(line)s; }
"""
QSS_T = QSS_T.replace("'Segoe UI'", UI_FONT).replace("font-family: Consolas", "font-family: " + MONO_FONT)
QSS = QSS_T % C


class _Style(QProxyStyle):
    """Tooltips que aparecen antes y se quedan lo justo (los de Qt tardan casi un segundo)."""

    def styleHint(self, hint, option=None, widget=None, data=None):
        if hint == QStyle.SH_ToolTip_WakeUpDelay:
            return 380
        if hint == QStyle.SH_ToolTip_FallAsleepDelay:
            return 1600
        return super().styleHint(hint, option, widget, data)


# ---------------------------------------------------------------- ventanas emergentes con el diseño del programa
def _dwm(hwnd, attr, val):
    if not osys.WIN:
        return
    v = ctypes.c_int(val)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))


def _colorref(hexcol):
    h = hexcol.lstrip("#")
    return int(h[4:6], 16) << 16 | int(h[2:4], 16) << 8 | int(h[0:2], 16)   # 0x00BBGGRR


def titlebar_colors(w):
    """Barra de titulo nativa con los colores del tema (Windows 11), para dialogos."""
    if os.name != "nt":
        return
    try:
        hwnd = int(w.winId())
        _dwm(hwnd, 20, 1 if MODE == "dark" else 0)      # modo oscuro
        _dwm(hwnd, 35, _colorref(C["bg"]))              # color de la barra
        _dwm(hwnd, 36, _colorref(C["tx"]))              # color del texto
        _dwm(hwnd, 34, _colorref(C["line"]))            # borde
    except Exception:
        pass


def rounded(w, small=False):
    """Esquinas redondeadas y sombra nativas (Windows 11) para menus, desplegables y tooltips."""
    if os.name != "nt":
        return
    try:
        _dwm(int(w.winId()), 33, 3 if small else 2)    # DWMWA_WINDOW_CORNER_PREFERENCE: redondeado / pequeño
    except Exception:
        pass


def _calm_wheel(obj, t, e):
    """Girar la rueda para bajar la página cambiaba el ajuste que quedara debajo del ratón. Las listas desplegables ya no
    cambian con la rueda (se eligen abriéndolas) y los números, solo después de pulsar en ellos; si no, baja la página.
    Devuelve True si la rueda no es para ese control."""
    if t == QEvent.Polish:
        if isinstance(obj, (QComboBox, QAbstractSpinBox)) and obj.focusPolicy() == Qt.WheelFocus:
            obj.setFocusPolicy(Qt.StrongFocus)           # tampoco se quedan con el teclado al pasar la rueda por encima
            box = obj.findChild(QLineEdit) if isinstance(obj, QAbstractSpinBox) else None
            if box is not None:                          # el número, separado del borde (la hoja de estilos no llega hasta él)
                box.setTextMargins(8, 0, 0, 0)
    elif t == QEvent.MouseButtonPress:
        spin = obj if isinstance(obj, QAbstractSpinBox) else obj.parent() if isinstance(obj, QLineEdit) else None
        if isinstance(spin, QAbstractSpinBox):
            spin._clicked = True
    elif t == QEvent.FocusOut:
        if isinstance(obj, QAbstractSpinBox):
            obj._clicked = False
    elif isinstance(obj, QComboBox) or (isinstance(obj, QAbstractSpinBox) and not (obj.hasFocus() and getattr(obj, "_clicked", False))):
        e.ignore()                                       # sin aceptar, Qt se lo da al de detrás: la página
        return True
    return False


_WHEEL = (QEvent.Wheel, QEvent.Polish, QEvent.MouseButtonPress, QEvent.FocusOut)


class _Ring(QFocusFrame):
    """El borde verde del botón que tiene el teclado. Solo se enseña si se llegó a él con el teclado (Tab): tras un clic, un
    marco alrededor sobraría. Va por encima, así que nada cambia de tamaño al aparecer."""

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(C["acc"]), 2))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 7, 7)


_ring = []
_KEYS = (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)


def _show_ring(obj, on):
    try:
        if on:
            if not _ring or not isValid(_ring[0]):       # se destruye con la ventana en la que estaba
                _ring[:] = [_Ring(obj.window())]
            _ring[0].setWidget(obj)
        elif _ring and isValid(_ring[0]) and _ring[0].widget() is obj:
            _ring[0].setWidget(None)
            _ring[0].hide()
    except RuntimeError:
        _ring.clear()


def _name(obj):
    """Nombre para los lectores de pantalla de lo que no lleva texto: el de su aviso flotante (botones de solo icono) o el de su
    texto de ejemplo (casillas). Si alguien ya le puso uno, se respeta."""
    if isinstance(obj, QAbstractButton):
        if obj.text():
            return
        text = obj.toolTip()
    elif isinstance(obj, (QLineEdit, QPlainTextEdit, QTextEdit)):
        text = obj.placeholderText()
    else:
        return
    text = re.sub(r"<[^>]+>", " ", text.split("  ·  ")[0]).strip().split("\n")[0]
    now = obj.accessibleName()
    if text and text != now and (not now or now == obj.property("autoName")):
        obj.setProperty("autoName", text)
        obj.setAccessibleName(text)


class _Polisher(QObject):
    def eventFilter(self, obj, e):
        t = e.type()
        if t in _WHEEL and _calm_wheel(obj, t, e):
            return True
        if t in _FOCUS:
            if t != QEvent.FocusOut:
                _name(obj)
            if isinstance(obj, QAbstractButton) and t in (QEvent.FocusIn, QEvent.FocusOut):
                _show_ring(obj, t == QEvent.FocusIn and e.reason() in _KEYS)
        if t == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow():
            cls = obj.metaObject().className()
            if cls in ("QMenu", "QComboBoxPrivateContainer"):
                rounded(obj)
            elif cls == "QTipLabel":
                rounded(obj, small=True)
            elif obj.inherits("QDialog") and not getattr(obj, "_titled", False):
                obj._titled = True
                titlebar_colors(obj)
        return False


_polisher = None
_FOCUS = {QEvent.FocusIn, QEvent.FocusOut, QEvent.ToolTipChange, QEvent.Show}


def resolve(name):
    if name in PALETTES:
        return name
    try:
        if QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Light:
            return "light"
    except Exception:
        pass
    return "dark"


def _arrow_files():
    """Iconos teñidos para la hoja de estilos (que solo admite archivos): flecha abajo/arriba y la marca de las casillas."""
    d = os.path.join(paths.DATA, "tema")
    os.makedirs(d, exist_ok=True)
    out = {}
    for key, name, col in (("down", "ui_chevron_abajo", C["mut"]), ("up", "ui_chevron_arriba", C["mut"]), ("check", "ui_check", C["on_acc"])):
        p = os.path.join(d, "%s_%s.png" % (key, col.lstrip("#")))
        if not os.path.isfile(p):
            pix(name, col, 32).save(p)
        out[key] = p.replace("\\", "/")
    return out


def apply(app, name="system", scale=100):
    """Aplica el tema (system | dark | light) y el tamaño de texto (%): estilo, paleta, hoja de estilos y pulido de ventanas."""
    global QSS, MODE, _polisher
    MODE = resolve(name)
    C.clear()
    C.update(PALETTES[MODE])
    f = max(0.7, min(1.6, (scale or 100) / 100.0))
    QSS = _PT.sub(lambda m: "%.1fpt" % (float(m.group(1)) * f), QSS_T % C)
    SCALE[0] = f
    _cache.clear()
    try:
        QSS += QSS_ARROWS % dict(C, **_arrow_files())
    except Exception:
        pass                                   # sin carpeta de datos escribible: flechas de Qt por defecto
    app.setStyle(_Style("Fusion"))
    pal = QPalette()
    for role, col in ((QPalette.Window, C["bg"]), (QPalette.WindowText, C["tx"]), (QPalette.Base, C["panel"]), (QPalette.AlternateBase, C["panel2"]),
                      (QPalette.Text, C["tx"]), (QPalette.Button, C["panel"]), (QPalette.ButtonText, C["tx"]), (QPalette.Highlight, C["acc"]),
                      (QPalette.HighlightedText, C["on_acc"]), (QPalette.ToolTipBase, C["panel2"]), (QPalette.ToolTipText, C["tx"]),
                      (QPalette.PlaceholderText, C["faint"]), (QPalette.Link, C["acc"])):
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    app.setStyleSheet(QSS)
    if _polisher is None:
        _polisher = _Polisher(app)
        app.installEventFilter(_polisher)
    return MODE


def restyle(w):
    w.style().unpolish(w)
    w.style().polish(w)


# ---------------------------------------------------------------- cambiar de tema o de letra con todo abierto
_made = {}                    # imagen teñida (su cacheKey) -> (icono, papel del color, tamaño): para volver a teñirla


def _role(color):
    """Qué papel tiene un color en el tema de ahora («mut», «acc»…), o el color mismo si no es del tema."""
    return next((k for k, v in C.items() if v == color), color)


def retheme(app, name="system", scale=100):
    """Cambia el tema y la letra de lo que ya está abierto: hoja general, estilos escritos a mano, iconos e imágenes.

    Antes se creaba otra ventana entera: se perdían las pestañas del editor, lo que estabas escribiendo, las webs abiertas y
    la terminal, y la ventana vieja seguía viva por detrás con sus temporizadores."""
    from PySide6.QtWidgets import QAbstractButton, QLabel
    old, f0, made = dict(C), SCALE[0], dict(_made)
    _made.clear()
    apply(app, name, scale)
    ratio = SCALE[0] / f0
    swap = {}
    for k, v in old.items():
        if k not in ("on_acc", "on_send"):               # (blanco puro: también lo usa lo que no es del tema)
            swap.setdefault(v.lower(), C[k])
    rx = re.compile("|".join(re.escape(v) for v in swap), re.I)

    def fix(style):
        style = rx.sub(lambda m: swap[m.group(0).lower()], style)
        return _PT.sub(lambda m: "%.1fpt" % (float(m.group(1)) * ratio), style) if abs(ratio - 1) > 0.001 else style

    def again(key, fn):
        ico, role, size = made[key]
        return fn(ico, C.get(role, role), size)
    for w in app.allWidgets():
        try:
            s = w.styleSheet()
            if s:
                n = fix(s)
                if n != s:
                    w.setStyleSheet(n)
            if isinstance(w, QAbstractButton) and w.icon().cacheKey() in made:
                w.setIcon(again(w.icon().cacheKey(), icon))
            elif isinstance(w, QLabel) and not w.pixmap().isNull() and w.pixmap().cacheKey() in made:
                w.setPixmap(again(w.pixmap().cacheKey(), pix))
            for a in QWidget.actions(w):
                if a.icon().cacheKey() in made:
                    a.setIcon(again(a.icon().cacheKey(), icon))
        except RuntimeError:                             # se borró mientras se recorrían
            pass
    for w in app.allWidgets():                           # y las piezas que dibujan con colores guardados se rehacen solas
        fn = getattr(w, "retheme", None)
        if callable(fn):
            try:
                fn()
            except RuntimeError:
                pass
    return MODE


_MIRROR = {"ui_chevron_izquierda": "ui_chevron_derecha"}         # iconos que son otro visto en un espejo


def pix(name, color=None, size=18):
    """Glifo de assets/icons/<name>.png teñido del color indicado (los originales son blancos)."""
    key = (name, color or C["tx"], size)
    if key in _cache:
        return _cache[key]
    src = QPixmap(os.path.join(ICON_DIR, _MIRROR.get(name, name) + ".png"))
    if src.isNull():
        return QPixmap()
    if name in _MIRROR:
        src = src.transformed(QTransform().scale(-1, 1))
    dpr = 2.0
    src = src.scaled(int(size * dpr), int(size * dpr), Qt.KeepAspectRatio, Qt.SmoothTransformation)
    out = QPixmap(src.size())
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.drawPixmap(0, 0, src)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)
    p.fillRect(out.rect(), QColor(key[1]))
    p.end()
    out.setDevicePixelRatio(dpr)
    _cache[key] = out
    _made[out.cacheKey()] = (name, _role(key[1]), size)
    return out


def icon(name, color=None, size=18):
    key = ("icono", name, color or C["tx"], size)
    if key not in _cache:                                # el mismo para todos: «sync» los pide a cada momento
        _cache[key] = ic = QIcon(pix(name, color, size))
        _made[ic.cacheKey()] = (name, _role(key[2]), size)
    return _cache[key]


def logo(size):
    """Logo de Jayth (assets/logo.svg) como imagen nítida del tamaño pedido."""
    key = ("__logo__", size)
    if key in _cache:
        return _cache[key]
    from PySide6.QtSvg import QSvgRenderer
    dpr = 2.0
    img = QImage(int(size * dpr), int(size * dpr), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(LOGO).render(p, QRectF(0, 0, img.width(), img.height()))
    p.end()
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    _cache[key] = pm
    return pm


def make_icon():
    ic = QIcon()
    for s in (16, 20, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(logo(s))
    return ic
