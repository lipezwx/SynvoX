"""
Synvox visual identity: design tokens + the Qt stylesheet.

Palette (v1.4, monochrome):
    Ink     #0B100E  near-black green, the canvas
    Mist    #E8EDE7  cool off-white, the single "light" colour (kept under the name CREAM)
    Sage    #86B596  the one accent: focus, "on" states, live AI. Used sparingly.
Everything else is derived from Ink and Mist so the UI stays monochrome, with a faint green cast.

Like Raining Md, the neutral steps (panel, line, muted...) are plain mixes of Ink and Cream,
so a new surface can never drift off-brand. Forest is the one Synvox-only accent: it tints
the ambient glow behind the glass surfaces.

Design language: iOS-like. Big type, generous spacing, pill shapes, translucent "glass" surfaces.
"""
import os

from PySide6.QtGui import QColor, QFont

from . import paths

# ---- core palette -------------------------------------------------
INK = QColor("#0B100E")          # window / canvas
CREAM = QColor("#E8EDE7")        # "mist": text, icons, primary button
CREAM_HI = QColor("#F7FAF5")     # hover state for light surfaces
CREAM_DIM = QColor("#B9C4BB")    # pressed / secondary light
SAGE = QColor("#86B596")         # the single accent: on-states, focus, AI
SAGE_DIM = QColor("#4E7A5E")

# ---- derived surfaces --------------------------------------------
SURFACE = QColor("#121915")      # cards, popups
SURFACE_HI = QColor("#19221D")   # raised surface
FOREST = QColor("#1F3A2B")       # ambient glow (subtle green)
FOREST_DEEP = QColor("#122019")  # deep glow


def mix(a, b, t):
    """Blend colour a towards b by t (0..1), same recipe as Raining Md's Theme."""
    return QColor(round(a.red() + (b.red() - a.red()) * t),
                  round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t))


# ---- tonal ramp (Ink -> Cream), borrowed from Raining Md ----------
PANEL = mix(INK, CREAM, 0.05)    # resting cards
PANEL2 = mix(INK, CREAM, 0.09)   # raised cards
HOVER = mix(INK, CREAM, 0.10)
PRESS = mix(INK, CREAM, 0.17)
LINE = mix(INK, CREAM, 0.18)     # hairlines
DIM = mix(INK, CREAM, 0.38)
MUTED = mix(INK, CREAM, 0.64)    # captions, placeholders (1.7: brighter, ≥ 4.5:1 on cards)
SOFT = mix(INK, CREAM, 0.86)     # secondary text

# ---- feedback -----------------------------------------------------
DANGER = QColor("#E0785A")       # warm terracotta, readable on ink

# ---- type scale (px) ---------------------------------------------
# Every size below (and every literal size passed to font()) is multiplied by UI_SCALE, so the
# whole app grows or shrinks in one place. 1.12 = the 1.6 "bigger type" pass.
UI_SCALE = 1.2
T_LARGE = 40      # screen title
T_TITLE = 24      # card titles, counts
T_BODY = 16       # inputs, buttons, table
T_CAPTION = 13    # hints, column headers


def px(v):
    """A design size (px at scale 1) at the current UI scale."""
    return round(v * UI_SCALE)


# ---- shape --------------------------------------------------------
# 1.7: soft rectangles instead of pills. One small radius family keeps it calm and modern.
R_WIN = 22        # window corners
R_CARD = 18       # cards, panels, sheets
R_BTN = 10        # buttons, fields, segmented controls
R_FIELD = R_BTN
FIELD_H = 46
BTN_H = 44

# Inter (SIL OFL, bundled in assets/) on every OS, so Windows, macOS and Linux look the same.
# The system faces are only a fallback if the bundled files can't be loaded.
FONT_FAMILIES = ["Inter", "SF Pro Text", "Segoe UI Variable Text", "Segoe UI", "Helvetica Neue", "Arial"]
INTER_FILES = ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf", "Inter-Bold.ttf")
_ui_loaded = False


def _load_ui_font():
    """Register the bundled Inter faces once a QApplication exists."""
    global _ui_loaded
    from PySide6.QtGui import QGuiApplication
    if _ui_loaded or QGuiApplication.instance() is None:
        return
    from PySide6.QtGui import QFontDatabase
    for name in INTER_FILES:
        QFontDatabase.addApplicationFont(paths.asset(name))
    _ui_loaded = True


def rgba(color, alpha):
    """QColor with a 0-255 alpha."""
    c = QColor(color)
    c.setAlpha(int(alpha))
    return c


def css(color, alpha=1.0):
    """CSS rgba() string from a QColor and a 0-1 alpha."""
    return f"rgba({color.red()},{color.green()},{color.blue()},{alpha})"


HAND_FALLBACK = ["Segoe Print", "Bradley Hand", "Noteworthy", "Comic Neue"]
_hand_family = None


