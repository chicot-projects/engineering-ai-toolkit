import os
import sys
import subprocess
import hashlib
import warnings

warnings.filterwarnings("ignore", category=RuntimeWarning)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core_paths import parse_dragged_paths, scan_files


def ensure_heic_support():
    try:
        import pillow_heif
        from PIL import Image
        return pillow_heif, Image
    except ImportError:
        print('===================================================')
        print('[СИСТЕМА] НАСТРОЙКА ПЛАГИНОВ ДЛЯ HEIC / HEIF ФОТО')
        print('===================================================')
        print('Загружаю необходимые графические библиотеки...')
        print()
        try:
            subprocess.run([sys.executable, '-m', 'pip', 'install', 'pillow', 'pillow-heif', '--no-cache-dir'], check=True)
            import pillow_heif
            from PIL import Image
            print('\n[СИСТЕМА] Настройка завершена!')
            input('Нажмите Enter, чтобы закрыть окно, и запустите утилиту заново.')
            sys.exit()
        except Exception as e:
            print(f'\n[ОШИБКА АВТОУСТАНОВКИ]: {e}')
            input('Нажмите Enter для выхода...')
            sys.exit()


def run_heic_converter():
    pillow_heif, Image = ensure_heic_support()
    pillow_heif.register_heif_opener()

    print()
    print('Перетащите сюда ОДНУ фотографию (.heic / .heif), либо перетащите')
    print('ПАПКУ — тогда сконвертируются сразу ВСЕ подходящие фото внутри неё.')
    print()

    user_input = input('ВВОД: ').strip()
    if not user_input:
        print('Вы ничего не ввели!')
        return

    paths = parse_dragged_paths(user_input)
    files_to_process, _ = scan_files(paths, ('.heic', '.heif'))

    if not files_to_process:
        print('Подходящие фотографии (.heic или .heif) не найдены!')
        return

    print(f'\nНайдено файлов для конвертации: {len(files_to_process)}\n')

    for file_path in files_to_process:
        file_dir = os.path.dirname(file_path)
        file_basename = os.path.basename(file_path)
        base_name, ext = os.path.splitext(file_basename)
        final_jpg = os.path.join(file_dir, base_name + '.jpg')
        print(f'Конвертирую: {file_basename} -> {base_name}.jpg')
        try:
            img = Image.open(file_path)
            img.save(final_jpg, format="JPEG", quality=95, optimize=True)
            print('Успешно!')
        except Exception as e:
            print(f'Ошибка при обработке этого файла: {e}')
        print()

    print('===================================================')
    print('ОТЛИЧНО! Все фотографии успешно переведены в JPEG.')
    print('===================================================')


def run_duplicate_finder():
    print()
    print('Перетащите сюда ПАПКУ (или диск), где нужно найти дубликаты —')
    print('поиск идёт рекурсивно, включая все вложенные подпапки.')
    print()

    user_input = input('ВВОД ПАПКИ ДЛЯ ПОИСКА: ').strip()
    if not user_input:
        print('Вы ничего не ввели!')
        return

    paths = parse_dragged_paths(user_input)
    photo_extensions = ('.jpg', '.jpeg', '.png', '.heic', '.heif', '.webp', '.bmp', '.gif')

    print('\n[СИСТЕМА] Сканирую папки и вычисляю цифровые отпечатки файлов...')
    files_list, _ = scan_files(paths, photo_extensions, recursive=True, skip_prefix='~')

    if not files_list:
        print('Фотографии в указанном месте не найдены!')
        return

    print(f'Проанализировано снимков: {len(files_list)}')

    hashes_dict = {}
    for f_path in files_list:
        hasher = hashlib.md5()
        try:
            with open(f_path, 'rb') as f:
                for chunk in iter(lambda: f.read(65536), b''):
                    hasher.update(chunk)
            f_hash = hasher.hexdigest()
            hashes_dict.setdefault(f_hash, []).append(f_path)
        except Exception:
            continue

    duplicate_groups = [paths_ for paths_ in hashes_dict.values() if len(paths_) > 1]

    if not duplicate_groups:
        print('\n' + '=' * 50)
        print('ОТЛИЧНО! Одинаковых фотографий в этой папке не обнаружено.')
        print('=' * 50)
        return

    print(f'\n[ВНИМАНИЕ] Обнаружено групп одинаковых фотографий: {len(duplicate_groups)}')
    print('Переходим к пошаговой очистке. Будьте внимательны!\n')

    for group_idx, group_paths in enumerate(duplicate_groups, 1):
        print(f"--- ГРУППА ДУБЛИКАТОВ №{group_idx} из {len(duplicate_groups)} ---")
        try:
            print(f"Размер файла: {os.path.getsize(group_paths[0]) / 1024:.1f} КБ. Найдены копии:")
        except Exception:
            pass

        for file_idx, p_path in enumerate(group_paths, 1):
            print(f"  [{file_idx}] -> {p_path}")

        print("\nКакую копию ОСТАВИТЬ? Все остальные будут автоматически удалены.")
        print("Введите номер файла (или нажмите ENTER, чтобы пропустить и ничего не удалять):")
        choice = input("Ваш выбор: ").strip()

        if not choice or not choice.isdigit():
            print("Группа пропущена без изменений.\n")
            continue

        keep_idx = int(choice) - 1
        if keep_idx < 0 or keep_idx >= len(group_paths):
            print("Неверный номер! Группа пропущена.\n")
            continue

        for idx, p_path in enumerate(group_paths):
            if idx == keep_idx:
                continue
            try:
                os.remove(p_path)
                print(f"✓ Удалён дубликат: {os.path.basename(p_path)}")
            except Exception as e:
                print(f"❌ Не удалось удалить файл {p_path}: {e}")
        print("Очистка группы завершена.\n")

    print('=' * 50)
    print('УСПЕШНО! Все выбранные группы дубликатов обработаны.')
    print('=' * 50)


