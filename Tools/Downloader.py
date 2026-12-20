import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from i18n import tr, is_yes
import os, sys, subprocess, warnings, importlib.util
warnings.filterwarnings("ignore", category=RuntimeWarning)

# ПРОВЕРКА И АВТОУСТАНОВКА: yt-dlp с расширением curl_cffi (нужен для --impersonate,
# без него скачивание с Instagram/TikTok падает с "Impersonate target is not available")
# и imageio-ffmpeg (нужен для склейки видео+звука).
required_check = ['yt_dlp', 'curl_cffi', 'imageio_ffmpeg']
missing = [name for name in required_check if importlib.util.find_spec(name) is None]

if missing:
    print('===================================================')
    print(tr('[СИСТЕМА] АВТОМАТИЧЕСКАЯ НАСТРОЙКА PORTABLE-СРЕДЫ'))
    print('===================================================')
    print(tr('Загружаю компоненты для скачивания медиа...'))
    print()
    try:
        # yt-dlp[default,curl_cffi] — версия curl_cffi подбирается yt-dlp автоматически
        # под совместимую; отдельная установка "curl-cffi" без этого может поставить
        # несовместимую версию и снова всё сломать.
        subprocess.run([sys.executable, '-m', 'pip', 'install',
                         'yt-dlp[default,curl_cffi]', 'imageio-ffmpeg', '--no-cache-dir'], check=True)
        print(tr('\n[СИСТЕМА] Настройка завершена! Перезапустите утилиту.'))
        input(tr('Нажмите Enter для выхода...'))
        sys.exit()
    except Exception as e:
        print(tr('\n[ОШИБКА АВТОУСТАНОВКИ]: {0}').format(e))
        input(tr('Нажмите Enter для выхода...'))
        sys.exit()

def ensure_js_runtime():
    """JS-движок deno для yt-dlp. Без него YouTube не даёт решить свою проверку (n-challenge)
    и отвечает "HTTP Error 403: Forbidden". deno ставится pip-пакетом в эту же среду —
    без winget и прав администратора. Возвращает путь к deno.exe или None."""
    import shutil
    def find():
        try:
            import deno
            return deno.find_deno_bin()
        except Exception:
            return shutil.which('deno')
    path = find()
    if path: return path
    print(tr('[СИСТЕМА] Первый запуск после обновления: ставлю JS-движок deno для YouTube (~40 МБ, один раз)...'))
    try:
        subprocess.run([sys.executable, '-m', 'pip', 'install', 'deno', '--no-cache-dir', '--quiet',
                        '--no-warn-script-location'], check=True)
        importlib.invalidate_caches()
    except Exception as e:
        print(tr('[ПРЕДУПРЕЖДЕНИЕ] Не удалось поставить deno ({0}). YouTube может отвечать ошибкой 403.').format(e))
        return None
    return find()


import importlib
deno_path = ensure_js_runtime()

try:
    import imageio_ffmpeg
    ffmpeg_dir = os.path.dirname(imageio_ffmpeg.get_ffmpeg_exe())
    os.environ["PATH"] += os.pathsep + ffmpeg_dir; ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
except Exception: ffmpeg_path = None


def parse_time(t):
    """Переводит "01:02:03", "2:45" или просто "165" (секунды) в число секунд (float)."""
    t = (t or '').strip().replace(',', '.')
    if not t: return 0.0
    seconds = 0.0
    for part in t.split(':'):
        seconds = seconds * 60 + float(part)
    return seconds


def unique_cut_path(base, ext, start_sec, end_sec):
    """Имя результата вида "<имя>_cut_004101-005101.mp4" (чч мм сс начала и конца фрагмента).
    Если такой файл уже есть — добавляется номер (_2, _3, ...), чтобы ничего не затиралось."""
    def hms(s):
        s = int(s)
        return f'{s // 3600:02d}{s % 3600 // 60:02d}{s % 60:02d}'
    end_label = hms(end_sec) if end_sec is not None else 'end'
    candidate = f'{base}_cut_{hms(start_sec)}-{end_label}{ext}'
    n = 2
    while os.path.exists(candidate):
        candidate = f'{base}_cut_{hms(start_sec)}-{end_label}_{n}{ext}'
        n += 1
    return candidate


def ask_downscale(prompt_text=tr('Уменьшить видео до 1080p? Заметно ускоряет точную обрезку 4K/2K (y/N): ')):
    return is_yes(input(prompt_text))


def reencode_args(ext, downscale=False):
    """Параметры перекодирования для точной обрезки.
    veryfast — в разы быстрее стандартного preset, crf 20 — визуально без потерь.
    Масштабирование до 1080p применяется только если исходник выше 1080p (меньшие не растягиваются)."""
    ext = ext.lower()
    if ext == '.mp3': return ['-c:a', 'libmp3lame', '-q:a', '0']
    if ext in ('.m4a', '.aac', '.wav', '.flac', '.ogg', '.opus'): return ['-c:a', 'aac']
    args = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-c:a', 'aac']
    if downscale: args += ['-vf', "scale=-2:'min(1080,ih)'"]
    return args


