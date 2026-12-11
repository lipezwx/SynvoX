"""
Scontrino visual identity: design tokens + the Qt stylesheet.

Palette (2.0, "a café in Parma at night"):
    Nero     #0E0D0C  warm near-black, the canvas
    Panna    #EFEAE0  cream: text, icons, the primary button (kept under the name CREAM)
    Oro      #CDB07A  brass: the brand accent. Handwriting, swashes, focus, the AI.
    Salvia   #8DB39A  sage: money in, "on" states. Used sparingly (it was the whole app in 1.x).
    Rosso    #D9694E  terracotta: overdue and missing data only.
Salvia, Panna and Rosso together are a quiet tricolore; the logo carries it as a tiny rule.

The neutral steps (panel, line, muted...) are plain mixes of Nero and Panna, so a new surface can
never drift off-brand. The ambient glow is espresso and brass with only a hint of olive.

Design language: big type, generous spacing, pill shapes, translucent acrylic surfaces, Bodoni for
the few words that should feel printed, Great Vibes for the few that should feel handwritten.
"""
import os

from PySide6.QtGui import QColor, QFont

from . import paths

# ---- core palette -------------------------------------------------
INK = QColor("#0E0D0C")          # nero: window / canvas
CREAM = QColor("#EFEAE0")        # panna: text, icons, primary button
CREAM_HI = QColor("#FBF8F1")     # hover state for light surfaces
CREAM_DIM = QColor("#C9C3B6")    # pressed / secondary light
ORO = QColor("#CDB07A")          # brass: the brand accent
ORO_HI = QColor("#E2C995")
ORO_DIM = QColor("#8C7650")
SAGE = QColor("#8DB39A")         # salvia: money in, on-states
SAGE_DIM = QColor("#55745F")
DANGER = QColor("#D9694E")       # rosso: overdue, missing data
AMBER = QColor("#E0A85A")        # "please double-check": low-confidence values

# ---- derived surfaces --------------------------------------------
SURFACE = QColor("#171513")      # cards, popups
SURFACE_HI = QColor("#201D1A")   # raised surface
FOREST = QColor("#2B2219")       # ambient glow: espresso (name kept from 1.x)
FOREST_DEEP = QColor("#17130F")  # deep glow
OLIVE = QColor("#1E2A22")        # the last hint of green in the backdrop


def mix(a, b, t):
    """Blend colour a towards b by t (0..1)."""
    return QColor(round(a.red() + (b.red() - a.red()) * t),
                  round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t))


# ---- tonal ramp (Nero -> Panna) -----------------------------------
PANEL = mix(INK, CREAM, 0.05)    # resting cards
PANEL2 = mix(INK, CREAM, 0.09)   # raised cards
HOVER = mix(INK, CREAM, 0.10)
PRESS = mix(INK, CREAM, 0.17)
LINE = mix(INK, CREAM, 0.15)     # hairlines
DIM = mix(INK, CREAM, 0.30)
MUTED = mix(INK, CREAM, 0.50)    # captions, placeholders
SOFT = mix(INK, CREAM, 0.74)     # secondary text

# ---- type scale (px) ---------------------------------------------
UI_SCALE = 1.12
T_LARGE = 40      # screen title
T_TITLE = 24      # card titles, counts
T_BODY = 16       # inputs, buttons, table
T_CAPTION = 13    # hints, column headers


def px(v):
    """A design size (px at scale 1) at the current UI scale."""
    return round(v * UI_SCALE)


# ---- shape --------------------------------------------------------
R_CARD = 28
FIELD_H = 52
R_FIELD = FIELD_H // 2    # a pill
BTN_H = 50

FONT_FAMILIES = ["SF Pro Display", "Segoe UI Variable Display", "Segoe UI", "Inter",
                 "Helvetica Neue", "Arial"]

# ---- motion ---------------------------------------------------------
# One switch for everyone who prefers a calmer screen (Settings > Reduce motion): entrances,
# stamps and count-ups become instant; hover feedback stays.
MOTION = {"reduced": False}


def ms(duration):
    """An animation length, or 0 when motion is reduced."""
    return 0 if MOTION["reduced"] else int(duration)


