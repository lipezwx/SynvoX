"""
Scontrino speaks Brazilian Portuguese and English. No GUI code here.

    from .i18n import tr, trn
    tr("Bills")                                  -> "Contas" (pt) / "Bills" (en)
    tr("{n} selected", n=3)                      -> "3 selecionadas"
    trn("{n} bill", "{n} bills", n)              -> plural by count

The English text is the key, so the code stays readable and a missing translation simply shows
English. The language is chosen on the welcome screen (or in Settings) and saved in lang.txt in
the user data folder. Values stored in the books (categories, statuses) stay in English and are
translated only for display, so a book can be opened in either language.
"""
import os

from . import paths
from .i18n_pt import PT

LANGS = {"pt": "Português (Brasil)", "en": "English"}
_state = {"lang": None}


def _file():
    return os.path.join(paths.data_dir(), "lang.txt")


def saved():
    """The saved language, or None on the first run."""
    try:
        with open(_file(), encoding="utf-8") as f:
            code = f.read().strip()
        return code if code in LANGS else None
    except OSError:
        return None


def system_default():
    """pt when the computer is set to Portuguese, else en (only a hint for the first screen)."""
    try:
        from PySide6.QtCore import QLocale
        return "pt" if QLocale.system().name().lower().startswith("pt") else "en"
    except Exception:
        return "en"


def lang():
    if _state["lang"] is None:
        _state["lang"] = saved() or system_default()
    return _state["lang"]


def set_lang(code, persist=True):
    if code not in LANGS:
        raise ValueError(code)
    _state["lang"] = code
    if persist:
        try:
            with open(_file(), "w", encoding="utf-8") as f:
                f.write(code)
        except OSError:
            pass


def tr(text, **kw):
    out = PT.get(text, text) if lang() == "pt" else text
    return out.format(**kw) if kw else out


def trc(ctx, text, **kw):
    """tr() with a context, for one English word that needs two translations
    ('Paid' as a bill's status is 'Paga'; as a filter over many bills it is 'Pagas')."""
    if lang() == "pt" and f"{ctx}|{text}" in PT:
        out = PT[f"{ctx}|{text}"]
        return out.format(**kw) if kw else out
    return tr(text, **kw)


def trn(one, many, n, **kw):
    return tr(one if n == 1 else many, n=n, **kw)


DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]


def day_name(i):
    return tr(DAYS[i])


def month_name(i):
    """i = 1..12"""
    return tr(MONTHS[i - 1])


def long_date(d):
    """'Monday, 7 December' / 'Segunda-feira, 7 de dezembro'."""
    if lang() == "pt":
        return f"{day_name(d.weekday())}, {d.day} de {month_name(d.month).lower()}"
    return f"{day_name(d.weekday())}, {d.day} {month_name(d.month)}"
