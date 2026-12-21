"""Сторонние программы набора (LibreOffice, Tesseract): поиск и загрузка в папку Tools.

Человек только отвечает «да»: программа скачивается с официального сайта, проверяется
по контрольной сумме SHA-256 и распаковывается рядом со скриптами. Прав администратора
не нужно, в Windows ничего не устанавливается. Вся папка переносится на флешке.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from i18n import tr, is_yes

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))

LO_VERSION = '26.2.7'
LO_FILE = {
    'name': 'libreoffice.msi',
    'urls': [
        'https://download.documentfoundation.org/libreoffice/stable/26.2.7/win/x86_64/LibreOffice_26.2.7_Win_x86-64.msi',
        # Когда версия устареет, со страницы stable её уберут, а в архиве она останется
        'https://downloadarchive.documentfoundation.org/libreoffice/old/26.2.7.3/win/x86_64/LibreOffice_26.2.7.3_Win_x86-64.msi',
    ],
    'sha256': '480fecf759fc6393bd614fbf43753eb95a8198fc1a065d41b727e3b664cd1e59',
}

_GH = 'https://github.com/'
TESS_VERSION = '5.5.6'
TESS_FILES = [
    # Tesseract выпускается только установщиком; 7-Zip достаёт из него файлы без установки
    {'name': '7zr.exe', 'urls': [_GH + 'ip7z/7zip/releases/download/26.06/7zr.exe'],
     'sha256': 'e80db2dad715a6c5adabe292d31ed54e11f4e9b99ca349827b50573b175891bc'},
    {'name': '7z-x64.exe', 'urls': [_GH + 'ip7z/7zip/releases/download/26.06/7z2606-x64.exe'],
     'sha256': '9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec'},
    {'name': 'tesseract-setup.exe', 'urls': [
        _GH + 'tesseract-ocr/tesseract/releases/download/5.5.6/tesseract-ocr-w64-setup-5.5.6.20261219.exe'],
     'sha256': '094084a2c183be3b2d834ae5e15a942ebb85695ea164b1364e50d650c931d7e8'},
    {'name': 'rus.traineddata', 'urls': [_GH + 'tesseract-ocr/tessdata_fast/raw/4.1.0/rus.traineddata'],
     'sha256': 'e16e5e036cce1d9ec2b00063cf8b54472625b9e14d893a169e2b0dedeb4df225'},
    {'name': 'eng.traineddata', 'urls': [_GH + 'tesseract-ocr/tessdata_fast/raw/4.1.0/eng.traineddata'],
     'sha256': '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2'},
]

MB = 1024 * 1024


# ---------- продолжение после установки библиотек ----------

def continue_after_setup():
    """Библиотеки поставлены: продолжить работу в этом же окне (новым процессом, чтобы он их увидел).
    Если не вышло — попросить человека перезапустить программу. Обратно не возвращается."""
    if not os.environ.get('EAIT_RESTARTED'):
        print(tr('Продолжаю, перезапускать программу не нужно.\n'), flush=True)
        try:
            sys.exit(subprocess.call([sys.executable] + sys.argv, env=dict(os.environ, EAIT_RESTARTED='1')))
        except OSError:
            pass
    print()
    print(tr('[!] НУЖЕН ПЕРЕЗАПУСК: закройте это окно и запустите программу ещё раз. Всё скачанное сохранилось.'))
    input(tr('Нажмите Enter для выхода...'))
    sys.exit()

RETRY_PAUSE = 3  # секунд между попытками скачать


# ---------- поиск ----------

def _find_in_folders(prefix, exe):
    """Ищет exe в папках, чьё имя начинается с prefix: рядом со скриптами,
    в корне набора и на уровень выше (глубина до 6 папок)."""
    parent = os.path.dirname(TOOLS_DIR)
    for base in (TOOLS_DIR, parent, os.path.dirname(parent)):
        try:
            entries = sorted(os.listdir(base))
        except OSError:
            continue
        for name in entries:
            root = os.path.join(base, name)
            if not name.lower().startswith(prefix) or name.endswith('.part') or not os.path.isdir(root):
                continue
            found = _find_exe(root, exe)
            if found:
                return found
    return None


def _find_exe(root, exe):
    depth = root.count(os.sep)
    for dirpath, dirnames, filenames in os.walk(root):
        if dirpath.count(os.sep) - depth > 6:
            dirnames[:] = []
            continue
        for fn in filenames:
            if fn.lower() == exe:
                return os.path.join(dirpath, fn)
    return None


def _first_existing(paths):
    return next((p for p in paths if os.path.isfile(p)), None)


def find_soffice():
    return (_find_in_folders('libreoffice', 'soffice.exe')
            or _first_existing([r'C:\Program Files\LibreOffice\program\soffice.exe',
                                r'C:\Program Files (x86)\LibreOffice\program\soffice.exe'])
            or shutil.which('soffice'))


def find_tesseract():
    return (_find_in_folders('tesseract', 'tesseract.exe')
            or _first_existing([r'C:\Program Files\Tesseract-OCR\tesseract.exe',
                                r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe'])
            or shutil.which('tesseract'))


def has_ms_office(app='Word.Application'):
    """Стоит ли на компьютере MS Office (по реестру, без запуска)."""
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, app + r'\CLSID'))
        return True
    except (ImportError, OSError):
        return False


# ---------- загрузка ----------

def _fetch(url, dst):
    """Одна попытка: качает url в dst, продолжая с места обрыва. True — файл получен целиком."""
    have = os.path.getsize(dst) if os.path.exists(dst) else 0
    headers = {'User-Agent': 'engineering-ai-toolkit'}
    if have:
        headers['Range'] = f'bytes={have}-'
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        if have and getattr(r, 'status', None) != 206:
            have = 0  # сервер не умеет продолжать — качаем заново
        size = int(r.headers.get('Content-Length') or 0)
        total = have + size
        shown = -1
        with open(dst, 'ab' if have else 'wb') as f:
            while True:
                chunk = r.read(MB)
                if not chunk:
                    break
                f.write(chunk)
                have += len(chunk)
                if total > 5 * MB and have * 100 // total != shown:
                    shown = have * 100 // total
                    print(tr('\r   Скачано {0} из {1} МБ').format(have // MB, total // MB), end='', flush=True)
        if shown >= 0:
            print()
    return not size or have >= total


def _sha256(path):
    sha = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(MB), b''):
            sha.update(chunk)
    return sha.hexdigest()


def _download(item, folder):
    """Скачивает файл (до 6 попыток на адрес, с докачкой) и сверяет SHA-256.
    Возвращает путь; при неудаче — исключение."""
    dst = os.path.join(folder, item['name'])
    error = None
    for url in item['urls']:
        if os.path.exists(dst):
            os.remove(dst)
        for attempt in range(6):
            if attempt:
                print(tr('   Связь прервалась, продолжаю...'))
                time.sleep(RETRY_PAUSE)
            try:
                if _fetch(url, dst):
                    if _sha256(dst) == item['sha256']:
                        return dst
                    error = tr('контрольная сумма файла не совпала, файл не использую')
                    break
                error = tr('файл скачался не полностью')
            except urllib.error.HTTPError as e:
                error = e
                break  # такого файла по адресу нет — повторять бессмысленно
            except Exception as e:
                error = e
    if os.path.exists(dst):
        os.remove(dst)
    raise RuntimeError(error)


def _run(cmd, timeout):
    r = subprocess.run(cmd, timeout=timeout, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if r.returncode != 0:
        raise RuntimeError(tr('распаковка не удалась (код {0})').format(r.returncode))


def _unpack_libreoffice(tmp, target):
    msi = _download(LO_FILE, tmp)
    print(tr('   Распаковываю, это займёт несколько минут. Не закрывайте окно...'))
    # /a — «административная» распаковка: только раскладывает файлы, в систему не ставит.
    # Строкой, а не списком: msiexec требует кавычки именно вокруг значения TARGETDIR.
    _run(f'msiexec /a "{msi}" /qn TARGETDIR="{target}"', 1800)
    # msiexec кладёт рядом копию .msi — для работы не нужна
    for name in os.listdir(target):
        if name.lower().endswith('.msi'):
            os.remove(os.path.join(target, name))


def _unpack_tesseract(tmp, target):
    f = {i['name']: _download(i, tmp) for i in TESS_FILES}
    print(tr('   Распаковываю...'))
    seven = os.path.join(tmp, '7z')
    _run([f['7zr.exe'], 'x', '-y', '-o' + seven, f['7z-x64.exe']], 300)
    _run([os.path.join(seven, '7z.exe'), 'x', '-y', '-o' + target, f['tesseract-setup.exe']], 300)
    # Служебная папка установщика, программе не нужна
    shutil.rmtree(os.path.join(target, '$PLUGINSDIR'), ignore_errors=True)
    exe = _find_exe(target, 'tesseract.exe')
    if exe:
        data = os.path.join(os.path.dirname(exe), 'tessdata')
        os.makedirs(data, exist_ok=True)
        for lang in ('rus', 'eng'):
            shutil.copy2(f[lang + '.traineddata'], data)


def _install(title, folder, exe, unpack, need_mb):
    """Скачать и разложить в Tools/<folder>. Возвращает путь к exe или None.
    Работа идёт в папке .part: оборванная загрузка не оставит «наполовину установленную» программу."""
    target = os.path.join(TOOLS_DIR, folder)
    part = target + '.part'
    tmp = None
    try:
        if shutil.disk_usage(TOOLS_DIR).free < need_mb * MB:
            raise RuntimeError(tr('мало места на диске, нужно около {0} МБ').format(need_mb))
        tmp = tempfile.mkdtemp(prefix='eait_')
        shutil.rmtree(part, ignore_errors=True)
        os.makedirs(part)
        print(tr('   Скачиваю {0} с официального сайта...').format(title))
        unpack(tmp, part)
        if not _find_exe(part, exe):
            raise RuntimeError(tr('в скачанном файле нет {0}').format(exe))
        if os.path.exists(target):
            # Папка есть, но программы в ней не нашлось: чужое не удаляем
            raise RuntimeError(tr('папка {0} уже есть, но программы в ней нет. Переименуйте её и повторите').format(target))
        os.replace(part, target)
        print(tr('   Готово: {0}').format(target))
        return _find_exe(target, exe)
    except KeyboardInterrupt:
        print(tr('\n   Загрузка прервана.'))
    except Exception as e:
        print(tr('   [ОШИБКА] {0}: {1}').format(title, e))
        print(tr('   Проверьте интернет и попробуйте ещё раз: запустите утилиту снова.'))
    finally:
        shutil.rmtree(part, ignore_errors=True)
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    return None


def _offer(why, title, size_text):
    if sys.platform != 'win32':
        return False
    print()
    print(why)
    print(tr('Скачать {0} сейчас? {1} Всё ляжет в папку набора, в Windows ничего не устанавливается.').format(title, size_text))
    try:
        return is_yes(input(tr('Скачать? (Д/Н): ')))
    except EOFError:
        return False


def ensure_soffice(why):
    """Путь к soffice.exe; если его нет — предложить скачать."""
    path = find_soffice()
    if path or not _offer(why, 'LibreOffice', tr('Загрузка около 360 МБ, на диске займёт 1,5 ГБ, один раз.')):
        return path
    return _install('LibreOffice ' + LO_VERSION, 'LibreOfficePortable', 'soffice.exe', _unpack_libreoffice, 2500)


def ensure_tesseract(why):
    """Путь к tesseract.exe; если его нет — предложить скачать."""
    path = find_tesseract()
    if path or not _offer(why, 'Tesseract', tr('Загрузка около 30 МБ, на диске займёт 80 МБ, один раз.')):
        return path
    return _install('Tesseract ' + TESS_VERSION, 'TesseractPortable', 'tesseract.exe', _unpack_tesseract, 400)