# ---------------------------------------------------------------------------
# Переименование по дате СЪЁМКИ (а не по дате записи файла на компьютер)
# ---------------------------------------------------------------------------
import re
import csv
from datetime import datetime, timezone

RENAME_PHOTO_EXT = ('.jpg', '.jpeg', '.heic', '.heif', '.png', '.webp', '.tif', '.tiff', '.dng')
RENAME_VIDEO_EXT = ('.mp4', '.mov', '.m4v', '.3gp', '.mts', '.m2ts', '.avi', '.mkv')
NAME_FMT = '%Y-%m-%d_%H-%M-%S'
LOG_PREFIX = '_rename_log_'


def _plausible(dt):
    """Отсекаем нулевые и явно битые даты (1904, 1970, будущее)."""
    return dt is not None and 1990 <= dt.year <= datetime.now().year + 1


def _parse_exif_dt(value):
    if not value:
        return None
    if isinstance(value, bytes):
        value = value.decode('ascii', 'ignore')
    value = str(value).strip().replace('\x00', '')
    for fmt in ('%Y:%m:%d %H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y:%m:%d %H:%M'):
        try:
            dt = datetime.strptime(value[:19] if fmt.endswith('%S') else value[:16], fmt)
            return dt if _plausible(dt) else None
        except ValueError:
            continue
    return None


_heif_ready = None


def _photo_date(path, Image):
    """Дата съёмки из EXIF: DateTimeOriginal -> DateTimeDigitized. None, если нет."""
    try:
        with Image.open(path) as img:
            exif = img.getexif()
            sub = exif.get_ifd(0x8769) if exif else {}
            for tag in (36867, 36868):  # DateTimeOriginal, DateTimeDigitized
                dt = _parse_exif_dt(sub.get(tag) or exif.get(tag))
                if dt:
                    return dt, 'EXIF'
    except Exception:
        pass
    return None, None


def _photo_exif_modify_date(path, Image):
    """Тег DateTime (306) — запасной: камеры пишут его = дате съёмки,
    но редакторы перезаписывают датой правки. Используем после даты из имени."""
    try:
        with Image.open(path) as img:
            dt = _parse_exif_dt(img.getexif().get(306))
            if dt:
                return dt, 'EXIF (DateTime)'
    except Exception:
        pass
    return None, None