def cut_local_file():
    """Режим 2: обрезка уже скачанного файла на компьютере через ffmpeg."""
    print(tr('\n===================================================\n    ОБРЕЗКА ЛОКАЛЬНОГО ФАЙЛА (ВИДЕО/АУДИО)\n==================================================='))
    file_input = input(tr('Перетащите файл в окно или вставьте путь к нему: ')).strip().strip('"').strip("'")
    if not file_input or not os.path.isfile(file_input):
        print(tr('\n[ОШИБКА]: файл не найден по указанному пути.'))
        input(tr('Нажмите Enter для выхода...')); sys.exit()
    if not ffmpeg_path:
        print(tr('\n[ОШИБКА]: ffmpeg не найден (imageio-ffmpeg не установлен). Перезапустите утилиту для автонастройки.'))
        input(tr('Нажмите Enter для выхода...')); sys.exit()

    print(tr('\nУкажите время НАЧАЛА фрагмента (напр. 00:01:30, 1:30 или 90 — просто секунды).\nПусто = с самого начала файла.'))
    start_sec = parse_time(input(tr('НАЧАЛО: ')).strip())

    print(tr('Укажите время ОКОНЧАНИЯ фрагмента (в том же формате).\nПусто = до самого конца файла.'))
    end_raw = input(tr('ОКОНЧАНИЕ: ')).strip()
    duration_args = []
    if end_raw:
        end_sec = parse_time(end_raw)
        if end_sec <= start_sec:
            print(tr('\n[ОШИБКА]: время окончания должно быть позже времени начала.'))
            input(tr('Нажмите Enter для выхода...')); sys.exit()
        duration_args = ['-t', str(end_sec - start_sec)]

    print(tr('\nВыберите режим обрезки:\n1 - Быстро (без пересжатия; начало может сдвинуться на пару секунд до ближайшего опорного кадра)\n2 - Точно (с пересжатием; режет ровно по указанным секундам, но медленнее)'))
    cut_mode = input(tr('Ваш выбор (1 или 2): ')).strip()
    downscale = ask_downscale() if (cut_mode == '2' and os.path.splitext(file_input)[1].lower() in ('.mp4', '.mkv', '.mov', '.avi', '.webm', '.m4v')) else False

    base, ext = os.path.splitext(file_input)
    end_val = (start_sec + float(duration_args[1])) if duration_args else None
    out_path = unique_cut_path(base, ext, start_sec, end_val)

    if cut_mode == '2':
        # Точная обрезка: -ss ДО -i при перекодировании тоже покадрово точен, но ffmpeg не декодирует
        # всё, что идёт до начала фрагмента (раньше файл читался с самого начала — это сильно тормозило)
        cmd = [ffmpeg_path, '-y', '-ss', str(start_sec), '-i', file_input] + duration_args + reencode_args(ext, downscale) + [out_path]
    else:
        # Быстрая обрезка: -ss ДО -i — мгновенный переход без перекодирования потоков
        cmd = [ffmpeg_path, '-y', '-ss', str(start_sec), '-i', file_input] + duration_args + ['-c', 'copy', '-avoid_negative_ts', 'make_zero', out_path]

    print(tr('\n[СИСТЕМА] Обрезаю файл, подождите...\n'))
    try:
        subprocess.run(cmd, check=True)
        print('\n' + '='*50 + tr('\nУСПЕШНО! Обрезанный файл сохранён здесь:\n{0}\n').format(out_path) + '='*50)
    except Exception as e:
        print(tr('\n[ОШИБКА ОБРЕЗКИ]: {0}').format(e))
    input(tr('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...'))
    sys.exit()


MEDIA_EXTS = ('.mp4', '.mkv', '.mov', '.avi', '.webm', '.m4v', '.flv', '.wmv', '.ts', '.mpg', '.mpeg', '.3gp',
              '.mp3', '.m4a', '.aac', '.wav', '.flac', '.ogg', '.opus')


def parse_dropped_paths(raw):
    """Разбирает строку с одним или несколькими путями (перетаскивание файлов в окно даёт пути в кавычках
    через пробел). Папки раскрываются в список медиафайлов внутри (без вложенных папок)."""
    import re
    raw = raw.strip()
    single = raw.strip('"').strip("'")
    items = [single] if os.path.exists(single) else [a or b for a, b in re.findall(r'"([^"]+)"|(\S+)', raw)]
    files = []
    for item in items:
        item = item.strip().strip('"').strip("'")
        if os.path.isdir(item):
            for name in sorted(os.listdir(item)):
                full = os.path.join(item, name)
                if os.path.isfile(full) and name.lower().endswith(MEDIA_EXTS): files.append(full)
        elif os.path.isfile(item): files.append(item)
        else: print(tr('[ПРОПУСК] не найден: {0}').format(item))
    return files


def unique_audio_path(base, ext):
    """Имя вида "<имя>_audio.mp3"; если уже существует — "<имя>_audio_2.mp3" и т.д. (ничего не затирается)."""
    candidate = f'{base}_audio{ext}'
    n = 2
    while os.path.exists(candidate):
        candidate = f'{base}_audio_{n}{ext}'
        n += 1
    return candidate


