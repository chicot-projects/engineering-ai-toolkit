import os
import sys
import subprocess
import warnings

warnings.filterwarnings("ignore", category=RuntimeWarning)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n import tr

# ЗАВИСИМОСТИ ТОЛЬКО ДЛЯ ВИДЕО/АУДИО (тяжелые библиотеки — Whisper, MoviePy)
required_libraries = {
    'whisper': 'openai-whisper',
    'moviepy': 'moviepy',
    'imageio_ffmpeg': 'imageio-ffmpeg'
}

missing_libraries = []
for mod_name, pip_name in required_libraries.items():
    try:
        __import__(mod_name)
    except ImportError:
        missing_libraries.append(pip_name)

if missing_libraries:
    print('===================================================')
    print(tr('[СИСТЕМА] АВТОМАТИЧЕСКАЯ НАСТРОЙКА PORTABLE-СРЕДЫ'))
    print('===================================================')
    print(tr('Загружаю и настраиваю необходимые компоненты...'))
    print(tr('Пакеты к установке: {0}').format(", ".join(missing_libraries)))
    print(tr('Это займет некоторое время (тяжелые ML-библиотеки)...'))
    print()

    print(tr('[ДИАГНОСТИКА] Интерпретатор: {0}').format(sys.executable))

    # ВАЖНО ДЛЯ РАЗМЕРА ФЛЕШКИ: если ставить openai-whisper напрямую, pip по
    # умолчанию подтянет версию torch с поддержкой видеокарты NVIDIA (CUDA) —
    # это 2-3 ГБ лишнего веса, хотя скрипт ниже жёстко использует device='cpu'
    # и видеокарта ему вообще не нужна. Ставим сначала CPU-only torch с
    # официального индекса — это сокращает вес примерно до 400-500 МБ.
    if 'openai-whisper' in missing_libraries:
        print(tr('Ставлю облегчённую CPU-версию PyTorch (без поддержки видеокарты)...'))
        try:
            subprocess.run(
                [sys.executable, '-m', 'pip', 'install', 'torch',
                 '--index-url', 'https://download.pytorch.org/whl/cpu',
                 '--no-cache-dir'],
                check=True
            )
        except Exception as e:
            print(tr('[ПРЕДУПРЕЖДЕНИЕ] Не удалось поставить облегчённый torch отдельно: {0}').format(e))
            print(tr('Продолжаю — openai-whisper поставит torch самостоятельно (может занять больше места).'))

    install_candidates = [
        [sys.executable, '-m', 'pip', 'install'],
        ['python', '-m', 'pip', 'install'],
        ['py', '-m', 'pip', 'install'],
    ]
    last_error = None
    installed_ok = False
    for cmd_prefix in install_candidates:
        try:
            subprocess.run(cmd_prefix + missing_libraries + ['--no-cache-dir'], check=True)
            installed_ok = True
            break
        except Exception as e:
            last_error = e
            print(tr('[ПОПЫТКА НЕ УДАЛАСЬ] {0}: {1}').format(cmd_prefix[0], e))
            continue

    if installed_ok:
        print(tr('\n[СИСТЕМА] Все компоненты успешно интегрированы в окружение!'))
        input(tr('Нажмите Enter, чтобы закрыть окно, и запустите утилиту заново.'))
        sys.exit()
    else:
        print(tr('\n[ОШИБКА АВТОУСТАНОВКИ]: {0}').format(last_error))
        print(tr('Не удалось найти рабочий python.exe для установки библиотек.'))
        print(tr('Попробуйте вручную выполнить в командной строке: python -m pip install ') + ' '.join(missing_libraries))
        input(tr('Нажмите Enter для выхода...'))
        sys.exit()

import whisper
from core_paths import parse_dragged_paths, scan_files, split_text_with_overlap, parse_time_to_seconds