def rgba(color, alpha):
    """QColor with a 0-255 alpha."""
    c = QColor(color)
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def css(color, alpha=1.0):
    """CSS rgba() string from a QColor and a 0-1 alpha."""
    return f"rgba({color.red()},{color.green()},{color.blue()},{alpha})"


_families = {}


def _family(file, fallback):
    if file not in _families:
        from PySide6.QtGui import QFontDatabase
        fid = QFontDatabase.addApplicationFont(paths.asset(file))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        _families[file] = fams[0] if fams else ""
    fam = _families[file]
    return ([fam] if fam else []) + fallback


HAND_FALLBACK = ["Segoe Script", "Snell Roundhand", "Apple Chancery", "URW Chancery L", "cursive"]
SERIF_FALLBACK = ["Bodoni 72", "Bodoni MT", "Didot", "Playfair Display", "Georgia", "serif"]
HAND_SCALE = 1.32       # Great Vibes has a small x-height: same visual size as the old Caveat


def hand_font(size):
    """Fine handwriting (Great Vibes, SIL OFL, bundled): greetings, dates, card titles.
    Loaded on first use, because the font database needs a running QApplication."""
    return font(size * HAND_SCALE, QFont.Normal, _family("GreatVibes-Regular.ttf", HAND_FALLBACK))


def serif_font(size, italic=False):
    """Bodoni Moda (SIL OFL, bundled): the wordmark and the big screen titles."""
    if italic:
        f = font(size, QFont.Medium, _family("BodoniModa-Italic.ttf", SERIF_FALLBACK))
        f.setItalic(True)
        return f
    return font(size, QFont.DemiBold, _family("BodoniModa-SemiBold.ttf", SERIF_FALLBACK))


def font(size, weight=QFont.Normal, families=FONT_FAMILIES):
    f = QFont()
    f.setFamilies(families)
    f.setPixelSize(px(size))
    f.setWeight(weight)
    return f


CHEVRON = paths.asset("chevron.png").replace(os.sep, "/")

STYLE = f"""
QToolTip {{
    background: {SURFACE_HI.name()}; color: {CREAM.name()};
    border: 1px solid {LINE.name()}; border-radius: 10px; padding: 6px 10px;
}}
QLabel {{ background: transparent; }}

QLineEdit, QComboBox {{
    background: {css(CREAM, 0.07)};
    color: {CREAM.name()};
    border: 1px solid {css(CREAM, 0.14)};
    border-radius: {R_FIELD}px;
    padding: 0 20px;
    min-height: {FIELD_H - 2}px;
    font-size: {px(T_BODY)}px;
    selection-background-color: {ORO.name()};
    selection-color: {INK.name()};
}}
QLineEdit:hover, QComboBox:hover {{ background: {css(CREAM, 0.10)}; }}
QLineEdit:focus, QComboBox:focus {{
    background: {css(CREAM, 0.10)};
    border: 2px solid {css(ORO, 0.85)};
    padding: 0 19px;
}}
QLineEdit#amount {{
    font-size: {px(30)}px; font-weight: 700; border-radius: 36px; padding: 0 24px; min-height: 70px;
}}
QLineEdit#amount:focus {{ padding: 0 23px; min-height: 68px; }}
QComboBox::drop-down {{ border: none; width: 40px; }}
QComboBox::down-arrow {{ image: url({CHEVRON}); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE_HI.name()}; color: {CREAM.name()};
    border: 1px solid {LINE.name()}; border-radius: 16px;
    padding: 6px; outline: 0;
    selection-background-color: {css(CREAM, 0.16)}; selection-color: {CREAM_HI.name()};
}}

QMenu {{
    background: {SURFACE_HI.name()}; color: {CREAM.name()};
    border: 1px solid {LINE.name()}; border-radius: 16px; padding: 8px;
    font-size: {px(T_BODY)}px;
}}
QMenu::item {{ padding: 9px 26px 9px 18px; border-radius: 10px; }}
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
QScrollBar::handle:hover {{ background: {css(ORO, 0.6)}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    background: none; border: none;
}}
QScrollArea {{ background: transparent; }}
"""