def extract_audio_local():
    """Режим 3: извлечение звука из уже скачанных видеофайлов (один или несколько) через ffmpeg."""
    print(tr('\n===================================================\n    ИЗВЛЕЧЕНИЕ ЗВУКА ИЗ ФАЙЛОВ НА КОМПЬЮТЕРЕ\n==================================================='))
    if not ffmpeg_path:
        print(tr('\n[ОШИБКА]: ffmpeg не найден (imageio-ffmpeg не установлен). Перезапустите утилиту для автонастройки.'))
        input(tr('Нажмите Enter для выхода...')); sys.exit()
    raw = input(tr('Перетащите в окно один или несколько файлов (или папку с видео) и нажмите Enter:\n')).strip()
    files = parse_dropped_paths(raw)
    if not files:
        print(tr('\n[ОШИБКА]: не найдено ни одного файла.'))
        input(tr('Нажмите Enter для выхода...')); sys.exit()

    print(tr('\nВ каком формате сохранить звук?\n1 - MP3 (универсальный, с пересжатием)\n2 - M4A без потерь качества (звук просто копируется, мгновенно)'))
    fmt = input(tr('Ваш выбор (1 или 2): ')).strip()
    quiet = ['-hide_banner', '-loglevel', 'error', '-stats']

    done, failed = [], []
    for i, src in enumerate(files, 1):
        base = os.path.splitext(src)[0]
        print(f'\n[{i}/{len(files)}] {os.path.basename(src)}')
        if fmt == '2':
            out_path = unique_audio_path(base, '.m4a')
            r = subprocess.run([ffmpeg_path, '-y', '-i', src, '-vn', '-c:a', 'copy'] + quiet + [out_path])
            if r.returncode != 0:
                # Исходный звук не AAC (webm/mkv/opus и т.п.) — в M4A копировать нельзя, перекодируем в AAC
                print(tr('   Звук в другом формате — перекодирую в AAC...'))
                try: os.remove(out_path)
                except Exception: pass
                r = subprocess.run([ffmpeg_path, '-y', '-i', src, '-vn', '-c:a', 'aac', '-b:a', '256k'] + quiet + [out_path])
        else:
            out_path = unique_audio_path(base, '.mp3')
            r = subprocess.run([ffmpeg_path, '-y', '-i', src, '-vn', '-c:a', 'libmp3lame', '-q:a', '0'] + quiet + [out_path])
        if r.returncode == 0 and os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
            done.append(out_path)
        else:
            failed.append(src)
            try: os.remove(out_path)
            except Exception: pass

    print('\n' + '='*50 + tr('\nГОТОВО: извлечено {0} из {1}. Звук сохранён рядом с исходными файлами.').format(len(done), len(files)))
    for p in done: print('  ' + p)
    if failed:
        print(tr('\nНе удалось обработать (возможно, в файле нет звуковой дорожки):'))
        for p in failed: print('  ' + p)
    print('='*50)
    input(tr('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...'))
    sys.exit()


MIN_IMAGEIO_FFMPEG = (0, 8, 0)  # ffmpeg 9.x; на старых сборках видео из Telegram падали с "Invalid color space"


def ensure_fresh_ffmpeg():
    """Старый ffmpeg (imageio-ffmpeg < 0.8) спотыкается на части роликов из Telegram/телефона
    ("Invalid color space"). Предлагает обновить его прямо сейчас — один раз, ~30 МБ."""
    try:
        ver = tuple(int(x) for x in imageio_ffmpeg.__version__.split('.')[:3])
    except Exception:
        return
    if ver >= MIN_IMAGEIO_FFMPEG:
        return
    print(tr('\n[ВНИМАНИЕ] Встроенный ffmpeg устарел (imageio-ffmpeg {0}). С ним часть видео с телефона и из Telegram не обрабатывается (ошибка "Invalid color space").').format(imageio_ffmpeg.__version__))
    if (lambda a: not a.strip() or is_yes(a))(input(tr('Обновить сейчас? Нужен интернет, ~40 МБ (Y/n): '))):
        r = subprocess.run([sys.executable, '-m', 'pip', 'install', '--upgrade', 'imageio-ffmpeg', '--no-cache-dir'])
        if r.returncode == 0:
            print(tr('\n[СИСТЕМА] ffmpeg обновлён. Запустите этот пункт меню заново.'))
        else:
            print(tr('\n[ОШИБКА] Обновить не удалось — продолжать можно, но часть видео может не обработаться.'))
            return
        input(tr('Нажмите Enter для выхода...')); sys.exit()


VIDEO_EXTS = ('.mp4', '.mkv', '.mov', '.avi', '.webm', '.m4v', '.flv', '.wmv', '.ts', '.mpg', '.mpeg', '.3gp')


def parse_size(raw):
    """Разбирает размер кадра: "1024x768", "1024х768" (русская х), "1024*768", "1024 768".
    Одно число ("1024") — ширина, высота подбирается по пропорциям. Возвращает (W, H), H может быть None."""
    import re
    nums = [int(n) for n in re.findall(r'\d+', raw or '')]
    if not nums or nums[0] < 16: return None
    w = nums[0]
    h = nums[1] if len(nums) > 1 and nums[1] >= 16 else None
    return w, h