# ВАЖНО ДЛЯ ПОРТАТИВНОСТИ: по умолчанию Whisper кладёт скачанную модель (~150 МБ)
# в домашнюю папку пользователя (C:\Users\...\.cache\whisper) — то есть остаётся
# на компьютере даже после того, как флешку вынули. Перенаправляем модель
# внутрь ai_env на самой флешке.
# Автоопределение режима: если рядом есть папка ai_env — значит это портативный
# запуск с флешки, и модель Whisper (~150 МБ) нужно кэшировать ТУДА, а не в
# домашнюю папку пользователя. Если ai_env нет — значит это обычная локальная
# установка на компьютер, и можно спокойно использовать стандартный кэш Whisper
# (~/.cache/whisper) — портативность тут не нужна, ничего страшного, что модель
# останется на диске навсегда.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_AI_ENV_DIR = os.path.join(_SCRIPT_DIR, 'ai_env')
if os.path.isdir(_AI_ENV_DIR):
    WHISPER_MODELS_DIR = os.path.join(_AI_ENV_DIR, 'whisper_models')
    os.makedirs(WHISPER_MODELS_DIR, exist_ok=True)
else:
    WHISPER_MODELS_DIR = None  # Whisper сам использует свой стандартный кэш


# === КОНВЕРТЕР (FFMPEG): НАЧАЛО =====================================
# Режим 5 для видеофайлов и режим 3 для аудиофайлов.
# Портативность: ffmpeg ищется СНАЧАЛА в Tools/FFmpegPortable/bin (если
# положить туда ffmpeg.exe — он имеет приоритет), затем берётся тот, что уже
# лежит внутри ai_env (пакет imageio-ffmpeg), затем — системный из PATH.
# Ничего не пишется на компьютер, всё остаётся на флешке.
import re
import shutil
import time

_FFMPEG_EXE = None
_VIDEO_ENCODER = None


def find_ffmpeg():
    """Возвращает путь к ffmpeg или None."""
    global _FFMPEG_EXE
    if _FFMPEG_EXE:
        return _FFMPEG_EXE
    for sub in (os.path.join('FFmpegPortable', 'bin'), 'FFmpegPortable'):
        for exe in ('ffmpeg.exe', 'ffmpeg'):
            cand = os.path.join(_SCRIPT_DIR, sub, exe)
            if os.path.isfile(cand):
                _FFMPEG_EXE = cand
                return cand
    try:
        import imageio_ffmpeg
        cand = imageio_ffmpeg.get_ffmpeg_exe()
        if cand and os.path.isfile(cand):
            _FFMPEG_EXE = cand
            return cand
    except Exception:
        pass
    cand = shutil.which('ffmpeg')
    if cand:
        _FFMPEG_EXE = cand
    return _FFMPEG_EXE