def hand_font(size):
    """Handwriting face for the welcome screen: Caveat (SIL OFL, bundled in assets/).
    Loaded on first use, because the font database needs a running QApplication."""
    global _hand_family
    if _hand_family is None:
        from PySide6.QtGui import QFontDatabase
        fid = QFontDatabase.addApplicationFont(paths.asset("Caveat-SemiBold.ttf"))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        _hand_family = fams[0] if fams else ""
    fams = ([_hand_family] if _hand_family else []) + HAND_FALLBACK
    return font(size, QFont.DemiBold, fams)


def font(size, weight=QFont.Normal, families=FONT_FAMILIES):
    _load_ui_font()
    f = QFont()
    f.setFamilies(families)
    f.setPixelSize(px(size))
    f.setWeight(weight)
    f.setHintingPreference(QFont.PreferNoHinting)        # keeps Inter's shapes on Windows
    try:                                                 # tabular figures: amounts line up
        f.setFeature(QFont.Tag("tnum"), 1)
        f.setFeature(QFont.Tag("cv11"), 1)               # single-storey a: calmer, more modern
    except (AttributeError, TypeError):                  # Qt < 6.7
        pass
    return f


CHEVRON = paths.asset("chevron.png").replace(os.sep, "/")

STYLE = f"""
QToolTip {{
    background: {SURFACE_HI.name()}; color: {CREAM.name()};
    border: 1px solid {LINE.name()}; border-radius: 8px; padding: 6px 10px;
}}
QLabel {{ background: transparent; }}

QLineEdit, QComboBox {{
    background: {css(CREAM, 0.07)};
    color: {CREAM.name()};
    border: 1px solid {css(CREAM, 0.14)};
    border-radius: {R_FIELD}px;
    padding: 0 14px;
    min-height: {FIELD_H - 2}px;
    font-size: {px(T_BODY)}px;
    selection-background-color: {SAGE.name()};
    selection-color: {INK.name()};
}}
QLineEdit:hover, QComboBox:hover {{ background: {css(CREAM, 0.10)}; }}
QLineEdit:focus, QComboBox:focus {{
    background: {css(CREAM, 0.10)};
    border: 2px solid {css(SAGE, 0.85)};
    padding: 0 13px;
}}
QLineEdit#amount {{
    font-size: {px(30)}px; font-weight: 700; border-radius: 12px; padding: 0 16px; min-height: 64px;
}}
QLineEdit#amount:focus {{ padding: 0 15px; min-height: 62px; }}
QComboBox::drop-down {{ border: none; width: 40px; }}
QComboBox::down-arrow {{ image: url({CHEVRON}); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE_HI.name()}; color: {CREAM.name()};
    border: 1px solid {LINE.name()}; border-radius: 12px;
    padding: 6px; outline: 0;
    selection-background-color: {css(CREAM, 0.16)}; selection-color: {CREAM_HI.name()};
}}

QMenu {{
    background: {SURFACE_HI.name()}; color: {CREAM.name()};
    border: 1px solid {LINE.name()}; border-radius: 12px; padding: 6px;
    font-size: {px(T_BODY)}px;
}}
QMenu::item {{ padding: 8px 24px 8px 14px; border-radius: 8px; }}
QMenu::item:selected {{ background: {css(CREAM, 0.12)}; color: {CREAM_HI.name()}; }}
QMenu::item:disabled {{ color: {MUTED.name()}; }}
QMenu::separator {{ height: 1px; background: {LINE.name()}; margin: 6px 10px; }}

QTableWidget {{
    background: transparent;
    alternate-background-color: transparent;
    color: {CREAM.name()};
    border: none;
    gridline-color: transparent;
    outline: 0;
    selection-background-color: {css(CREAM, 0.14)};
    selection-color: {CREAM_HI.name()};
}}
QTableWidget::item {{ padding: 0 12px; }}
QTableWidget QLineEdit {{
    border-radius: 12px; padding: 0 10px; min-height: 38px; font-size: {px(T_BODY)}px;
}}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{
    background: transparent; color: {MUTED.name()}; border: none;
    border-bottom: 1px solid {css(CREAM, 0.14)};
    padding: 0 12px; font-size: {px(T_CAPTION)}px; font-weight: 600;
}}
QTableCornerButton::section {{ background: transparent; border: none; }}

QScrollBar:horizontal, QScrollBar:vertical {{ background: transparent; border: none; margin: 0; }}
QScrollBar:horizontal {{ height: 12px; }} QScrollBar:vertical {{ width: 12px; }}
QScrollBar::handle {{
    background: {css(CREAM, 0.22)}; border-radius: 3px; min-width: 40px; min-height: 40px; margin: 3px;
}}
QScrollBar::handle:hover {{ background: {css(CREAM, 0.5)}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    background: none; border: none;
}}
"""
