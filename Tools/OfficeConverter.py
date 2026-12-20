import os
import sys
import subprocess
import warnings
import shutil
import tempfile

warnings.filterwarnings("ignore", category=RuntimeWarning)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n import tr

# ЗАВИСИМОСТИ ТОЛЬКО ДЛЯ ОФИСНЫХ ФАЙЛОВ (без Whisper/MoviePy!)
required_libraries = {
    'pypdf': 'pypdf',
    'markitdown': 'markitdown[all]',
    'pytesseract': 'pytesseract',
    'pymupdf': 'PyMuPDF',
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
    print()

    print(tr('[ДИАГНОСТИКА] Интерпретатор: {0}').format(sys.executable))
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
        input(tr('Нажмите Enter, чтобы закрыть окно, и запустите конвертер заново.'))
        sys.exit()
    else:
        print(tr('\n[ОШИБКА АВТОУСТАНОВКИ]: {0}').format(last_error))
        print(tr('Не удалось найти рабочий python.exe для установки библиотек.'))
        print(tr('Попробуйте вручную выполнить в командной строке: python -m pip install ') + ' '.join(missing_libraries))
        input(tr('Нажмите Enter для выхода...'))
        sys.exit()

# ===== DOCLING: ПУТИ И ВНУТРЕННИЙ РЕЖИМ ЗАПУСКА (НАЧАЛО) =====
# Docling (IBM) — «качественный» разбор PDF: таблицы, порядок чтения колонок.
# Тяжёлый (~2 ГБ вместе с torch и моделями), поэтому:
#   * ставится ТОЛЬКО при первом выборе пункта 3 в меню PDF — сам, из интернета;
#   * ставится ВНУТРЬ папки со скриптами (docling_libs), а не в системный Python;
#   * модели скачиваются в docling_models рядом (а не в профиль Windows);
#   * работает в отдельном процессе, чтобы не мешать остальным библиотекам.
# Всю папку Tools вместе с docling_libs и docling_models можно копировать
# между флешками/компьютерами — повторная установка не понадобится.
import json

DOCLING_FORMULAS = True        # распознавание формул (LaTeX); False — быстрее, без формул
DOCLING_PIP_SPEC = 'docling'   # при необходимости можно закрепить версию: 'docling==2.xx.0'
_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
DOCLING_LIBS = os.path.join(_TOOLS_DIR, 'docling_libs')
DOCLING_MODELS = os.path.join(_TOOLS_DIR, 'docling_models')
DOCLING_MARKER = os.path.join(DOCLING_LIBS, '.docling_ok')


def _docling_worker_main(argv):
    """Выполняется в дочернем процессе: argv = [файл, режим, ...]."""
    # Родитель может передать ASCII-псевдоним папки Tools (диск subst) — нативные
    # библиотеки Docling не открывают файлы в путях с кириллицей на Windows.
    _root = os.environ.get('DOCLING_ROOT') or _TOOLS_DIR
    sys.path.insert(0, os.path.join(_root, 'docling_libs'))
    # модели — на флешку; символические ссылки на exFAT/FAT недоступны (HF сам копирует файлы)
    os.environ['HF_HOME'] = os.path.join(_root, 'docling_models')
    os.environ.setdefault('HF_HUB_DISABLE_SYMLINKS_WARNING', '1')
    os.environ.setdefault('HF_HUB_DISABLE_TELEMETRY', '1')

    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions

    if argv[1] == '--docling-check':
        try:
            from importlib.metadata import version
            print(version('docling'))
        except Exception:
            print('unknown')
        return 0

    pdf_path, out_md, out_stats = argv[2], argv[3], argv[4]
    def _convert(with_formulas):
        opts = PdfPipelineOptions()
        opts.do_ocr = False                  # скан-PDF обрабатывает Tesseract, а не Docling
        opts.do_table_structure = True
        opts.table_structure_options.do_cell_matching = True
        if with_formulas:
            opts.do_formula_enrichment = True    # формулы -> LaTeX (доп. модель, медленнее)
        conv = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
        return conv.convert(pdf_path).document

    try:
        doc = _convert(DOCLING_FORMULAS)
    except Exception as e:
        if not DOCLING_FORMULAS:
            raise
        print(tr('   [Docling] Распознавание формул не сработало ({0}) — повторяю без него.').format(e))
        doc = _convert(False)
    with open(out_md, 'w', encoding='utf-8') as f:
        f.write(doc.export_to_markdown())
    tables_by_page = {}
    for tbl in doc.tables:
        for prov in tbl.prov:
            tables_by_page[str(prov.page_no)] = tables_by_page.get(str(prov.page_no), 0) + 1
    with open(out_stats, 'w', encoding='utf-8') as f:
        json.dump({'tables_by_page': tables_by_page, 'pictures': len(doc.pictures)}, f)
    return 0


if len(sys.argv) >= 2 and sys.argv[1] in ('--docling-worker', '--docling-check'):
    sys.exit(_docling_worker_main(sys.argv))
# ===== DOCLING: ПУТИ И ВНУТРЕННИЙ РЕЖИМ ЗАПУСКА (КОНЕЦ) =====

from pathlib import Path
from markitdown import MarkItDown
from pypdf import PdfReader, PdfWriter
import pytesseract
import pymupdf as fitz  # PyMuPDF — новое имя импорта вместо устаревшего "fitz"
from PIL import Image
import io as _io
from core_paths import parse_dragged_paths, scan_files, split_text_with_overlap

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Старые/альтернативные форматы -> современный формат, который умеет читать конвейер.
# Конвертация выполняется через LibreOffice (портативный или установленный).
LEGACY_MAP = {
    '.doc': 'docx',
    '.rtf': 'docx',
    '.odt': 'docx',
    '.xls': 'xlsx',
    '.ods': 'xlsx',
    '.ppt': 'pptx',
    '.odp': 'pptx',
}


def find_tesseract():
    """Ищет tesseract.exe в порядке приоритета — та же логика, что и для
    LibreOffice: сначала портативная копия рядом со скриптами или в корне
    флешки, потом обычная системная установка, потом PATH.

    У Tesseract нет официальной "портативной" версии — но после обычной
    установки на любом одном компьютере получившуюся папку
    C:\\Program Files\\Tesseract-OCR можно просто СКОПИРОВАТЬ на флешку
    как TesseractPortable — она не требует реестра для своей работы.
    """
    parent_dir = os.path.dirname(SCRIPT_DIR)
    portable_candidates = [
        os.path.join(SCRIPT_DIR, 'TesseractPortable', 'tesseract.exe'),
        os.path.join(parent_dir, 'TesseractPortable', 'tesseract.exe'),
    ]
    system_candidates = [
        r'C:\Program Files\Tesseract-OCR\tesseract.exe',
        r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
    ]
    for path in portable_candidates + system_candidates:
        if os.path.exists(path):
            return path
    return shutil.which('tesseract')


def find_soffice():
    """Ищет soffice.exe (LibreOffice): сначала портативная копия рядом со
    скриптами или в корне флешки (в любой папке, чьё имя начинается с
    "LibreOffice", на любой глубине до 6 уровней), потом системная
    установка, потом PATH."""
    parent_dir = os.path.dirname(SCRIPT_DIR)
    for base in (SCRIPT_DIR, parent_dir, os.path.dirname(parent_dir)):
        try:
            entries = os.listdir(base)
        except OSError:
            continue
        for name in entries:
            if not name.lower().startswith('libreoffice'):
                continue
            root = os.path.join(base, name)
            if not os.path.isdir(root):
                continue
            root_depth = root.count(os.sep)
            for dirpath, dirnames, filenames in os.walk(root):
                if dirpath.count(os.sep) - root_depth > 6:
                    dirnames[:] = []
                    continue
                for fn in filenames:
                    if fn.lower() == 'soffice.exe':
                        return os.path.join(dirpath, fn)
    for path in (r'C:\Program Files\LibreOffice\program\soffice.exe',
                 r'C:\Program Files (x86)\LibreOffice\program\soffice.exe'):
        if os.path.exists(path):
            return path
    return shutil.which('soffice')


def convert_via_msoffice(legacy_files, work_root):
    """Запасной вариант без LibreOffice: конвертация через установленный
    MS Office (Word/Excel/PowerPoint) по COM. Нужен pywin32.
    Возвращает {исходный_путь: путь_к_сконвертированному}."""
    try:
        import win32com.client
    except ImportError:
        print(tr('[MS Office] Модуль pywin32 не установлен (pip install pywin32) — пропускаю.'))
        return {}
    out_dir = os.path.join(work_root, 'ms_out')
    in_dir = os.path.join(work_root, 'ms_in')
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(in_dir, exist_ok=True)
    result = {}
    apps = {}
    try:
        for i, src in enumerate(legacy_files):
            ext = os.path.splitext(src)[1].lower()
            target = LEGACY_MAP[ext]
            tmp_in = os.path.join(in_dir, f'{i}{ext}')
            shutil.copy2(src, tmp_in)
            tmp_out = os.path.join(out_dir, f'{i}.{target}')
            try:
                if target == 'docx':
                    if 'word' not in apps:
                        apps['word'] = win32com.client.DispatchEx('Word.Application')
                        apps['word'].Visible = False
                        apps['word'].DisplayAlerts = 0
                    doc = apps['word'].Documents.Open(tmp_in, ReadOnly=True, AddToRecentFiles=False)
                    doc.SaveAs2(tmp_out, FileFormat=16)
                    doc.Close(False)
                elif target == 'xlsx':
                    if 'excel' not in apps:
                        apps['excel'] = win32com.client.DispatchEx('Excel.Application')
                        apps['excel'].Visible = False
                        apps['excel'].DisplayAlerts = False
                    wb = apps['excel'].Workbooks.Open(tmp_in, ReadOnly=True)
                    wb.SaveAs(tmp_out, FileFormat=51)
                    wb.Close(False)
                elif target == 'pptx':
                    if 'ppt' not in apps:
                        apps['ppt'] = win32com.client.DispatchEx('PowerPoint.Application')
                    pres = apps['ppt'].Presentations.Open(tmp_in, WithWindow=False)
                    pres.SaveAs(tmp_out, 24)
                    pres.Close()
                if os.path.exists(tmp_out):
                    result[src] = tmp_out
            except Exception as e:
                print(tr('[MS Office] Не удалось конвертировать "{0}": {1}').format(os.path.basename(src), e))
    finally:
        for name, app in apps.items():
            try:
                app.Quit()
            except Exception:
                pass
    return result


def convert_legacy_files(legacy_files, soffice_path, work_root):
    """Пакетно конвертирует старые форматы в docx/xlsx/pptx одним запуском
    LibreOffice на каждый целевой формат.

    Файлы копируются во временную папку под безопасными именами (0.doc, 1.xls...) —
    это защищает от проблем с кириллицей/скобками в путях и от коллизий имён
    из разных папок. Возвращает словарь {исходный_путь: путь_к_сконвертированному}.
    """
    in_dir = os.path.join(work_root, 'in')
    out_dir = os.path.join(work_root, 'out')
    profile_dir = os.path.join(work_root, 'lo_profile')
    os.makedirs(in_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    # Группируем по целевому формату
    groups = {}
    index_to_src = {}
    for i, src in enumerate(legacy_files):
        ext = os.path.splitext(src)[1].lower()
        target = LEGACY_MAP[ext]
        tmp_in = os.path.join(in_dir, f'{i}{ext}')
        shutil.copy2(src, tmp_in)
        groups.setdefault(target, []).append(tmp_in)
        index_to_src[i] = (src, target)

    # Отдельный профиль LibreOffice: не конфликтует с уже открытым LibreOffice
    # и не пишет ничего в профиль пользователя (важно для портативной работы)
    profile_arg = '-env:UserInstallation=' + Path(profile_dir).as_uri()

    for target, tmp_files in groups.items():
        cmd = [soffice_path, profile_arg, '--headless', '--norestore',
               '--convert-to', target, '--outdir', out_dir] + tmp_files
        try:
            subprocess.run(cmd, check=True, capture_output=True,
                           timeout=300 + 60 * len(tmp_files))
        except subprocess.TimeoutExpired:
            print(tr('[ОШИБКА] LibreOffice завис при конвертации в {0} (таймаут).').format(target))
        except subprocess.CalledProcessError as e:
            err = (e.stderr or b'').decode('utf-8', errors='replace').strip()
            print(tr('[ОШИБКА] LibreOffice завершился с ошибкой при конвертации в {0}: {1}').format(target, err))

    result = {}
    for i, (src, target) in index_to_src.items():
        converted = os.path.join(out_dir, f'{i}.{target}')
        if os.path.exists(converted):
            result[src] = converted
    return result


TESSERACT_PATH = find_tesseract()
if TESSERACT_PATH:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH


def ocr_pdf(file_path):
    """Распознаёт текст в PDF-скане: рендерит каждую страницу в картинку
    (через PyMuPDF, без внешних программ) и прогоняет через Tesseract OCR
    на русском и английском. Возвращает распознанный текст или None,
    если Tesseract не найден.

    Перед распознаванием картинка предварительно обрабатывается
    (чёрно-белый режим + повышение контраста) — это заметно улучшает
    результат на бланках с орнаментом/водяными знаками поверх текста
    (типичная ситуация для официальных российских документов вроде
    свидетельств), где Tesseract "из коробки" путает фоновый узор
    с текстом.
    """
    if not TESSERACT_PATH:
        return None
    from PIL import ImageOps, ImageEnhance, ImageFilter
    doc = fitz.open(file_path)
    pages_text = []
    for page_num, page in enumerate(doc, start=1):
        # DPI повыше — больше деталей для распознавания мелкого шрифта бланка
        pix = page.get_pixmap(dpi=400)
        img = Image.open(_io.BytesIO(pix.tobytes("png")))

        # Предобработка: убираем цвет водяного знака/фона, поднимаем контраст
        img = img.convert('L')  # чёрно-белый (градации серого)
        img = ImageOps.autocontrast(img, cutoff=2)
        img = ImageEnhance.Contrast(img).enhance(2.0)
        img = img.filter(ImageFilter.SHARPEN)

        # --psm 6: считать, что это единый блок текста (лучше подходит для
        # бланков с рамками, чем автоматическая сегментация по умолчанию,
        # которая может принять орнамент рамки за отдельный "блок текста")
        page_text = pytesseract.image_to_string(img, lang='rus+eng', config='--psm 6')
        pages_text.append(tr('## Страница {0}\n\n{1}').format(page_num, page_text.strip()))
    doc.close()
    return "\n\n".join(pages_text)


# ===== ОЧИСТКА PDF ОТ МУСОРА (НАЧАЛО) =====
# PDF, сохранённые как "печать веб-страницы" (нормативы с сайтов и т.п.), несут
# на каждой странице шапку/подвал (дата, адрес сайта, "16/67") и рекламные
# карточки товаров. Для Claude это шум: он тратит контекст и сбивает чтение.
# Здесь эти элементы вырезаются из готового Markdown-текста.
import re
from collections import Counter

# Выключатель: поставьте False, чтобы получать текст PDF "как есть".
CLEAN_PDF_NOISE = True

# Строка считается колонтитулом, если (с точностью до цифр) она встречается
# минимум на NOISE_PAGE_SHARE доле страниц документа. Для PDF короче
# NOISE_MIN_PAGES страниц повторы не ищем — данных слишком мало.
NOISE_PAGE_SHARE = 0.6
NOISE_MIN_PAGES = 4
# Если очистка хочет удалить больше этой доли непустых строк — что-то не так,
# текст остаётся нетронутым.
NOISE_MAX_REMOVED_SHARE = 0.4

# Номер страницы в колонтитуле: "16/67" в конце строки, "стр. 3 из 10", "Страница 3".
# Только он заменяется на "#" при сравнении строк — остальные цифры остаются как есть,
# чтобы строки вроде "Этаж 1", "Этаж 2" не принимались за один и тот же колонтитул.
_RE_PAGE_NUM = re.compile(
    r'(\d+\s*/\s*\d+\s*$|(?:стр\.?|страница|page)\s*\d+(?:\s*(?:из|of|/)\s*\d+)?)',
    re.IGNORECASE)
_RE_AD_PRODUCER = re.compile(r'^\s*Производитель\s+в\s+России\s*:', re.IGNORECASE)
_RE_AD_ART = re.compile(r'^\s*(Арт\.|Артикул:?)\s*\S+', re.IGNORECASE)
_RE_AD_SIZE = re.compile(r'^\s*Размеры\s*:', re.IGNORECASE)
_RE_AD_LINK = re.compile(r'^\s*(Скачать\s+)?тех\.?\s*задание\s*$', re.IGNORECASE)
_RE_CLAUSE = re.compile(r'^\s*(\d+(\.\d+)*[\.\)]?|[А-ЯA-Z]\.\d+)\s')


def _prev_nonblank(lines, k, skip=()):
    """Индекс ближайшей строки выше k, которая не пустая и не в skip."""
    while k >= 0 and (not lines[k].strip() or k in skip):
        k -= 1
    return k


def _is_noise_candidate(line):
    s = line.strip()
    if len(s) < 8 or s.startswith('|') or _RE_AD_PRODUCER.match(s):
        return False  # строки рекламных карточек обрабатывает strip_ad_cards
    return sum(ch.isalpha() for ch in s) >= 4


def strip_page_noise(lines, page_count):
    """Находит строки-колонтитулы: повторяются почти на каждой странице.
    Возвращает (множество индексов строк для удаления, примеры для отчёта)."""
    remove, examples = set(), []
    if page_count < NOISE_MIN_PAGES:
        return remove, examples
    norm = [_RE_PAGE_NUM.sub('#', l.strip()) if _is_noise_candidate(l) else None
            for l in lines]
    counts = Counter(n for n in norm if n)
    threshold = max(4, int(page_count * NOISE_PAGE_SHARE))
    noisy = {n for n, c in counts.items() if c >= threshold}
    seen = set()
    for i, n in enumerate(norm):
        if n is not None and n in noisy:
            remove.add(i)
            if n not in seen and len(examples) < 4:
                seen.add(n)
                examples.append(lines[i].strip()[:90])
    return remove, examples


def _looks_like_title_line(line):
    """Похоже ли на строку названия товара: короткая, без точки в конце,
    не номер пункта, не примечание в скобках, не элемент списка."""
    s = line.strip()
    if not s or len(s) > 80:
        return False
    if s[-1] in '.;:!?' and not (len(s) <= 60 and re.search(r'\d\s*мм\.$', s)):
        return False  # исключение: названия вида "Пандус 1000х2460мм."
    if s[0] in '(|#*-•':
        return False
    return not _RE_CLAUSE.match(s)


def strip_ad_cards(lines, noise_idx):
    """Вырезает карточки товаров: [название 1-2 строки] / Арт. ... /
    [Размеры: ...] / Производитель в России: ... / [Тех. задание].
    Карточка узнаётся по паре "Арт." + "Производитель в России:" —
    если пары нет, строки не трогаются.
    Возвращает (множество индексов для удаления, число карточек, примеры названий)."""
    remove, titles_example, cards = set(), [], 0
    for i, line in enumerate(lines):
        if i in remove or not _RE_AD_PRODUCER.match(line):
            continue
        group = [i]
        k = _prev_nonblank(lines, i - 1, noise_idx)
        if k >= 0 and _RE_AD_SIZE.match(lines[k]):
            group.append(k)
            k = _prev_nonblank(lines, k - 1, noise_idx)
        if not (k >= 0 and _RE_AD_ART.match(lines[k])):
            continue  # не карточка товара — не трогаем
        group.append(k)
        k = _prev_nonblank(lines, k - 1, noise_idx)
        title_lines = []
        while (len(title_lines) < 2 and k >= 0 and k not in remove
               and _looks_like_title_line(lines[k])):
            group.append(k)
            title_lines.insert(0, lines[k].strip())
            k = _prev_nonblank(lines, k - 1, noise_idx)
        n = i + 1
        while n < len(lines) and (not lines[n].strip() or n in noise_idx):
            n += 1
        if n < len(lines) and _RE_AD_LINK.match(lines[n]):
            group.append(n)
        remove.update(group)
        cards += 1
        if len(titles_example) < 3:
            titles_example.append(' '.join(title_lines)[:90])
    return remove, cards, titles_example


_RE_LINK_HEAD = re.compile(r'^\s*#{1,6}\s*\[[^\]]+\]\((https?://([^/)\s]+)[^)\s]*)\)\s*$')
_RE_LINK_TZ = re.compile(r'^\s*\[[^\]]*тех\.\s*задани[^\]]*\]\(https?://[^)\s]+\)\s*$', re.I)


def strip_link_ads(lines, already):
    """Рекламные карточки в выводе Docling: заголовок-ссылка '## [Товар](https://сайт/...)'
    и следом ссылка '[Тех. задание](...)'. Заголовок-ссылка считается рекламой, если
    ссылки на этот же сайт встречаются в документе не менее 5 раз."""
    heads = {}
    for i, l in enumerate(lines):
        m = _RE_LINK_HEAD.match(l)
        if m and i not in already:
            heads.setdefault(m.group(2), []).append(i)
    drop = set()
    cards = 0
    examples = []
    for host, idxs in heads.items():
        if len(idxs) < 5:
            continue
        for i in idxs:
            drop.add(i)
            cards += 1
            if len(examples) < 3:
                examples.append(lines[i].strip()[:80])
            j = i + 1
            while j < len(lines) and j <= i + 3 and not lines[j].strip():
                j += 1
            if j < len(lines) and _RE_LINK_TZ.match(lines[j]):
                drop.add(j)
    # одиночные ссылки «Тех. задание» без заголовка рядом
    for i, l in enumerate(lines):
        if i not in drop and i not in already and _RE_LINK_TZ.match(l):
            drop.add(i)
    return drop, cards, examples


def clean_pdf_markdown(text, pdf_path):
    """Убирает из текста PDF колонтитулы и рекламные карточки.
    Если удаляется подозрительно много — возвращает текст без изменений."""
    try:
        page_count = len(PdfReader(pdf_path).pages)
    except Exception:
        page_count = 0
    lines = text.split('\n')
    noise_idx, noise_examples = strip_page_noise(lines, page_count)
    ad_idx, ad_cards, ad_examples = strip_ad_cards(lines, noise_idx)
    link_idx, link_cards, link_examples = strip_link_ads(lines, noise_idx | ad_idx)
    ad_cards += link_cards
    ad_examples = list(ad_examples) + link_examples
    drop = noise_idx | ad_idx | link_idx
    if not drop:
        return text
    non_empty = sum(1 for l in lines if l.strip())
    if non_empty and len(drop) > NOISE_MAX_REMOVED_SHARE * non_empty:
        print(tr('   [ОЧИСТКА] Пропущена: пришлось бы удалить слишком много строк ({0} из {1}) — текст оставлен как есть.').format(len(drop), non_empty))
        return text
    kept = [l for i, l in enumerate(lines) if i not in drop]
    cleaned = re.sub(r'\n{3,}', '\n\n', '\n'.join(kept))
    print(tr('   [ОЧИСТКА] Убрано строк колонтитулов: {0}, рекламных карточек: {1}').format(len(noise_idx), ad_cards))
    for ex in noise_examples:
        print(tr('      колонтитул: {0}').format(ex))
    for ex in ad_examples:
        print(tr('      карточка:   {0}').format(ex))
    return cleaned
# ===== ОЧИСТКА PDF ОТ МУСОРА (КОНЕЦ) =====


# ===== DOCLING: УСТАНОВКА И КОНВЕРТАЦИЯ (НАЧАЛО) =====
DOCLING_MIN_FREE_GB = 4


def ensure_docling():
    """Гарантирует, что Docling установлен в docling_libs рядом со скриптами.
    При первом вызове скачивает и ставит его сам (нужен интернет, ~2 ГБ места).
    Возвращает True, если Docling готов к работе."""
    if os.path.exists(DOCLING_MARKER):
        return True
    print()
    print(tr('   [Docling] Не установлен — устанавливаю рядом со скриптами (один раз).'))
    print(tr('   [Docling] Папка: {0}').format(DOCLING_LIBS))
    print(tr('   [Docling] Нужен интернет и около 2 ГБ места; займёт несколько минут...'))
    try:
        free_gb = shutil.disk_usage(_TOOLS_DIR).free / 1024 ** 3
    except OSError:
        free_gb = None
    if free_gb is not None and free_gb < DOCLING_MIN_FREE_GB:
        print(tr('   [Docling] Свободно только {0:.1f} ГБ — нужно минимум {1} ГБ.').format(free_gb, DOCLING_MIN_FREE_GB))
        return False
    os.makedirs(DOCLING_LIBS, exist_ok=True)
    cmd = [sys.executable, '-m', 'pip', 'install', '--upgrade', '--no-cache-dir',
           '--no-warn-script-location', '--target', DOCLING_LIBS, DOCLING_PIP_SPEC]
    try:
        subprocess.run(cmd, check=True)
    except Exception as e:
        print(tr('   [Docling] Установка не удалась: {0}').format(e))
        print(tr('   [Docling] Версия Python: {0}. Если пакет не найден, возможно, Python слишком старый для Docling.').format(sys.version.split()[0]))
        print(tr('   [Docling] Если ошибка про слишком длинный путь — переместите папку Tools ближе к корню диска.'))
        return False
    chk = subprocess.run([sys.executable, os.path.abspath(__file__), '--docling-check'],
                         capture_output=True, text=True, encoding='utf-8', errors='replace')
    if chk.returncode != 0:
        print(tr('   [Docling] Установлен, но не запускается:'))
        print('   ' + (chk.stderr or '').strip()[-700:].replace('\n', '\n   '))
        return False
    with open(DOCLING_MARKER, 'w', encoding='utf-8') as f:
        f.write(chk.stdout.strip())
    print(tr('   [Docling] Установлен (версия {0}).').format(chk.stdout.strip()))
    return True


def pdf_has_text_layer(pdf_path):
    """Есть ли в PDF текстовый слой (иначе это скан и нужен OCR)."""
    try:
        doc = fitz.open(pdf_path)
        pages = min(len(doc), 10)
        chars = sum(len(doc[i].get_text().strip()) for i in range(pages))
        doc.close()
        return pages > 0 and chars / pages >= 50
    except Exception:
        return True


def pdf_table_pages(pdf_path):
    """Независимая проверка: номера страниц, где PyMuPDF видит таблицы."""
    pages = []
    try:
        doc = fitz.open(pdf_path)
        for i, page in enumerate(doc, start=1):
            if page.find_tables().tables:
                pages.append(i)
        doc.close()
    except Exception:
        return []
    return pages


def pdf_tables_as_markdown(pdf_path, page_numbers):
    """Текст страниц (таблицы в Markdown, если получается) — запасной вариант
    для страниц, на которых Docling мог потерять таблицу."""
    parts = []
    try:
        doc = fitz.open(pdf_path)
        for p in page_numbers:
            page = doc[p - 1]
            chunk = []
            try:
                for tab in page.find_tables().tables:
                    try:
                        chunk.append(tab.to_markdown())
                    except Exception:
                        pass
            except Exception:
                pass
            if not chunk:
                chunk.append(page.get_text().strip())
            parts.append(tr('### Страница {0}\n\n').format(p) + '\n\n'.join(chunk))
        doc.close()
    except Exception:
        return ''
    return '\n\n'.join(parts)


DOCLING_EXTRA = ''


def _make_ascii_alias(path):
    """Windows: если в пути есть не-ASCII символы (кириллица), подключает папку как
    виртуальный диск (subst) и возвращает 'X:\\'. Иначе или при неудаче — None."""
    if os.name != 'nt' or path.isascii():
        return None
    import string
    for letter in reversed(string.ascii_uppercase[3:]):   # Z, Y, X ... D
        drive = letter + ':'
        if os.path.exists(drive + '\\'):
            continue
        r = subprocess.run(['subst', drive, path], capture_output=True)
        if r.returncode == 0 and os.path.exists(drive + '\\'):
            return drive + '\\'
    return None


def _drop_ascii_alias(root):
    if root:
        subprocess.run(['subst', root[:2], '/d'], capture_output=True)


def convert_pdf_with_docling(pdf_path):
    global DOCLING_EXTRA
    DOCLING_EXTRA = ''
    """PDF -> Markdown через Docling. Возвращает текст или None — тогда
    вызывающий код продолжает обычным способом (MarkItDown / OCR)."""
    if not pdf_has_text_layer(pdf_path):
        print(tr('   [Docling] Это скан (нет текстового слоя) — использую OCR Tesseract, как в режиме 1.'))
        return None
    if not ensure_docling():
        print(tr('   [Docling] Недоступен — продолжаю обычным способом (MarkItDown).'))
        return None

    first_run = not os.path.isdir(DOCLING_MODELS) or not os.listdir(DOCLING_MODELS)
    if first_run:
        print(tr('   [Docling] Первый запуск: скачиваю модели (~0,5 ГБ) в docling_models. Нужен интернет.'))
    print(tr('   [Docling] Идёт разбор страниц — это заметно медленнее обычного режима (секунды на страницу). Не закрывайте окно...'))

    alias = _make_ascii_alias(_TOOLS_DIR)
    if alias:
        print(tr('   [Docling] Путь содержит не-латинские символы — использую временный диск {0}').format(alias[:2]))
        base_tmp = os.path.join(alias, '_docling_tmp')
        os.makedirs(base_tmp, exist_ok=True)
        tmp = tempfile.mkdtemp(prefix='d_', dir=base_tmp)
    else:
        tmp = tempfile.mkdtemp(prefix='docling_')
    out_md = os.path.join(tmp, 'out.md')
    out_stats = os.path.join(tmp, 'stats.json')
    work_pdf = pdf_path
    env = dict(os.environ)
    if alias:
        env['DOCLING_ROOT'] = alias
    if not os.path.abspath(tmp).isascii() or alias:
        # копия с ASCII-именем: нативный разбор PDF тоже не любит кириллицу в пути
        work_pdf = os.path.join(tmp, 'input.pdf')
        shutil.copyfile(pdf_path, work_pdf)
    try:
        rc = subprocess.run([sys.executable, os.path.abspath(__file__), '--docling-worker',
                             work_pdf, out_md, out_stats], env=env).returncode
        if rc != 0 or not os.path.exists(out_md):
            print(tr('   [Docling] Не удалось разобрать файл (подробности выше) — продолжаю обычным способом (MarkItDown).'))
            if first_run:
                print(tr('   [Docling] Если ошибка про сеть/модели: проверьте интернет и повторите — докачка продолжится.'))
            return None
        with open(out_md, encoding='utf-8') as f:
            text = f.read()
        try:
            with open(out_stats, encoding='utf-8') as f:
                stats = json.load(f)
        except Exception:
            stats = {'tables_by_page': {}, 'pictures': 0}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if alias:
            shutil.rmtree(os.path.join(alias, '_docling_tmp'), ignore_errors=True)
            _drop_ascii_alias(alias)

    # Известная слабость Docling: небольшая таблица одна на странице может быть
    # принята за картинку и тихо потеряна. Сверяемся с независимым детектором.
    found = {int(p) for p in stats.get('tables_by_page', {})}
    missed = [p for p in pdf_table_pages(pdf_path) if p not in found]
    if missed:
        print(tr('   [Docling] ВНИМАНИЕ: на страницах {0} другой детектор видит таблицы, а Docling — нет. Текст этих страниц добавлен в конец файла.').format(", ".join(map(str, missed))))
        extra = pdf_tables_as_markdown(pdf_path, missed)
        if extra:
            # Добавляется ПОСЛЕ очистки колонтитулов (см. основной цикл)
            DOCLING_EXTRA = (tr('\n\n## [Страницы, где Docling мог пропустить таблицы — текст извлечён обычным способом]\n\n') + extra + '\n')
    return text
# ===== DOCLING: УСТАНОВКА И КОНВЕРТАЦИЯ (КОНЕЦ) =====


print('===================================================')
print(tr('   ОФИСНЫЙ КОНВЕРТЕР ДОКУМЕНТОВ (БЕЗ MS OFFICE)'))
print('===================================================')
if TESSERACT_PATH:
    print(tr('[OCR] Найден Tesseract: {0}').format(TESSERACT_PATH))
else:
    print(tr('[OCR] Tesseract не найден — сканы/фото документов (PDF без текстового'))
    print(tr('слоя) распознаваться не будут. См. инструкцию по установке в чате.'))

SOFFICE_PATH = find_soffice()
if SOFFICE_PATH:
    print(tr('[LibreOffice] Найден: {0}').format(SOFFICE_PATH))
else:
    print(tr('[LibreOffice] Не найден — старые форматы (.doc, .ppt, .rtf, .odt и др.)'))
    print(tr('прочитать не получится. Положите LibreOfficePortable рядом со скриптами.'))
print()
print(tr('Перетащите сюда ОДИН файл: PDF, DOCX/DOC (Word), XLSX/XLS (Excel),'))
print('PPTX/PPT, RTF, ODT/ODS/ODP, TXT, HTML,')
print(tr('либо перетащите ПАПКУ — тогда обработаются сразу ВСЕ подходящие'))
print(tr('файлы внутри неё (как раз для пакетной обработки).'))
print()

work_root = None
try:
    user_input = input(tr('ВВОД: ')).strip()
    if not user_input:
        print(tr('Вы ничего не ввели!'))
        input(tr('\nНажмите Enter для выхода...'))
        sys.exit()

    paths = parse_dragged_paths(user_input)
    modern_exts = ('.pdf', '.docx', '.xlsx', '.pptx', '.html', '.txt')
    office_exts = modern_exts + tuple(LEGACY_MAP.keys())
    files_to_process, _ = scan_files(paths, office_exts)

    if not files_to_process:
        print(tr('Подходящие файлы (PDF/DOCX/DOC/XLSX/XLS/PPTX/PPT/RTF/ODT/TXT/HTML) не найдены!'))
        input(tr('\nНажмите Enter для выхода...'))
        sys.exit()

    print(tr('\nНайдено файлов для обработки: {0}\n').format(len(files_to_process)))

    # --- Предварительная конвертация старых форматов через LibreOffice ---
    legacy_files = [f for f in files_to_process
                    if os.path.splitext(f)[1].lower() in LEGACY_MAP]
    converted_map = {}
    if legacy_files:
        work_root = tempfile.mkdtemp(prefix='officeconv_')
        if SOFFICE_PATH:
            print(tr('[КОНВЕРТАЦИЯ] Старых форматов: {0}. Конвертирую через LibreOffice (первый запуск может занять 10-30 сек)...').format(len(legacy_files)))
            converted_map = convert_legacy_files(legacy_files, SOFFICE_PATH, work_root)
        remaining = [f for f in legacy_files if f not in converted_map]
        if remaining and sys.platform == 'win32':
            print(tr('[КОНВЕРТАЦИЯ] Пробую через установленный MS Office: {0} файл(ов)...').format(len(remaining)))
            converted_map.update(convert_via_msoffice(remaining, work_root))
        print(tr('[КОНВЕРТАЦИЯ] Готово: {0} из {1}\n').format(len(converted_map), len(legacy_files)))
        if len(converted_map) < len(legacy_files) and not SOFFICE_PATH:
            print(tr('[!] LibreOffice не найден. Положите LibreOfficePortable рядом со скриптами'))
            print(tr('    (или установите LibreOffice), либо используйте MS Office + pywin32.\n'))

    pdf_mode = "1"
    if any(os.path.splitext(f)[1].lower() == '.pdf' for f in files_to_process):
        print(tr('[ОПЦИЯ] Обнаружены файлы PDF. Выберите действие:'))
        print(tr('1 - Сконвертировать PDF в текст Markdown (.md) для Claude, с автонарезкой больших файлов'))
        print(tr('2 - Безопасное структурное сжатие PDF'))
        print(tr('3 - Сконвертировать PDF в Markdown через Docling: точнее разбирает таблицы и колонки,'))
        print(tr('    но намного медленнее. При первом выборе сам скачает и установит Docling'))
        print(tr('    рядом со скриптами (нужен интернет, ~2 ГБ). Скан-PDF пойдут через OCR как обычно.'))
        pdf_mode = input(tr('Ваш выбор (1, 2 или 3): ')).strip()
        print()

    md_engine = MarkItDown()
    ok_count = 0
    fail_count = 0

    for file_path in files_to_process:
        file_dir = os.path.dirname(file_path)
        file_basename = os.path.basename(file_path)
        pure_name, pure_ext = os.path.splitext(file_basename)
        clean_ext = pure_ext.lower()

        print('-' * 50)
        print(tr('Обработка: {0}').format(file_basename))
        print('-' * 50)

        # Файл, который реально читаем: для старых форматов — сконвертированная копия
        source_path = file_path
        if clean_ext in LEGACY_MAP:
            if file_path in converted_map:
                source_path = converted_map[file_path]
            elif clean_ext == '.xls':
                # markitdown[all] умеет читать .xls напрямую (xlrd) — пробуем как запасной вариант
                source_path = file_path
            else:
                if SOFFICE_PATH:
                    print(tr('[ОШИБКА] LibreOffice не смог сконвертировать "{0}" — пропускаю.').format(file_basename))
                else:
                    print(tr('[ПРОПУСК] Для "{0}" нужен LibreOfficePortable — он не найден.').format(file_basename))
                fail_count += 1
                print()
                continue

        if clean_ext == '.pdf' and pdf_mode == "2":
            final_pdf = os.path.join(file_dir, pure_name + tr('_сжатый.pdf'))
            try:
                reader = PdfReader(file_path)
                writer = PdfWriter()
                for page in reader.pages:
                    new_page = writer.add_page(page)
                    new_page.compress_content_streams()
                with open(final_pdf, 'wb') as f:
                    writer.write(f)
                print(tr('Успешно! Сжатый файл сохранен как: "{0}"').format(os.path.basename(final_pdf)))
            except Exception as e:
                print(tr('Ошибка при сжатии PDF {0}: {1}').format(pure_name, e))
        else:
            try:
                extracted = None
                out_name = pure_name
                if clean_ext == '.pdf' and pdf_mode == "3":
                    extracted = convert_pdf_with_docling(file_path)
                    if extracted is not None:
                        out_name = pure_name + '_Docling'
                if extracted is None:
                    result = md_engine.convert(source_path)
                    extracted = result.text_content or ''
                if clean_ext == '.pdf' and len(extracted.strip()) < 20:
                    print(tr('[ВНИМАНИЕ] Из файла "{0}" не удалось извлечь текст обычным способом —').format(file_basename))
                    print(tr('похоже, это скан/фото документа (нет текстового слоя в PDF).'))
                    ocr_result = ocr_pdf(file_path)
                    if ocr_result and len(ocr_result.strip()) >= 20:
                        print(tr('Распознаю через OCR (Tesseract)...'))
                        split_text_with_overlap(ocr_result, file_dir, pure_name + '_OCR')
                    elif TESSERACT_PATH:
                        print(tr('OCR запущен, но текст распознать не удалось (слишком низкое качество скана?).'))
                    else:
                        print(tr('Tesseract не найден — распознавание сканов недоступно.'))
                else:
                    if clean_ext == '.pdf' and CLEAN_PDF_NOISE:
                        try:
                            extracted = clean_pdf_markdown(extracted, file_path)
                        except Exception as clean_err:
                            print(tr('   [ОЧИСТКА] Пропущена из-за ошибки: {0}').format(clean_err))
                    if out_name.endswith('_Docling') and DOCLING_EXTRA:
                        extracted += DOCLING_EXTRA
                    # Имя итогового .md берём от ИСХОДНОГО файла, а не от временной копии
                    split_text_with_overlap(extracted, file_dir, out_name)
                    ok_count += 1
            except PermissionError:
                print(tr('[ОШИБКА ДОСТУПА] Файл "{0}" сейчас занят другой программой').format(file_basename))
                print(tr('(скорее всего, открыт в Excel/Word) — закройте его и попробуйте снова.'))
                print(tr('Если файл в OneDrive — проверьте, что он полностью скачан на диск'))
                print(tr('(не отображается облачком в Проводнике).'))
            except Exception as e:
                fail_count += 1
                print(tr('Ошибка конвертации документа {0}: {1}').format(pure_name, e))
        print()

    print('===================================================')
    if fail_count == 0:
        print(tr('ОТЛИЧНО! Все доступные файлы успешно обработаны.'))
    else:
        print(tr('ГОТОВО С ЗАМЕЧАНИЯМИ: успешно {0}, пропущено/с ошибкой {1}.').format(ok_count, fail_count))
    print('===================================================')

except Exception as main_error:
    print(tr('\n[КРИТИЧЕСКАЯ ОШИБКА]:'), main_error)

finally:
    if work_root and os.path.isdir(work_root):
        shutil.rmtree(work_root, ignore_errors=True)

input(tr('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...'))