def probe_duration(ffmpeg, path):
    """Длительность файла в секундах (через `ffmpeg -i`, ffprobe не нужен)."""
    try:
        r = subprocess.run([ffmpeg, '-hide_banner', '-i', path],
                           capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        m = re.search(r'Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)', r.stderr)
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    except Exception:
        pass
    return None


def pick_video_encoder(ffmpeg):
    """h264_qsv (Intel Quick Sync — есть на Iris Xe), если реально работает;
    иначе libx264 на процессоре. Результат проверяется пробным кодированием."""
    global _VIDEO_ENCODER
    if _VIDEO_ENCODER:
        return _VIDEO_ENCODER
    _VIDEO_ENCODER = 'libx264'
    try:
        r = subprocess.run([ffmpeg, '-hide_banner', '-encoders'],
                           capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        if 'h264_qsv' in r.stdout:
            t = subprocess.run(
                [ffmpeg, '-hide_banner', '-loglevel', 'error',
                 '-f', 'lavfi', '-i', 'color=c=black:s=320x240:d=0.3:r=25',
                 '-c:v', 'h264_qsv', '-f', 'null', '-'],
                capture_output=True, timeout=30)
            if t.returncode == 0:
                _VIDEO_ENCODER = 'h264_qsv'
    except Exception:
        pass
    return _VIDEO_ENCODER


def unique_path(path):
    """Никогда не перезаписываем существующие файлы: добавляем (1), (2)..."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 1
    while os.path.exists(f'{base} ({i}){ext}'):
        i += 1
    return f'{base} ({i}){ext}'


_PROGRESS_RE = re.compile(
    r'^(frame|fps|stream_\d+_\d+_q|bitrate|total_size|out_time_us|out_time_ms|'
    r'out_time|dup_frames|drop_frames|speed|progress)=')


def run_ffmpeg(ffmpeg, args, out_path, duration):
    """Запускает ffmpeg с прогрессом в процентах.
    Возвращает ('ok'|'fail'|'cancelled', текст_ошибки)."""
    cmd = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-nostdin', '-y',
           '-progress', 'pipe:1', '-nostats'] + args + [out_path]
    err_tail = []
    last_shown = -1
    speed = ''
    proc = None
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding='utf-8', errors='replace')
        for raw in proc.stdout:
            line = raw.strip()
            if not line:
                continue
            if line.startswith('speed='):
                speed = line.split('=', 1)[1].strip()
            if line.startswith('out_time_us=') or line.startswith('out_time_ms='):
                try:
                    cur = int(line.split('=', 1)[1]) / 1_000_000
                except ValueError:
                    continue
                if cur < 0:
                    continue
                if duration:
                    pct = min(100.0, cur / duration * 100)
                    if int(pct) != last_shown:
                        last_shown = int(pct)
                        extra = tr('  (скорость {0})').format(speed) if speed and speed != 'N/A' else ''
                        print(tr('\r   Прогресс: {0:5.1f}%{1}   ').format(pct, extra), end='', flush=True)
                else:
                    if int(cur) != last_shown:
                        last_shown = int(cur)
                        print(tr('\r   Обработано: {0} сек   ').format(int(cur)), end='', flush=True)
            elif not _PROGRESS_RE.match(line):
                err_tail.append(line)
                err_tail = err_tail[-12:]
        proc.wait()
        print()
        if proc.returncode == 0:
            return 'ok', ''
        if os.path.exists(out_path):
            try:
                os.remove(out_path)
            except OSError:
                pass
        return 'fail', '\n'.join(err_tail)
    except KeyboardInterrupt:
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=10)
            except Exception:
                pass
        print()
        if os.path.exists(out_path):
            try:
                os.remove(out_path)
            except OSError:
                pass
        return 'cancelled', ''
    except Exception as e:
        return 'fail', str(e)


def ask_number(prompt, default):
    s = input(prompt).strip().replace(',', '.')
    if not s:
        return default
    try:
        v = float(s)
        return v if v > 0 else default
    except ValueError:
        return default


AUDIO_FORMATS = {
    '1': (tr('MP3 (192 кбит/с)'), '.mp3', ['-c:a', 'libmp3lame', '-b:a', '192k']),
    '2': (tr('WAV (без сжатия)'), '.wav', ['-c:a', 'pcm_s16le']),
    '3': (tr('M4A (AAC, 192 кбит/с)'), '.m4a', ['-c:a', 'aac', '-b:a', '192k']),
    '4': ('OGG (Vorbis)', '.ogg', ['-c:a', 'libvorbis', '-q:a', '5']),
}
WHISPER_AUDIO = (tr('MP3 моно 16 кГц для распознавания'), '.mp3',
                 ['-ac', '1', '-ar', '16000', '-c:a', 'libmp3lame', '-b:a', '64k'])


def ask_audio_job(for_video):
    print(tr('Выберите формат звука:'))
    for k, (label, _, _) in AUDIO_FORMATS.items():
        print(f'{k} - {label}')
    print('5 - ' + WHISPER_AUDIO[0] + tr(' (маленький файл)'))
    c = input(tr('Формат (1-5): ')).strip()
    if c == '5':
        label, ext, codec = WHISPER_AUDIO
        return {'kind': 'audio', 'label': label, 'ext': ext, 'codec': codec,
                'suffix': tr('_для_whisper'), 'plain_name': False}
    if c in AUDIO_FORMATS:
        label, ext, codec = AUDIO_FORMATS[c]
        return {'kind': 'audio', 'label': label, 'ext': ext, 'codec': codec,
                'suffix': '_converted', 'plain_name': for_video}
    return None


def ask_video_job():
    print(tr('[КОНВЕРТЕР ВИДЕО] Выберите пресет:'))
    print(tr('1 - MP4 универсальный (H.264 + AAC) — подходит для любого устройства'))
    print(tr('2 - MP4 высокое качество (файл крупнее, кодирование дольше)'))
    print(tr('3 - Сжать под заданный размер (например, до 25 МБ для почты/мессенджера)'))
    print(tr('4 - Уменьшить разрешение (1080p / 720p / 480p / 360p)'))
    print(tr('5 - Только звук (MP3 / WAV / M4A / OGG)'))
    print(tr('6 - Звук для распознавания (моно 16 кГц, маленький MP3)'))
    print(tr('7 - Сменить контейнер БЕЗ перекодирования (мгновенно, без потери качества)'))
    c = input(tr('Пресет (1-7): ')).strip()
    print()
    if c == '1':
        return {'kind': 'video', 'label': tr('MP4 универсальный'), 'crf': 23,
                'suffix': '_converted', 'ext': '.mp4'}
    if c == '2':
        return {'kind': 'video', 'label': tr('MP4 высокое качество'), 'crf': 18,
                'suffix': '_hq', 'ext': '.mp4'}
    if c == '3':
        mb = ask_number(tr('Целевой размер файла, МБ (Enter = 25): '), 25.0)
        return {'kind': 'video', 'label': tr('сжатие до ~{0:g} МБ').format(mb), 'size_mb': mb,
                'suffix': tr('_сжато'), 'ext': '.mp4'}
    if c == '4':
        print('1 - 1080p   2 - 720p   3 - 480p   4 - 360p')
        h = {'1': 1080, '2': 720, '3': 480, '4': 360}.get(input(tr('Разрешение (1-4, Enter = 720p): ')).strip(), 720)
        return {'kind': 'video', 'label': tr('уменьшение до {0}p').format(h), 'crf': 23, 'height': h,
                'suffix': f'_{h}p', 'ext': '.mp4'}
    if c == '5':
        return ask_audio_job(for_video=True)
    if c == '6':
        label, ext, codec = WHISPER_AUDIO
        return {'kind': 'audio', 'label': label, 'ext': ext, 'codec': codec,
                'suffix': tr('_для_whisper'), 'plain_name': False}
    if c == '7':
        print(tr('1 - MP4   2 - MKV (принимает почти любые кодеки)'))
        cont = input(tr('Контейнер (1-2, Enter = MP4): ')).strip()
        ext = '.mkv' if cont == '2' else '.mp4'
        return {'kind': 'remux', 'label': tr('смена контейнера на {0} (без перекодирования)').format(ext[1:].upper()),
                'suffix': '_converted', 'ext': ext}
    print(tr('[ОШИБКА] Неизвестный пресет.'))
    return None


def video_codec_args(encoder, crf=None, kbps=None):
    if encoder == 'h264_qsv':
        a = ['-c:v', 'h264_qsv', '-pix_fmt', 'nv12']
    else:
        a = ['-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p']
    if kbps:
        a += ['-b:v', f'{kbps}k', '-maxrate', f'{int(kbps * 1.3)}k', '-bufsize', f'{int(kbps * 2)}k']
    elif encoder == 'h264_qsv':
        a += ['-global_quality', str(crf)]
    else:
        a += ['-crf', str(crf)]
    return a


def build_video_args(src, encoder, job, kbps):
    if job.get('height'):
        # не увеличиваем маленькие видео; высота всегда чётная (требование H.264)
        vf = f"scale=-2:min({job['height']}\\,trunc(ih/2)*2)"
    else:
        vf = 'scale=trunc(iw/2)*2:trunc(ih/2)*2'
    audio_kbps = '128k' if job.get('size_mb') else '160k'
    return (['-i', src, '-map', '0:v:0', '-map', '0:a?', '-vf', vf]
            + video_codec_args(encoder, crf=job.get('crf'), kbps=kbps)
            + ['-c:a', 'aac', '-b:a', audio_kbps, '-movflags', '+faststart'])


def convert_one(ffmpeg, file_path, job, is_video):
    """Конвертирует один файл. Возвращает 'ok' | 'fail' | 'cancelled'."""
    file_dir = os.path.dirname(file_path)
    pure_name = os.path.splitext(os.path.basename(file_path))[0]
    duration = probe_duration(ffmpeg, file_path)
    kind = job['kind']

    suffix = job['suffix']
    if kind == 'audio' and is_video and job.get('plain_name'):
        suffix = ''
    out_path = unique_path(os.path.join(file_dir, pure_name + suffix + job['ext']))
    print(tr('Режим: {0}').format(job["label"]))

    if kind == 'audio':
        args = ['-i', file_path, '-vn'] + job['codec']
        status, err = run_ffmpeg(ffmpeg, args, out_path, duration)

    elif kind == 'remux':
        if job['ext'] == '.mkv':
            args = ['-i', file_path, '-map', '0', '-c', 'copy']
        else:
            args = ['-i', file_path, '-map', '0:v:0', '-map', '0:a?', '-c', 'copy',
                    '-movflags', '+faststart']
        status, err = run_ffmpeg(ffmpeg, args, out_path, duration)

    else:
        kbps = None
        if job.get('size_mb'):
            if not duration:
                print(tr('[ОШИБКА] Не удалось определить длительность — сжатие под размер невозможно.'))
                return 'fail'
            kbps = int(job['size_mb'] * 8 * 1024 * 0.92 / duration - 128)
            if kbps < 100:
                print(tr('[ПРЕДУПРЕЖДЕНИЕ] Для такого размера видео слишком длинное — качество будет очень низким (битрейт ограничен до 100 кбит/с).'))
                kbps = 100
        encoder = pick_video_encoder(ffmpeg)
        print(tr('Кодек: {0}').format("Intel Quick Sync (быстро)" if encoder == "h264_qsv" else "x264 на процессоре"))
        status, err = run_ffmpeg(ffmpeg, build_video_args(file_path, encoder, job, kbps), out_path, duration)
        if status == 'fail' and encoder == 'h264_qsv':
            print(tr('Quick Sync не справился с этим файлом — повторяю на процессоре...'))
            status, err = run_ffmpeg(ffmpeg, build_video_args(file_path, 'libx264', job, kbps), out_path, duration)

    if status == 'ok':
        try:
            before = os.path.getsize(file_path) / 1048576
            after = os.path.getsize(out_path) / 1048576
            print(tr('Успешно! "{0}": {1:.1f} МБ -> {2:.1f} МБ').format(os.path.basename(out_path), before, after))
        except OSError:
            print(tr('Успешно! Сохранено: "{0}"').format(os.path.basename(out_path)))
    elif status == 'cancelled':
        print(tr('Отменено пользователем (Ctrl+C). Недописанный файл удалён.'))
    else:
        print(tr('[ОШИБКА КОНВЕРТАЦИИ]'))
        if err:
            print(err)
        if kind == 'remux':
            print(tr('Подсказка: контейнер не принял исходные кодеки — попробуйте MKV или пресет 1.'))
    return status
# === КОНВЕРТЕР (FFMPEG): КОНЕЦ ======================================


print('===================================================')
print(tr('   РАСШИФРОВЩИК И КОНВЕРТЕР ВИДЕО/АУДИО'))
print('===================================================')
print()
print(tr('Перетащите сюда ОДИН медиафайл: MP4, MOV, MKV, AVI, WMV, FLV, 3GP, WEBM,'))
print('M4V, MPG, MTS, OGG, MP3, WAV, M4A, FLAC, AAC, WMA, OPUS,')
print(tr('либо перетащите ПАПКУ — тогда обработаются'))
print(tr('сразу ВСЕ подходящие файлы внутри неё.'))
print()

try:
    user_input = input(tr('ВВОД: ')).strip()
    if not user_input:
        print(tr('Вы ничего не ввели!'))
        input(tr('\nНажмите Enter для выхода...'))
        sys.exit()

    paths = parse_dragged_paths(user_input)
    audio_exts = ('.ogg', '.mp3', '.wav', '.m4a', '.flac', '.aac', '.wma', '.opus')
    video_exts = ('.mp4', '.mov', '.mkv', '.avi', '.wmv', '.flv', '.3gp', '.webm',
                  '.m4v', '.mpg', '.mpeg', '.mts', '.m2ts')
    all_valid_exts = audio_exts + video_exts

    files_to_process, _ = scan_files(paths, all_valid_exts)

    if not files_to_process:
        print(tr('Подходящие медиафайлы не найдены!'))
        input(tr('\nНажмите Enter для выхода...'))
        sys.exit()

    print(tr('\nНайдено файлов для обработки: {0}\n').format(len(files_to_process)))

    video_mode = "1"
    if any(os.path.splitext(f)[1].lower() in video_exts for f in files_to_process):
        print(tr('[ОПЦИЯ] Обнаружены видеофайлы. Выберите действие:'))
        print(tr('1 - Сделать полную текстовую расшифровку речи (.md), с автонарезкой'))
        print(tr('2 - Извлечь чистый звук в аудиофайл (.mp3)'))
        print(tr('3 - Перекодировать видео в стандартный воспроизводимый формат (.mp4)'))
        print(tr('4 - Обрезать (вырезать фрагмент или отрезать с одной/обеих сторон)'))
        print(tr('5 - КОНВЕРТЕР: форматы, сжатие под размер, разрешение, звук, смена контейнера'))
        video_mode = input(tr('Ваш выбор (1, 2, 3, 4 или 5): ')).strip()
        print()

    audio_mode = "1"
    if any(os.path.splitext(f)[1].lower() in audio_exts for f in files_to_process):
        print(tr('[ОПЦИЯ] Обнаружены аудиофайлы. Выберите действие:'))
        print(tr('1 - Сделать текстовую расшифровку речи (.md)'))
        print(tr('2 - Обрезать (вырезать фрагмент или отрезать с одной/обеих сторон)'))
        print(tr('3 - КОНВЕРТЕР: MP3 / WAV / M4A / OGG / лёгкий MP3 для распознавания'))
        audio_mode = input(tr('Ваш выбор (1, 2 или 3): ')).strip()
        print()

    trim_start, trim_end = None, None
    if video_mode == "4" or audio_mode == "2":
        print(tr('[ОБРЕЗКА] Укажите время в формате СЕКУНДЫ или ММ:СС или ЧЧ:ММ:СС.'))
        print(tr('Одни и те же значения применятся ко ВСЕМ выбранным файлам.'))
        start_str = input(tr('Начало (Enter = с самого начала файла): ')).strip()
        end_str = input(tr('Конец (Enter = до самого конца файла): ')).strip()
        try:
            trim_start = parse_time_to_seconds(start_str)
            trim_end = parse_time_to_seconds(end_str)
        except ValueError as e:
            print(tr('[ОШИБКА] {0}').format(e))
            input(tr('\nНажмите Enter для выхода...'))
            sys.exit()
        print()

    # Настройки конвертера спрашиваем один раз — они применятся ко всем файлам
    ffmpeg_exe = None
    video_job = None
    audio_job = None
    if video_mode == "5" or audio_mode == "3":
        ffmpeg_exe = find_ffmpeg()
        if not ffmpeg_exe:
            print(tr('[ОШИБКА] Не найден ffmpeg. Положите ffmpeg.exe в Tools\\FFmpegPortable\\bin'))
            print(tr('или проверьте, что в ai_env установлен пакет imageio-ffmpeg.'))
            input(tr('\nНажмите Enter для выхода...'))
            sys.exit()
        if video_mode == "5":
            video_job = ask_video_job()
            if not video_job:
                input(tr('\nНажмите Enter для выхода...'))
                sys.exit()
        if audio_mode == "3":
            print(tr('[КОНВЕРТЕР АУДИО]'))
            audio_job = ask_audio_job(for_video=False)
            print()
            if not audio_job:
                print(tr('[ОШИБКА] Неизвестный формат.'))
                input(tr('\nНажмите Enter для выхода...'))
                sys.exit()
        print(tr('Остановить конвертацию можно сочетанием Ctrl+C.\n'))

    whisper_model = None
    need_whisper = any(
        (os.path.splitext(f)[1].lower() in audio_exts and audio_mode == "1") or
        (os.path.splitext(f)[1].lower() in video_exts and video_mode == "1")
        for f in files_to_process
    )

    if need_whisper:
        print(tr('Загрузка нейросети Whisper для аудио... Пожалуйста, подождите...'))
        if WHISPER_MODELS_DIR:
            print(tr('(модель кэшируется на флешке: {0})').format(WHISPER_MODELS_DIR))
        whisper_model = whisper.load_model('base', device='cpu', download_root=WHISPER_MODELS_DIR)

    def get_video_clip(path):
        try:
            from moviepy.video.io.VideoFileClip import VideoFileClip
            return VideoFileClip(path)
        except ImportError:
            from moviepy.editor import VideoFileClip
            return VideoFileClip(path)

    def get_audio_clip(path):
        try:
            from moviepy.audio.io.AudioFileClip import AudioFileClip
            return AudioFileClip(path)
        except ImportError:
            from moviepy.editor import AudioFileClip
            return AudioFileClip(path)

    try:
        import imageio_ffmpeg
        real_ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
        ffmpeg_dir = os.path.dirname(real_ffmpeg_path)
        # ВАЖНО: Whisper внутри себя жёстко вызывает subprocess с именем
        # "ffmpeg" (без указания полного пути) — Windows ищет через PATH
        # файл, названный ИМЕННО "ffmpeg.exe". У imageio_ffmpeg бинарник
        # называется иначе (с версией в имени, например
        # "ffmpeg-win-x86_64-v7.1.exe"), поэтому одного добавления папки
        # в PATH недостаточно — нужна копия с правильным именем.
        aliased_ffmpeg_path = os.path.join(ffmpeg_dir, 'ffmpeg.exe')
        if not os.path.exists(aliased_ffmpeg_path):
            import shutil
            shutil.copy2(real_ffmpeg_path, aliased_ffmpeg_path)
        os.environ["PATH"] += os.pathsep + ffmpeg_dir
    except Exception:
        pass

    converter_cancelled = False

    for file_path in files_to_process:
        if converter_cancelled:
            break

        file_dir = os.path.dirname(file_path)
        file_basename = os.path.basename(file_path)
        pure_name, pure_ext = os.path.splitext(file_basename)
        clean_ext = pure_ext.lower()

        print('-' * 50)
        print(tr('Обработка: {0}').format(file_basename))
        print('-' * 50)

        if clean_ext in video_exts:
            if video_mode == "2":
                print(tr('Извлекаю аудиодорожку в MP3...'))
                try:
                    video = get_video_clip(file_path)
                    video.audio.write_audiofile(os.path.join(file_dir, pure_name + '.mp3'), logger=None)
                    video.close()
                    print(tr('Успешно! Звук сохранен в: "{0}.mp3"').format(pure_name))
                except Exception as e:
                    print(tr('Ошибка извлечения звука: {0}').format(e))
            elif video_mode == "3":
                print(tr('Перекодирую видео в стандартный MP4 (H.264)...'))
                try:
                    video = get_video_clip(file_path)
                    video.write_videofile(os.path.join(file_dir, pure_name + '_converted.mp4'), codec="libx264", audio_codec="aac", logger=None)
                    video.close()
                    print(tr('Успешно! Видео перекодировано.'))
                except Exception as e:
                    print(tr('Ошибка перекодирования видео: {0}').format(e))
            elif video_mode == "4":
                print(tr('Обрезаю видео (начало: {0}, конец: {1})...').format(trim_start or "0", trim_end or "до конца"))
                try:
                    video = get_video_clip(file_path)
                    real_end = trim_end if trim_end is not None else video.duration
                    real_start = trim_start if trim_start is not None else 0
                    clip = video.subclipped(real_start, real_end) if hasattr(video, 'subclipped') else video.subclip(real_start, real_end)
                    clip.write_videofile(os.path.join(file_dir, pure_name + tr('_обрезано.mp4')), codec="libx264", audio_codec="aac", logger=None)
                    video.close()
                    print(tr('Успешно! Обрезанное видео сохранено: "{0}').format(pure_name) + tr('_обрезано.mp4') + '"')
                except Exception as e:
                    print(tr('Ошибка обрезки видео: {0}').format(e))
            elif video_mode == "5" and video_job:
                if convert_one(ffmpeg_exe, file_path, video_job, is_video=True) == 'cancelled':
                    converter_cancelled = True
            elif whisper_model and video_mode == "1":
                print(tr('Извлекаю временную дорожку и распознаю речь...'))
                temp_audio = os.path.join(file_dir, 'temp_audio.mp3')
                try:
                    video = get_video_clip(file_path)
                    video.audio.write_audiofile(temp_audio, logger=None)
                    video.close()
                    result = whisper_model.transcribe(temp_audio, language='ru')
                    split_text_with_overlap(result['text'], file_dir, pure_name + tr('_расшифровка'))
                except Exception as e:
                    print(tr('Ошибка: {0}').format(e))
                if os.path.exists(temp_audio):
                    os.remove(temp_audio)

        elif clean_ext in audio_exts and audio_mode == "2":
            print(tr('Обрезаю аудио (начало: {0}, конец: {1})...').format(trim_start or "0", trim_end or "до конца"))
            try:
                audio = get_audio_clip(file_path)
                real_end = trim_end if trim_end is not None else audio.duration
                real_start = trim_start if trim_start is not None else 0
                clip = audio.subclipped(real_start, real_end) if hasattr(audio, 'subclipped') else audio.subclip(real_start, real_end)
                clip.write_audiofile(os.path.join(file_dir, pure_name + tr('_обрезано') + clean_ext), logger=None)
                audio.close()
                print(tr('Успешно! Обрезанный файл сохранён: "{0}').format(pure_name) + tr('_обрезано') + f'{clean_ext}"')
            except Exception as e:
                print(tr('Ошибка обрезки аудио: {0}').format(e))

        elif clean_ext in audio_exts and audio_mode == "3" and audio_job:
            if convert_one(ffmpeg_exe, file_path, audio_job, is_video=False) == 'cancelled':
                converter_cancelled = True

        elif clean_ext in audio_exts and whisper_model and audio_mode == "1":
            print(tr('Нейросеть Whisper распознает аудиодорожку...'))
            try:
                result = whisper_model.transcribe(file_path, language='ru')
                split_text_with_overlap(result['text'], file_dir, pure_name + tr('_расшифровка'))
            except Exception as e:
                print(tr('Ошибка: {0}').format(e))
        print()

    print('===================================================')
    if converter_cancelled:
        print(tr('Обработка остановлена пользователем.'))
    else:
        print(tr('ОТЛИЧНО! Все доступные файлы успешно обработаны.'))
    print('===================================================')

except Exception as main_error:
    print(tr('\n[КРИТИЧЕСКАЯ ОШИБКА]:'), main_error)

input(tr('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...'))