def even(n):
    """H.264 требует чётные размеры кадра."""
    return max(2, int(n) // 2 * 2)


def resize_filter(w, h, how):
    """Фильтр ffmpeg для смены размера кадра.
    how: 'fit' — вписать без искажений (кадр может выйти меньше заданного по одной стороне),
         'crop' — ровно W×H, лишнее по краям обрезается, 'pad' — ровно W×H, недостающее — чёрные полосы."""
    if h is None:  # задана только ширина — высота по пропорциям
        return f'scale={w}:-2,setsar=1'
    if how == 'crop':
        return f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1'
    if how == 'pad':
        return f'scale={w}:{h}:force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1'
    return f'scale={w}:{h}:force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1'


def video_info(path):
    """Размер кадра так, как видео показывается (с учётом поворота у роликов с телефона), и длительность.
    Возвращает (ширина, высота, секунды) или None. ffprobe в imageio-ffmpeg нет — разбираем вывод "ffmpeg -i"."""
    import re
    try:
        err = subprocess.run([ffmpeg_path, '-hide_banner', '-i', path], capture_output=True,
                             text=True, encoding='utf-8', errors='replace').stderr
    except Exception:
        return None
    m = re.search(r'Stream #.*?Video:.*?(\d{2,5})x(\d{2,5})', err)
    if not m: return None
    w, h = int(m.group(1)), int(m.group(2))
    rot = re.search(r'rotat(?:e|ion)\s*(?:of|:)\s*(-?\d+(?:\.\d+)?)', err)
    if rot and abs(round(float(rot.group(1)))) % 180 == 90:
        w, h = h, w
    d = re.search(r'Duration: (\d+):(\d+):(\d+(?:\.\d+)?)', err)
    secs = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else None
    return w, h, secs


def describe_size(w, h):
    """"1800x1200 (3:2, горизонтальное)" — пропорция словами, чтобы было от чего плясать."""
    from math import gcd
    g = gcd(w, h)
    a, b = w // g, h // g
    known = {(16, 9): '16:9', (9, 16): '9:16', (4, 3): '4:3', (3, 4): '3:4', (3, 2): '3:2', (2, 3): '2:3',
             (1, 1): '1:1', (21, 9): '21:9', (64, 27): '21:9'}
    ratio = known.get((a, b)) or (f'{a}:{b}' if a <= 50 and b <= 50 else f'{w / h:.2f}:1')
    orient = tr('горизонтальное') if w > h else (tr('вертикальное') if h > w else tr('квадратное'))
    return f'{w}x{h} ({ratio}, {orient})'


def unique_resized_path(base, tag):
    """Имя вида "<имя>_1024x768.mp4"; если уже существует — "_2", "_3"... (ничего не затирается)."""
    candidate = f'{base}_{tag}.mp4'
    n = 2
    while os.path.exists(candidate):
        candidate = f'{base}_{tag}_{n}.mp4'
        n += 1
    return candidate


def resize_video_local():
    """Режим 4: изменение размера кадра (разрешения) уже скачанных видео, один файл или несколько."""
    print(tr('\n===================================================\n    ИЗМЕНЕНИЕ РАЗМЕРА КАДРА ВИДЕО\n==================================================='))
    if not ffmpeg_path:
        print(tr('\n[ОШИБКА]: ffmpeg не найден (imageio-ffmpeg не установлен). Перезапустите утилиту для автонастройки.'))
        input(tr('Нажмите Enter для выхода...')); sys.exit()
    ensure_fresh_ffmpeg()
    raw = input(tr('Перетащите в окно один или несколько видеофайлов (или папку с видео) и нажмите Enter:\n')).strip()
    files = [f for f in parse_dropped_paths(raw) if f.lower().endswith(VIDEO_EXTS)]
    if not files:
        print(tr('\n[ОШИБКА]: не найдено ни одного видеофайла.'))
        input(tr('Нажмите Enter для выхода...')); sys.exit()

    print(tr('\nТекущий размер кадра:'))
    for f in files:
        info = video_info(f)
        if info:
            w0, h0, secs = info
            dur = f', {int(secs // 60)}:{int(secs % 60):02d}' if secs else ''
            print(f'   {os.path.basename(f)}: {describe_size(w0, h0)}{dur}')
        else:
            print(tr('   {0}: размер определить не удалось').format(os.path.basename(f)))

    print(tr('\nНовый размер кадра в пикселях, ширина x высота (напр. 1024x768).\nМожно одно число — ширину (напр. 1280), тогда высота подберётся по пропорциям.\nГотовые варианты: 1 - 1920x1080, 2 - 1280x720, 3 - 1024x768, 4 - 854x480'))
    raw_size = input(tr('РАЗМЕР: ')).strip()
    raw_size = {'1': '1920x1080', '2': '1280x720', '3': '1024x768', '4': '854x480'}.get(raw_size, raw_size)
    size = parse_size(raw_size)
    if not size:
        print(tr('\n[ОШИБКА]: не понял размер. Пример: 1024x768 или 1280.'))
        input(tr('Нажмите Enter для выхода...')); sys.exit()
    w, h = even(size[0]), (even(size[1]) if size[1] else None)

    how, tag = 'fit', (f'{w}x{h}' if h else f'w{w}')
    if h:
        print(tr('\nЕсли пропорции видео и нового размера не совпадают (напр. 1800x1200 -> 1024x768):\n1 - Вписать без искажений (кадр может выйти чуть меньше по одной стороне, напр. 1024x683)\n2 - Ровно по размеру, лишнее по краям обрезать\n3 - Ровно по размеру, добавить чёрные полосы'))
        c = input(tr('Ваш выбор (1, 2 или 3; Enter = 1): ')).strip()
        how = {'2': 'crop', '3': 'pad'}.get(c, 'fit')
        tag = {'fit': f'max{w}x{h}', 'crop': f'{w}x{h}_crop', 'pad': f'{w}x{h}_pad'}[how]

    vf = resize_filter(w, h, how)
    quiet = ['-hide_banner', '-loglevel', 'error', '-stats']
    video_args = ['-vf', vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']

    done, failed = [], []
    for i, src in enumerate(files, 1):
        out_path = unique_resized_path(os.path.splitext(src)[0], tag)
        print(f'\n[{i}/{len(files)}] {os.path.basename(src)}')
        # Звук копируем без пересжатия; если его формат не подходит для MP4 — перекодируем в AAC
        r = subprocess.run([ffmpeg_path, '-y', '-i', src] + video_args + ['-c:a', 'copy'] + quiet + [out_path])
        if r.returncode != 0:
            print(tr('   Звук в другом формате — перекодирую в AAC...'))
            r = subprocess.run([ffmpeg_path, '-y', '-i', src] + video_args + ['-c:a', 'aac', '-b:a', '192k'] + quiet + [out_path])
        if r.returncode == 0 and os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
            done.append(out_path)
        else:
            failed.append(src)
            try: os.remove(out_path)
            except Exception: pass

    print('\n' + '='*50 + tr('\nГОТОВО: обработано {0} из {1}. Новые файлы лежат рядом с исходными.').format(len(done), len(files)))
    for p in done: print('  ' + p)
    if failed:
        print(tr('\nНе удалось обработать:'))
        for p in failed: print('  ' + p)
    print('='*50)
    input(tr('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...'))
    sys.exit()


def unique_suffix_path(base, suffix):
    """Имя вида "<имя>_stab.mp4"; если уже существует — "_stab_2.mp4" и т.д. (ничего не затирается)."""
    candidate = f'{base}_{suffix}.mp4'
    n = 2
    while os.path.exists(candidate):
        candidate = f'{base}_{suffix}_{n}.mp4'
        n += 1
    return candidate


def stabilize_video_local():
    """Режим 5: стабилизация дрожащего видео (vidstab, 2 прохода) и/или шумодав с резкостью."""
    import tempfile, shutil
    print(tr('\n===================================================\n    СТАБИЛИЗАЦИЯ И УЛУЧШЕНИЕ ВИДЕО\n==================================================='))
    if not ffmpeg_path:
        print(tr('\n[ОШИБКА]: ffmpeg не найден (imageio-ffmpeg не установлен). Перезапустите утилиту для автонастройки.'))
        input(tr('Нажмите Enter для выхода...')); sys.exit()
    ensure_fresh_ffmpeg()
    raw = input(tr('Перетащите в окно один или несколько видеофайлов (или папку с видео) и нажмите Enter:\n')).strip()
    files = [f for f in parse_dropped_paths(raw) if f.lower().endswith(VIDEO_EXTS)]
    if not files:
        print(tr('\n[ОШИБКА]: не найдено ни одного видеофайла.'))
        input(tr('Нажмите Enter для выхода...')); sys.exit()

    print(tr('\nЧто сделать?\n1 - Стабилизировать (убрать дрожание камеры) + немного резкости\n2 - Убрать шум, добавить резкость и чуть контраста (без стабилизации)\n3 - И то, и другое'))
    what = input(tr('Ваш выбор (1, 2 или 3; Enter = 1): ')).strip() or '1'
    stab = what in ('1', '3')
    clean = what in ('2', '3')
    smoothing = 30
    if stab:
        print(tr('\nСила сглаживания: 1 - слабая (лёгкая тряска), 2 - средняя, 3 - сильная (съёмка на ходу)'))
        smoothing = {'1': 15, '3': 50}.get(input(tr('Ваш выбор (1, 2 или 3; Enter = 2): ')).strip(), 30)
    suffix = {'1': 'stab', '2': 'clean', '3': 'stab_clean'}.get(what, 'stab')
    quiet = ['-hide_banner', '-loglevel', 'error', '-stats']
    enc = ['-c:v', 'libx264', '-crf', '23', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart']

    done, failed = [], []
    for i, src in enumerate(files, 1):
        out_path = unique_suffix_path(os.path.splitext(src)[0], suffix)
        print(f'\n[{i}/{len(files)}] {os.path.basename(src)}')
        # Файл движения vidstab пишем во временную папку и передаём относительным именем:
        # путь вида C:\... внутри фильтра ffmpeg ломается на двоеточии
        work = tempfile.mkdtemp(prefix='stab_')
        try:
            filters = []
            if stab:
                print(tr('   Проход 1 из 2: анализ дрожания...'))
                r = subprocess.run([ffmpeg_path, '-y', '-i', src, '-vf', 'vidstabdetect=shakiness=8:accuracy=15:result=motion.trf',
                                    '-f', 'null', '-'] + quiet, cwd=work)
                if r.returncode != 0 or not os.path.isfile(os.path.join(work, 'motion.trf')):
                    failed.append(src); continue
                filters.append(f'vidstabtransform=input=motion.trf:smoothing={smoothing}:zoom=2')
                if not clean: filters.append('unsharp=5:5:0.6')
                print(tr('   Проход 2 из 2: стабилизация...'))
            if clean:
                filters.append('hqdn3d=3:3:6:6,unsharp=5:5:0.8,eq=contrast=1.05:saturation=1.1')
            vf = ','.join(filters)
            r = subprocess.run([ffmpeg_path, '-y', '-i', src, '-vf', vf] + enc + ['-c:a', 'copy'] + quiet + [out_path], cwd=work)
            if r.returncode != 0:
                print(tr('   Звук в другом формате — перекодирую в AAC...'))
                r = subprocess.run([ffmpeg_path, '-y', '-i', src, '-vf', vf] + enc + ['-c:a', 'aac', '-b:a', '192k'] + quiet + [out_path], cwd=work)
            if r.returncode == 0 and os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
                done.append(out_path)
            else:
                failed.append(src)
                try: os.remove(out_path)
                except Exception: pass
        finally:
            shutil.rmtree(work, ignore_errors=True)

    print('\n' + '='*50 + tr('\nГОТОВО: обработано {0} из {1}. Новые файлы лежат рядом с исходными.').format(len(done), len(files)))
    for p in done: print('  ' + p)
    if failed:
        print(tr('\nНе удалось обработать:'))
        for p in failed: print('  ' + p)
    print('='*50)
    input(tr('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...'))
    sys.exit()


SETTINGS_PATH = os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'EngineeringAIToolkit', 'downloader_settings.json')


def load_settings():
    import json
    try:
        with open(SETTINGS_PATH, encoding='utf-8') as f: return json.load(f)
    except Exception: return {}


def save_settings(data):
    import json
    try:
        os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
        with open(SETTINGS_PATH, 'w', encoding='utf-8') as f: json.dump(data, f, ensure_ascii=False, indent=1)
    except Exception as e: print(tr('[ВНИМАНИЕ] Не удалось запомнить настройку: {0}').format(e))


def pick_folder_dialog(initial):
    """Окно выбора папки Windows. Возвращает путь; '' — выбор отменён; None — окно не открылось.
    Портативный Python (ai_env) идёт без tkinter, поэтому окно рисует PowerShell (есть в любой Windows)."""
    ps = ("Add-Type -AssemblyName System.Windows.Forms;"
          "$d = New-Object System.Windows.Forms.FolderBrowserDialog;"
          "$d.Description = $env:DL_TITLE; $d.ShowNewFolderButton = $true;"
          "$d.SelectedPath = $env:DL_INITIAL;"
          "$owner = New-Object System.Windows.Forms.Form -Property @{TopMost = $true};"
          # путь передаётся в base64: вывод PowerShell в другой программе портит кириллицу в именах папок
          "if ($d.ShowDialog($owner) -eq 'OK') { [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($d.SelectedPath)) }")
    print(tr('[СИСТЕМА] Открываю окно выбора папки (может появиться за другими окнами)...'))
    try:
        import base64
        # -EncodedCommand (UTF-16LE в base64): кириллица в тексте команды через -Command доходит искажённой
        encoded = base64.b64encode(ps.encode('utf-16-le')).decode('ascii')
        r = subprocess.run(['powershell', '-NoProfile', '-STA', '-EncodedCommand', encoded], capture_output=True,
                           env={**os.environ, 'DL_INITIAL': initial, 'DL_TITLE': tr('Куда сохранять скачанное')})
        if r.returncode != 0: return None
        out = r.stdout.strip()
        return os.path.normpath(base64.b64decode(out).decode('utf-8')) if out else ''
    except Exception:
        return None


def choose_output_folder(default_dir):
    """Папка для готовых файлов. Выбор запоминается — в следующий раз достаточно нажать Enter."""
    settings = load_settings()
    current = settings.get('output_dir')
    if not current or not os.path.isdir(current): current = default_dir
    print(tr('\nКуда сохранить результат?\n   Сейчас: {0}\nEnter - сюда | 1 - выбрать папку в окне | или вставьте путь к папке').format(current))
    ans = input(tr('Ваш выбор: ')).strip().strip('"').strip("'")
    if not ans: return current
    new = pick_folder_dialog(current) if ans == '1' else ans
    if new is None:
        print(tr('[ВНИМАНИЕ] Окно выбора папки не открылось. Вставьте путь к папке (Enter — сохранить туда же):'))
        new = input(tr('Папка: ')).strip().strip('"').strip("'")
    if not new:
        print(tr('[СИСТЕМА] Папка не выбрана — сохраняю туда же.')); return current
    try:
        os.makedirs(new, exist_ok=True)
    except Exception as e:
        print(tr('[ОШИБКА] Не удалось открыть папку ({0}) — сохраняю туда же.').format(e)); return current
    settings['output_dir'] = new; save_settings(settings)
    print(tr('[СИСТЕМА] Запомнил: {0}').format(new))
    return new


print(tr('===================================================\n    УНИВЕРСАЛЬНЫЙ СКАЧИВАТЕЛЬ МЕДИА (ВЕРСИЯ 8.0.3)\n==================================================='))
print(tr('Что делаем?\n1 - Скачать видео/аудио по ссылке\n2 - Обрезать уже скачанный файл на компьютере\n3 - Извлечь звук из уже скачанных видеофайлов\n4 - Изменить размер кадра видео (напр. 1800x1200 -> 1024x768)\n5 - Стабилизировать дрожащее видео / убрать шум'))
mode_choice = input(tr('Ваш выбор (1-5): ')).strip()
if mode_choice == '2':
    cut_local_file()
elif mode_choice == '3':
    extract_audio_local()
elif mode_choice == '4':
    resize_video_local()
elif mode_choice == '5':
    stabilize_video_local()

print(tr('\nВставьте ссылку на ролик (YouTube, VK, TikTok, Instagram, RuTube и др.):'))
url_input = input(tr('ССЫЛКА: ')).strip()
if not url_input: sys.exit()

url_lower = url_input.lower()
is_instagram = "instagram.com" in url_lower
is_tiktok = "tiktok.com" in url_lower or "vt.tiktok" in url_lower or "vm.tiktok" in url_lower

if is_instagram:
    print(tr('\n[ВНИМАНИЕ] Обнаружена ссылка на Instagram!'))
    print(tr('Если доступ к Instagram у вас через VPN — убедитесь, что он сейчас включён.'))
    print(tr('Чтобы обойти блокировку роботов, выберите ваш браузер:\n   0 - Не импортировать (скачать как гость)\n   1 - Google Chrome\n   2 - Яндекс.Браузер (Yandex)\n   3 - Opera\n   4 - Microsoft Edge'))
    browser_choice = input(tr('Ваш выбор: ')).strip()
elif is_tiktok:
    print(tr('\n[ВНИМАНИЕ] Обнаружена ссылка на защищенную соцсеть (TikTok)!\nЧтобы обойти блокировку роботов, выберите ваш браузер:\n   0 - Не импортировать (скачать как гость)\n   1 - Google Chrome\n   2 - Яндекс.Браузер (Yandex)\n   3 - Opera\n   4 - Microsoft Edge'))
    browser_choice = input(tr('Ваш выбор: ')).strip()
else: browser_choice = "0"

print(tr('\nВыберите формат извлечения:\n1 - Скачать ВИДЕО (.mp4)\n2 - Извлечь только чистый ЗВУК (.mp3) для Claude'))
choice = input(tr('Ваш выбор (1 или 2): ')).strip()

def get_downloads_folder():
    """Возвращает РЕАЛЬНЫЙ путь к папке "Загрузки" по данным самой Windows —
    учитывает случаи, когда папка перенесена (например, через OneDrive
    "Резервное копирование папок"), а не всегда лежит в
    C:\\Users\\<Имя>\\Downloads. Если определить не удалось (например,
    запуск не на Windows) — используется стандартный путь как раньше.
    """
    try:
        import ctypes

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", ctypes.c_ulong),
                ("Data2", ctypes.c_ushort),
                ("Data3", ctypes.c_ushort),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        # FOLDERID_Downloads — постоянный системный идентификатор Windows
        folderid_downloads = GUID(
            0x374DE290, 0x123F, 0x4565,
            (ctypes.c_ubyte * 8)(0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B)
        )

        path_ptr = ctypes.c_wchar_p()
        result = ctypes.windll.shell32.SHGetKnownFolderPath(
            ctypes.byref(folderid_downloads), 0, 0, ctypes.byref(path_ptr)
        )
        if result == 0 and path_ptr.value and os.path.isdir(path_ptr.value):
            real_path = path_ptr.value
            ctypes.windll.ole32.CoTaskMemFree(path_ptr)
            return real_path
    except Exception:
        pass
    return os.path.join(os.path.expanduser('~'), 'Downloads')


import tempfile
output_dir = choose_output_folder(get_downloads_folder())
# Куски и недокачанные файлы (.part, отдельные видео/звук до склейки) — в локальную временную папку Windows:
# она не синхронизируется с OneDrive, в отличие от "Загрузок", и в папку результата попадает только готовый файл
temp_dir = os.path.join(tempfile.gettempdir(), 'EngineeringAIToolkit_downloader')
os.makedirs(temp_dir, exist_ok=True)
path_args = ['-P', f'home:{output_dir}', '-P', f'temp:{temp_dir}']

cmd = [sys.executable, '-m', 'yt_dlp', url_input, '-o', '%(title)s.%(ext)s', '--no-mtime', '--remote-components', 'ejs:github', '--impersonate', 'chrome']
if ffmpeg_path: cmd += ['--ffmpeg-location', ffmpeg_path]
if deno_path: cmd += ['--js-runtimes', f'deno:{deno_path}']
if is_tiktok: cmd += ['--extractor-args', 'tiktok:api_hostname=api22-normal-c-alisg.tiktokv.com']


def detect_local_proxy():
    """Локальный SOCKS-прокси VPN-клиента (Happ, v2rayN и т.п. слушают 127.0.0.1:10808).
    Свежие yt-dlp ищут адрес сайта через Windows, а не через VPN: если служба DNS (svchost)
    исключена из туннеля, Instagram и др. дают "Could not resolve host". socks5h — адрес ищет прокси.
    Переменная DOWNLOADER_PROXY: свой адрес прокси или off (не использовать)."""
    env = os.environ.get('DOWNLOADER_PROXY', '').strip()
    if env.lower() == 'off': return None
    if env: return env
    import socket
    try:
        with socket.create_connection(('127.0.0.1', 10808), timeout=0.5):
            return 'socks5h://127.0.0.1:10808'
    except OSError:
        return None


proxy_url = detect_local_proxy()
if proxy_url:
    cmd += ['--proxy', proxy_url]
    print(tr('[СИСТЕМА] Найден локальный прокси VPN, качаю через него: {0}').format(proxy_url))

# ВЫЧИСЛЯЕМ ПРЯМОЙ ПУТЬ К ПРОФИЛЮ ЯНДЕКСА ДЛЯ ПОДМЕНЫ CHROMIUM
user_home = os.path.expanduser('~')
yandex_profile_path = os.path.join(user_home, 'AppData', 'Local', 'Yandex', 'YandexBrowser', 'User Data')

if browser_choice == "1": cmd += ['--cookies-from-browser', 'chrome']
elif browser_choice == "2": 
    # Жестко связываем движок Chromium с физической папкой Яндекса на компьютере
    cmd += ['--cookies-from-browser', f'chromium:{yandex_profile_path}']
elif browser_choice == "3": cmd += ['--cookies-from-browser', 'opera']
elif browser_choice == "4": cmd += ['--cookies-from-browser', 'edge']

if choice == "2":
    print(tr('\n[СИСТЕМА] Настраиваю извлечение аудиопотока в MP3...')); cmd += ['-x', '--audio-format', 'mp3', '--audio-quality', '0']
else:
    print(tr('\nВыберите желаемое качество видео:\n1 - Максимальное (4K / 2K / 1080p)\n2 - Оптимальное (Строго 1080p)\n3 - Экономное (720p)\n4 - Ультра-легкое (480p / 360p)'))
    q_choice = input(tr('Ваш выбор (1, 2, 3 или 4): ')).strip()
    # Сортировка вместо фильтров: "res:480" = самое большое не выше 480p, а если сайт такого не даёт или не
    # сообщает высоту — ближайшее к 480p. Раньше последний запасной вариант "b" был без ограничения,
    # и на таких сайтах вместо 480p качалось 1080p.
    max_height = {"2": 1080, "3": 720, "4": 480}.get(q_choice)
    sort_str = (f'res:{max_height},' if max_height else '') + 'ext:mp4:m4a'
    print(tr('\n[СИСТЕМА] Настраиваю скачивание видеопотока...')); cmd += ['-f', 'bv*+ba/b', '-S', sort_str]

print(tr('\nСкачать ролик целиком или только фрагмент?\n1 - Целиком\n2 - Только фрагмент (укажу время начала и конца)'))
fragment_choice = input(tr('Ваш выбор (1 или 2): ')).strip()
if fragment_choice == '2':
    print(tr('\nВремя НАЧАЛА фрагмента (напр. 00:01:30, 1:30 или 90 — секунды). Пусто = с начала ролика.'))
    frag_start = input(tr('НАЧАЛО: ')).strip() or '0'
    print(tr('Время ОКОНЧАНИЯ фрагмента (в том же формате). Пусто = до конца ролика.'))
    frag_end = input(tr('ОКОНЧАНИЕ: ')).strip() or 'inf'
    # --download-sections качает с сервиса только нужный кусок (экономит трафик и время),
    # --force-keyframes-at-cuts нужен, чтобы обрезка была точной, а не по ближайшему опорному кадру
    sections_args = ['--download-sections', f'*{frag_start}-{frag_end}', '--force-keyframes-at-cuts']
    # Если сервер не даст вырезать фрагмент напрямую, ролик скачается целиком и будет перекодирован локально
    downscale_fallback = ask_downscale(tr('\nЕсли придётся резать локально — уменьшить видео до 1080p для ускорения? (y/N): ')) if choice != "2" else False
else:
    sections_args = []
    downscale_fallback = False


def run_ytdlp(command):
    """Запускает yt-dlp. Возвращает (успех, путь_к_итоговому_файлу или None).
    Путь берётся через --print-to-file, при этом обычный вывод прогресса сохраняется."""
    import tempfile
    fd, tmp = tempfile.mkstemp(suffix='.txt'); os.close(fd)
    try:
        r = subprocess.run(command + ['--print-to-file', 'after_move:filepath', tmp])
        path = None
        try:
            with open(tmp, encoding='utf-8') as f:
                lines = [l.strip() for l in f if l.strip()]
            if lines: path = lines[-1]
        except Exception: pass
        return r.returncode == 0, path
    finally:
        try: os.remove(tmp)
        except Exception: pass


def cut_after_download(full_path, start_txt, end_txt):
    """Запасной путь: вырезает фрагмент из уже скачанного целиком файла (точно, с пересжатием)."""
    start_sec = parse_time(start_txt)
    duration_args = []
    if end_txt and end_txt != 'inf':
        end_sec = parse_time(end_txt)
        if end_sec <= start_sec:
            raise ValueError(tr('время окончания должно быть позже времени начала'))
        duration_args = ['-t', str(end_sec - start_sec)]
    base, ext = os.path.splitext(os.path.join(output_dir, os.path.basename(full_path)))
    end_val = (start_sec + float(duration_args[1])) if duration_args else None
    out_path = unique_cut_path(base, ext, start_sec, end_val)
    ff = [ffmpeg_path, '-y', '-ss', str(start_sec), '-i', full_path] + duration_args + reencode_args(ext, downscale_fallback) + [out_path]
    subprocess.run(ff, check=True)
    return out_path


def report_resolution(path):
    """Печатает реальное разрешение готового видео — сразу видно, совпало ли с выбранным качеством."""
    if not path or not ffmpeg_path or not os.path.isfile(path) or choice == "2": return
    info = video_info(path)
    if info: print(tr('Разрешение файла: {0}x{1}').format(info[0], info[1]))


print(tr('Запускаю фоновый поток извлечения... Пожалуйста, подождите...\n'))
try:
    ok, final_path = run_ytdlp(cmd + path_args + sections_args)
    if ok:
        print('\n' + '='*50 + tr('\nУСПЕШНО! Файл сохранён здесь:\n{0}').format(final_path or output_dir))
        report_resolution(final_path)
        print('='*50)
    elif sections_args and ffmpeg_path:
        # Сервер (например, VK) отклонил прямое вырезание фрагмента (HTTP 400) — качаем целиком и режем локально.
        # Полный ролик кладём во временную папку: в папку результата попадает только фрагмент.
        print(tr('\n[СИСТЕМА] Прямая загрузка фрагмента не удалась. Скачиваю ролик целиком и вырежу фрагмент локально...\n'))
        ok, full_path = run_ytdlp(cmd + ['-P', f'home:{temp_dir}', '-P', f'temp:{temp_dir}'])
        if not ok or not full_path or not os.path.isfile(full_path):
            raise RuntimeError(tr('не удалось скачать ролик целиком'))
        print(tr('\n[СИСТЕМА] Вырезаю фрагмент из скачанного файла...\n'))
        out_path = cut_after_download(full_path, frag_start, frag_end)
        print('\n' + '='*50 + tr('\nУСПЕШНО! Фрагмент сохранён здесь:\n{0}').format(out_path))
        report_resolution(out_path)
        print('='*50)
        if is_yes(input(tr('\nСохранить и полный ролик рядом с фрагментом? (y/N): '))):
            import shutil
            try: print(tr('Полный ролик: ') + shutil.move(full_path, output_dir))
            except Exception as e: print(tr('Не удалось перенести: {0}').format(e))
        else:
            try: os.remove(full_path); print(tr('Полный ролик удалён из временной папки.'))
            except Exception as e: print(tr('Не удалось удалить: {0}').format(e))
    else:
        hint = '' if proxy_url else (tr('\nЕсли выше "Could not resolve host" — сайт заблокирован провайдером: включите VPN или задайте прокси (переменная DOWNLOADER_PROXY, напр. socks5h://127.0.0.1:10808).'))
        raise RuntimeError(tr('yt-dlp завершился с ошибкой') + hint)
except Exception as e: print(tr('\n[ОШИБКА СКАЧИВАНИЯ]: {0}').format(e))
input(tr('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...'))
