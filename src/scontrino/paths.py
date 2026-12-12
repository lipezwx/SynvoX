"""Where the app reads assets from and writes user data to."""
import os
import sys


def resource_dir():
    """Folder holding bundled assets (works from source and from a PyInstaller build)."""
    if getattr(sys, "frozen", False):
        return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)),
                            "scontrino", "assets")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def asset(name):
    return os.path.join(resource_dir(), name)


def _base():
    if os.name == "nt":
        return os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support")
    return os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")


def data_dir():
    """Per-user writable folder (an installed app must not write into Program Files).
    Scontrino was called Synvox before 2.0: on the first run its books, settings and learned
    categories are copied over once, so nobody loses a bill in the rename."""
    path = os.path.join(_base(), "Scontrino")
    first = not os.path.isdir(path)
    os.makedirs(path, exist_ok=True)
    if first:
        migrate_legacy(path)
    return path


def migrate_legacy(path):
    import shutil
    old = os.path.join(_base(), "Synvox", "InvoiceExtractor")
    if not os.path.isdir(old):
        return False
    for name in os.listdir(old):
        src, dst = os.path.join(old, name), os.path.join(path, name)
        if os.path.exists(dst):
            continue
        try:
            (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, dst)
        except OSError:
            pass
    return True


def logs_dir():
    return os.path.join(data_dir(), "logs")


def default_export_path():
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    folder = docs if os.path.isdir(docs) else os.path.expanduser("~")
    return os.path.join(folder, "Contas_a_Pagar.xlsx")
