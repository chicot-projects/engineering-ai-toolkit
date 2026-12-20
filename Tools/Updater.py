"""Проверка и установка обновлений набора с GitHub.

  python Updater.py check   — тихо (таймаут 3 с) узнаёт последнюю версию; если она новее
                              установленной, печатает строку для меню. Нет сети — молчит.
  python Updater.py update  — по явному запросу скачивает архив этой версии и заменяет
                              только скрипты (Launcher.bat, Tools/*.py, *.bat, VERSION).
                              Папку ai_env (Python и библиотеки) не трогает.
                              Заменяемые файлы откладывает в Tools/_backup_<дата>.

Версия = git-тег вида v1.2 в репозитории; промежуточные коммиты без тега к пользователям не попадают.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from i18n import tr
import io, json, os, re, shutil, sys, urllib.request, zipfile
from datetime import datetime

REPO = 'chicot-projects/engineering-ai-toolkit'
TAGS_URL = f'https://api.github.com/repos/{REPO}/tags?per_page=100'
ZIP_URL = f'https://github.com/{REPO}/archive/refs/tags/{{tag}}.zip'
HEADERS = {'User-Agent': 'engineering-ai-toolkit-updater', 'Accept': 'application/vnd.github+json'}

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(TOOLS_DIR)
VERSION_FILE = os.path.join(TOOLS_DIR, 'VERSION')

try:  # консоль Launcher в UTF-8 (chcp 65001), вывод в файл — тоже UTF-8
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
UPDATABLE_EXTS = ('.py', '.bat')


def parse_ver(s):
    m = re.fullmatch(r'v?(\d+(?:\.\d+)*)', (s or '').strip())
    return tuple(int(x) for x in m.group(1).split('.')) if m else None


def local_version():
    try:
        with open(VERSION_FILE, encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return '0'


def latest_tag(timeout):
    req = urllib.request.Request(TAGS_URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        tags = json.load(r)
    versions = [(parse_ver(t.get('name')), t.get('name')) for t in tags]
    versions = [v for v in versions if v[0]]
    return max(versions)[1] if versions else None


def check():
    try:
        tag = latest_tag(timeout=3)
    except Exception:
        return  # нет интернета / GitHub недоступен — молча
    cur = local_version()
    if tag and parse_ver(tag) > (parse_ver(cur) or (0,)):
        # Цвет — ANSI-коды (консоль Windows 10/11 их понимает): чёрный текст на жёлтом фоне, чтобы строка не терялась в меню
        msg = tr(' >>> Доступна новая версия {0} (у вас {1}). Нажмите U, чтобы обновить <<< ').format(tag.lstrip("v"), cur)
        print(f'\n  \x1b[1;30;103m{msg}\x1b[0m\n')


def update():
    print(tr('===================================================\n    ОБНОВЛЕНИЕ НАБОРА\n==================================================='))
    if os.path.isdir(os.path.join(ROOT_DIR, '.git')):
        print(tr('[СТОП] Это рабочая копия git (папка разработки). Обновляйте её через git pull.'))
        return
    try:
        tag = latest_tag(timeout=15)
    except Exception as e:
        print(tr('[ОШИБКА] Не удалось связаться с GitHub: {0}').format(e))
        return
    cur = local_version()
    if not tag or parse_ver(tag) <= (parse_ver(cur) or (0,)):
        print(tr('У вас последняя версия ({0}). Обновлять нечего.').format(cur))
        return
    print(tr('Установлена версия {0}, доступна {1}. Скачиваю...').format(cur, tag.lstrip("v")))
    try:
        req = urllib.request.Request(ZIP_URL.format(tag=tag), headers={'User-Agent': HEADERS['User-Agent']})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        zf = zipfile.ZipFile(io.BytesIO(data))
    except Exception as e:
        print(tr('[ОШИБКА] Не удалось скачать обновление: {0}').format(e))
        return

    # В архиве всё лежит в папке "<репо>-<версия>/": берём только Launcher.bat и файлы верхнего уровня Tools/
    plan = []  # (имя в архиве, путь назначения)
    for name in zf.namelist():
        parts = name.split('/', 1)
        if len(parts) < 2 or not parts[1] or parts[1].endswith('/'):
            continue
        rel = parts[1]
        if rel == 'Launcher.bat':
            plan.append((name, os.path.join(ROOT_DIR, 'Launcher.bat')))
        elif rel.startswith('Tools/') and '/' not in rel[6:]:
            fname = rel[6:]
            if fname == 'VERSION' or fname.lower().endswith(UPDATABLE_EXTS):
                plan.append((name, os.path.join(TOOLS_DIR, fname)))
    if not any(dst.endswith('VERSION') for _, dst in plan):
        print(tr('[ОШИБКА] Архив обновления неполный (нет файла VERSION). Ничего не менял.'))
        return

    backup = os.path.join(TOOLS_DIR, '_backup_' + datetime.now().strftime('%Y%m%d_%H%M'))
    os.makedirs(backup, exist_ok=True)
    changed = 0
    for src, dst in plan:
        new = zf.read(src)
        if os.path.isfile(dst):
            with open(dst, 'rb') as f:
                if f.read() == new:
                    continue
            shutil.copy2(dst, os.path.join(backup, os.path.basename(dst)))
        with open(dst, 'wb') as f:
            f.write(new)
        changed += 1
        print(tr('   обновлён: {0}').format(os.path.relpath(dst, ROOT_DIR)))
    if not os.listdir(backup):
        os.rmdir(backup)
    print(tr('\n\x1b[1;30;102m ГОТОВО: версия {0}, изменено файлов: {1}. \x1b[0m').format(tag.lstrip("v"), changed))
    if os.path.isdir(backup):
        print(tr('Прежние файлы сохранены в {0}').format(backup))
    print(tr('Запустите Launcher.bat заново.'))


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'check'
    if mode == 'update':
        update()
    else:
        check()
