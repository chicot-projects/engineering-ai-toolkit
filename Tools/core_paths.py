"""
core_paths.py — общий модуль экосистемы AI-инструментов.
Разбор путей, перетащенных в консоль (drag & drop), и сканирование папок.
Импортируется всеми остальными утилитами вместо копирования одного и того
же кода в каждый файл — один баг чинится в одном месте, а не в семи.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from i18n import tr
import os

# Служебные папки, которые никогда не нужно сканировать при обходе с подпапками
# (раньше ContextMerger мог случайно залезть в ai_env и собрать мусорные .md/.txt
#  из установленных библиотек — теперь это исключено централизованно)
JUNK_DIRS = {'ai_env', '__pycache__', '.git', 'node_modules', '.venv', 'venv', 'site-packages', 'docling_libs', 'docling_models'}


def parse_time_to_seconds(time_str):
    """Разбирает время, введённое пользователем, в секунды (float).
    Понимает форматы: "90" (секунды), "1:30" (мин:сек), "1:02:30" (час:мин:сек).
    Пустая строка -> None (означает "с начала" или "до конца" — решает вызывающий код).
    """
    time_str = time_str.strip()
    if not time_str:
        return None
    parts = time_str.split(':')
    parts = [float(p) for p in parts]
    if len(parts) == 1:
        return parts[0]
    elif len(parts) == 2:
        return parts[0] * 60 + parts[1]
    elif len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    else:
        raise ValueError(tr('Не удалось разобрать время: "{0}"').format(time_str))


def parse_dragged_paths(user_input):
    """Разбирает строку с одним или несколькими путями Windows, перетащенными
    в консоль. Корректно обрабатывает пути с пробелами (в кавычках) и без.

    ВАЖНО: для пакетной обработки НЕСКОЛЬКИХ файлов надёжнее перетаскивать
    саму ПАПКУ с ними (это работает предсказуемо на любой версии консоли
    Windows), а не выделять несколько отдельных файлов и тащить их разом —
    поведение drag-and-drop для группы файлов отличается между старой
    консолью (conhost) и новым Windows Terminal и может не сработать так,
    как ожидается.
    """
    raw_paths = []
    current_path = []
    in_quotes = False
    for char in user_input:
        if char == '"':
            in_quotes = not in_quotes
        elif char == ' ' and not in_quotes:
            if current_path:
                raw_paths.append(''.join(current_path).strip())
                current_path = []
        else:
            current_path.append(char)
    if current_path:
        raw_paths.append(''.join(current_path).strip())
    return [p.replace('"', '').strip() for p in raw_paths if p.strip()]


def scan_files(paths, valid_extensions, recursive=False, skip_prefix='_'):
    """Принимает список путей (файлов и/или папок из parse_dragged_paths),
    возвращает (список_найденных_файлов, папка_назначения_для_результатов).

    valid_extensions — кортеж расширений в нижнем регистре, например ('.md', '.txt').
    recursive — обходить ли подпапки (os.walk) или только верхний уровень (os.listdir).
    skip_prefix — пропускать файлы, начинающиеся с этого префикса (обычно
                  это уже готовые результаты предыдущего запуска, например '_ОБЩИЙ_КОНТЕКСТ.md').
    """
    files_found = []
    target_dir = os.getcwd()

    for p in paths:
        if not p:
            continue
        if os.path.isdir(p):
            target_dir = p
            if recursive:
                for root, dirs, files in os.walk(p):
                    # Не лезем в служебные папки — экономит время и не тащит мусор
                    dirs[:] = [d for d in dirs if d not in JUNK_DIRS and not d.startswith('.')]
                    for f in files:
                        if skip_prefix and f.startswith(skip_prefix):
                            continue
                        if os.path.splitext(f)[1].lower() in valid_extensions:
                            files_found.append(os.path.join(root, f))
            else:
                for f in os.listdir(p):
                    if skip_prefix and f.startswith(skip_prefix):
                        continue
                    if os.path.splitext(f)[1].lower() in valid_extensions:
                        files_found.append(os.path.join(p, f))
        elif os.path.isfile(p):
            target_dir = os.path.dirname(p) or target_dir
            if os.path.splitext(p)[1].lower() in valid_extensions:
                files_found.append(p)

    return files_found, target_dir


def split_text_with_overlap(text, target_dir, base_name, max_size=400000, overlap=1500):
    """Умный нарезчик длинного текста под лимит контекста Claude.
    Если текст помещается целиком — пишет один .md файл.
    Если нет — режет на части с overlap (нахлёстом), стараясь резать по
    границе абзаца, а не посреди предложения.
    """
    if len(text) <= max_size:
        out_path = os.path.join(target_dir, base_name + '.md')
        with open(out_path, 'w', encoding='utf-8-sig') as f:
            f.write(text)
        print(tr('Успешно! Сохранено в: "{0}.md"').format(base_name))
        return

    print(tr('   [НАРЕЗЧИК] Большой объём ({0} симв.). Режу на части для Claude...').format(len(text)))
    start, part = 0, 1
    text_len = len(text)
    while start < text_len:
        end = start + max_size
        if end < text_len:
            search_zone = text[end - 2000:end]
            break_point = search_zone.rfind('\n')
            if break_point != -1:
                end = (end - 2000) + break_point + 1
        part_text = text[start:end]
        header = tr('## [ВНИМАНИЕ CLAUDE: ЧАСТЬ {0} ДОКУМЕНТА {1}]\n').format(part, base_name)
        if start > 0:
            header += tr('*(Предыдущий фрагмент продублирован на стыке контекста)*\n\n')
        out_path = os.path.join(target_dir, tr('{0}_Часть_{1}.md').format(base_name, part))
        with open(out_path, 'w', encoding='utf-8-sig') as f:
            f.write(header + part_text)
        print(tr('   -> Создана часть {0} ({1} симв.)').format(part, len(part_text)))
        if end >= text_len:
            break
        start, part = end - overlap, part + 1