def _video_date(path, ffmpeg_exe):
    """Дата из метаданных видео. Apple creationdate — уже местное время с поясом;
    creation_time — UTC (так пишут телефоны), переводим в местное время компьютера."""
    try:
        r = subprocess.run([ffmpeg_exe, '-hide_banner', '-i', path], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', timeout=60)
        out = r.stderr
    except Exception:
        return None, None
    m = re.search(r'com\.apple\.quicktime\.creationdate\s*:\s*(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)', out)
    if m:
        dt = datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S')
        if _plausible(dt):
            return dt, 'видео (Apple)'
    m = re.search(r'creation_time\s*:\s*(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d:\d\d)(\.\d+)?(Z)?', out)
    if m:
        dt = datetime.strptime(m.group(1) + ' ' + m.group(2), '%Y-%m-%d %H:%M:%S')
        if _plausible(dt):
            if m.group(4):  # Z = UTC -> местное время
                dt = dt.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
            return dt, 'видео'
    return None, None


_NAME_DT = re.compile(r'(?<!\d)((?:19|20)\d\d)[-_.]?(\d\d)[-_.]?(\d\d)[ _\-T.]?(\d\d)[-_.:]?(\d\d)[-_.:]?(\d\d)(?!\d)')
_NAME_D = re.compile(r'(?<!\d)((?:19|20)\d\d)[-_.]?(\d\d)[-_.]?(\d\d)(?!\d)')


def _name_date(filename):
    """Дата из имени: IMG_20231205_143210, PXL_20231205_143210123, VID-20231205-WA0003."""
    stem = os.path.splitext(filename)[0]
    for m in _NAME_DT.finditer(stem):
        try:
            dt = datetime(*map(int, m.groups()))
            if _plausible(dt):
                return dt, 'имя файла', True
        except ValueError:
            continue
    for m in _NAME_D.finditer(stem):
        try:
            dt = datetime(*map(int, m.groups()))
            if _plausible(dt):
                return dt, 'имя файла (без времени)', False
        except ValueError:
            continue
    return None, None, False


def _find_date(path, Image, ffmpeg_exe):
    """-> (datetime, источник, есть_ли_время)"""
    ext = os.path.splitext(path)[1].lower()
    if ext in RENAME_PHOTO_EXT and Image is not None:
        dt, src = _photo_date(path, Image)
        if dt:
            return dt, src, True
    if ext in RENAME_VIDEO_EXT and ffmpeg_exe:
        dt, src = _video_date(path, ffmpeg_exe)
        if dt:
            return dt, src, True
    dt, src, has_time = _name_date(os.path.basename(path))
    if dt:
        return dt, src, has_time
    if ext in RENAME_PHOTO_EXT and Image is not None:
        dt, src = _photo_exif_modify_date(path, Image)
        if dt:
            return dt, src, True
    return None, None, False


def _get_ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def run_rename_by_date():
    print()
    print('Переименование фото и видео по дате СЪЁМКИ (из самого файла):')
    print('  фото  — EXIF «Дата съёмки»; видео — метка создания внутри файла;')
    print('  нет метки — дата из имени (IMG_20231205_143210 и т.п.).')
    print('  Дата записи на компьютер НЕ используется. Файлы без даты не трогаются.')
    print('  Новое имя: 2023-12-05_14-32-10.jpg (серия в одну секунду -> _1, _2).')
    print()
    print('Перетащите сюда ПАПКУ (или файлы):')
    user_input = input('ВВОД: ').strip()
    if not user_input:
        print('Вы ничего не ввели!')
        return
    paths = parse_dragged_paths(user_input)
    recursive = False
    if any(os.path.isdir(p) for p in paths):
        recursive = input('Включая подпапки? (y/N): ').strip().lower() in ('y', 'д', 'yes', 'да')

    files, target_dir = scan_files(paths, RENAME_PHOTO_EXT + RENAME_VIDEO_EXT, recursive=recursive, skip_prefix=None)
    if not files:
        print('Фото и видео не найдены!')
        return

    Image = None
    if any(f.lower().endswith(RENAME_PHOTO_EXT) for f in files):
        if any(f.lower().endswith(('.heic', '.heif')) for f in files):
            pillow_heif, Image = ensure_heic_support()
            pillow_heif.register_heif_opener()
        else:
            try:
                from PIL import Image
            except ImportError:
                _, Image = ensure_heic_support()
    ffmpeg_exe = _get_ffmpeg() if any(f.lower().endswith(RENAME_VIDEO_EXT) for f in files) else None
    if any(f.lower().endswith(RENAME_VIDEO_EXT) for f in files) and not ffmpeg_exe:
        print('[!] ffmpeg не найден — для видео будет только дата из имени файла.')

    print(f'\nНайдено файлов: {len(files)}. Читаю даты...\n')
    plan, no_date, already = [], [], 0
    taken = {}  # папка -> множество занятых имён (нижний регистр)
    for path in sorted(files):
        folder, name = os.path.split(path)
        ext = os.path.splitext(name)[1].lower()
        if ext == '.jpeg':
            ext = '.jpg'
        dt, src, has_time = _find_date(path, Image, ffmpeg_exe)
        if not dt:
            no_date.append(path)
            continue
        if folder not in taken:
            taken[folder] = {f.lower() for f in os.listdir(folder)}
        base = dt.strftime(NAME_FMT if has_time else '%Y-%m-%d')
        candidates = [base + ext] + [f'{base}_{i}{ext}' for i in range(1, 1000)]
        if name in candidates[:1] or re.fullmatch(re.escape(base) + r'(_\d+)?' + re.escape(ext), name, re.I):
            already += 1
            continue
        new = next(c for c in candidates if c.lower() not in taken[folder])
        taken[folder].add(new.lower())
        plan.append((folder, name, new, src))

    if plan:
        def shown(folder, old):
            rel = os.path.relpath(folder, target_dir) if recursive else ''
            return old if rel in ('', '.') else os.path.join(rel, old)
        w = min(max(len(shown(p[0], p[1])) for p in plan), 45)
        for folder, old, new, src in plan:
            print(f'  {shown(folder, old):<{w}} -> {new}   [{src}]')
    print()
    print(f'Будет переименовано: {len(plan)}')
    if already:
        print(f'Уже названы по дате: {already}')
    if no_date:
        print(f'Без даты съёмки (не трогаю): {len(no_date)}')
        for p in no_date[:30]:
            print(f'   - {os.path.relpath(p, target_dir)}')
        if len(no_date) > 30:
            print(f'   ... и ещё {len(no_date) - 30}')
    if not plan:
        return

    print()
    if input('Переименовать? (y/N): ').strip().lower() not in ('y', 'д', 'yes', 'да'):
        print('Отменено, ничего не изменено.')
        return

    log_path = os.path.join(target_dir, f'{LOG_PREFIX}{datetime.now():%Y%m%d_%H%M%S}.csv')
    done = errors = 0
    with open(log_path, 'w', newline='', encoding='utf-8-sig') as lf:
        wr = csv.writer(lf, delimiter=';')
        wr.writerow(['папка', 'было', 'стало', 'источник даты'])
        for folder, old, new, src in plan:
            try:
                os.rename(os.path.join(folder, old), os.path.join(folder, new))
                wr.writerow([folder, old, new, src])
                lf.flush()
                done += 1
            except Exception as e:
                errors += 1
                print(f'❌ {old}: {e}')
    print()
    print('=' * 50)
    print(f'Готово: переименовано {done}' + (f', ошибок {errors}' if errors else ''))
    print(f'Журнал: {log_path}')
    print('Вернуть старые имена — режим 4 этого меню.')
    print('=' * 50)


def run_undo_rename():
    print()
    print('Перетащите сюда файл журнала _rename_log_....csv')
    print('(или папку — возьму самый свежий журнал в ней):')
    user_input = input('ВВОД: ').strip()
    paths = parse_dragged_paths(user_input)
    if not paths:
        print('Вы ничего не ввели!')
        return
    p = paths[0]
    if os.path.isdir(p):
        logs = sorted(f for f in os.listdir(p) if f.startswith(LOG_PREFIX) and f.endswith('.csv'))
        if not logs:
            print('Журналов переименования в этой папке нет.')
            return
        p = os.path.join(p, logs[-1])
    if not os.path.isfile(p):
        print('Файл не найден.')
        return
    with open(p, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.reader(f, delimiter=';'))[1:]
    print(f'Журнал: {os.path.basename(p)}, записей: {len(rows)}')
    if input('Вернуть старые имена? (y/N): ').strip().lower() not in ('y', 'д', 'yes', 'да'):
        print('Отменено.')
        return
    ok = skipped = 0
    for row in reversed(rows):
        if len(row) < 3:
            continue
        folder, old, new = row[0], row[1], row[2]
        src, dst = os.path.join(folder, new), os.path.join(folder, old)
        if not os.path.exists(src) or os.path.exists(dst):
            skipped += 1
            print(f'   пропуск: {new} (файла нет или имя {old} уже занято)')
            continue
        try:
            os.rename(src, dst)
            ok += 1
        except Exception as e:
            skipped += 1
            print(f'❌ {new}: {e}')
    try:
        os.rename(p, p[:-4] + '_ОТМЕНЁН.csv')
    except Exception:
        pass
    print(f'\nВозвращено имён: {ok}' + (f', пропущено: {skipped}' if skipped else ''))


print('===================================================')
print('               ФОТО-ИНСТРУМЕНТЫ')
print('===================================================')
print('1 - Конвертировать HEIC/HEIF -> JPG')
print('2 - Найти и удалить дубликаты фотографий')
print('3 - Переименовать фото и видео по дате съёмки')
print('4 - Вернуть старые имена (по журналу переименования)')
print()

try:
    mode = input('Выберите режим (1-4): ').strip()
    if mode == '1':
        run_heic_converter()
    elif mode == '2':
        run_duplicate_finder()
    elif mode == '3':
        run_rename_by_date()
    elif mode == '4':
        run_undo_rename()
    else:
        print('Неверный выбор.')
except Exception as main_error:
    print('\n[КРИТИЧЕСКАЯ ОШИБКА]:', main_error)

input('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...')
