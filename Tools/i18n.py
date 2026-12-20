"""Interface language for the toolkit.

The language is taken, in this order, from:
  1. the EAIT_LANG environment variable (set by Launcher.bat);
  2. the file Tools/lang.txt (written by the "L" item of the launcher menu);
  3. the Windows display language;
  4. English as the fallback.

Russian is the source language: strings in the code are Russian and serve as keys.
Translations live in Tools/i18n_data.py: STRINGS = {"Russian text": {"en": ..., "de": ...}}.
(A .py module, so the existing Updater, which copies Tools/*.py, delivers it too.)
A string without a translation is shown in English, and failing that in Russian.
"""
import os
import sys

# A real console prints any script; redirected output (pipe/file) uses the ANSI code page,
# where e.g. Chinese or "ñ" would crash print(). Replace unprintable characters instead.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
from pathlib import Path

SUPPORTED = ("ru", "en", "de", "es", "it", "fr", "zh")
NAMES = {
    "ru": "Русский", "en": "English", "de": "Deutsch", "es": "Español",
    "it": "Italiano", "fr": "Français", "zh": "简体中文",
}
_DIR = Path(__file__).resolve().parent
_LANG_FILE = _DIR / "lang.txt"

# Windows primary language IDs (low 10 bits of LANGID)
_WIN_PRIMARY = {0x19: "ru", 0x09: "en", 0x07: "de", 0x0A: "es", 0x10: "it", 0x0C: "fr", 0x04: "zh"}


def _system_lang():
    try:
        import ctypes
        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return _WIN_PRIMARY.get(langid & 0x3FF)
    except Exception:
        pass
    try:
        import locale
        code = (locale.getlocale()[0] or "")[:2].lower()
        return code if code in SUPPORTED else None
    except Exception:
        return None


def _saved_lang():
    try:
        code = _LANG_FILE.read_text(encoding="utf-8").strip().lower()
        return code if code in SUPPORTED else None
    except OSError:
        return None


def detect():
    env = (os.environ.get("EAIT_LANG") or "").strip().lower()
    if env in SUPPORTED:
        return env
    return _saved_lang() or _system_lang() or "en"


def save(code):
    """Remember a manual choice; 'auto' (or empty) returns to the Windows language."""
    code = (code or "").strip().lower()
    if code in ("", "auto"):
        try:
            _LANG_FILE.unlink()
        except OSError:
            pass
    elif code in SUPPORTED:
        _LANG_FILE.write_text(code, encoding="utf-8")


try:
    from i18n_data import STRINGS
except ImportError:
    STRINGS = {}

LANG = detect()


def _(text):
    """Translate a Russian source string into the interface language."""
    if LANG == "ru":
        return text
    row = STRINGS.get(text)
    if not row:
        return text
    return row.get(LANG) or row.get("en") or text


tr = _


# Yes/no answers accepted in any interface language (plus Russian and English always).
YES = {"y", "yes", "д", "да", "j", "ja", "s", "si", "sí", "o", "oui", "是", "好"}
NO = {"n", "no", "н", "нет", "nein", "non", "否", "不"}


def is_yes(answer):
    return (answer or "").strip().lower() in YES


def is_no(answer):
    return (answer or "").strip().lower() in NO


def choose():
    """Menu item L of Launcher.bat: pick the interface language and remember it."""
    codes = list(SUPPORTED)
    print()
    print("  0 - Auto (Windows)")
    for i, code in enumerate(codes, 1):
        mark = "  <" if code == LANG else ""
        print(f"  {i} - {NAMES[code]}{mark}")
    print()
    try:
        answer = input("> ").strip()
    except EOFError:
        return
    if answer == "0":
        save("auto")
    elif answer.isdigit() and 1 <= int(answer) <= len(codes):
        save(codes[int(answer) - 1])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "choose":
        choose()
    else:
        print(LANG)
