import os, sys, warnings, io, subprocess, shutil
warnings.filterwarnings("ignore", category=RuntimeWarning)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n import tr
from core_paths import parse_dragged_paths, scan_files

# ЗАВИСИМОСТИ (comtypes не проверяем тут — он опциональный запасной вариант
# на случай MS Office, и его отсутствие обрабатывается отдельно внутри
# find_ms_office(), не приводит к остановке скрипта)
required_libraries = {
    'pypdf': 'pypdf',
    'PIL': 'pillow',
    'pillow_heif': 'pillow-heif',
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
        input(tr('Нажмите Enter, чтобы закрыть окно, и запустите утилиту заново.'))
        sys.exit()
    else:
        print(tr('\n[ОШИБКА АВТОУСТАНОВКИ]: {0}').format(last_error))
        print(tr('Попробуйте вручную: python -m pip install ') + ' '.join(missing_libraries))
        input(tr('Нажмите Enter для выхода...'))
        sys.exit()

from pypdf import PdfReader, PdfWriter
from PIL import Image
import pillow_heif
pillow_heif.register_heif_opener()

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def find_libreoffice():
    """Ищет soffice.exe в порядке приоритета:
    1) Портативная версия прямо рядом со скриптами (Програмки/LibreOfficePortable)
    2) Портативная версия на уровень выше — в корне флешки, рядом с Launcher.bat
    3) LibreOffice, установленный в системе
    4) soffice где-нибудь в PATH
    Возвращает путь или None.
    """
    parent_dir = os.path.dirname(SCRIPT_DIR)
    portable_subdirs = ['libreoffice', 'LibreOffice']
    portable_bases = [SCRIPT_DIR, parent_dir]
    portable_candidates = [
        os.path.join(base, 'LibreOfficePortable', 'App', sub, 'program', 'soffice.exe')
        for base in portable_bases
        for sub in portable_subdirs
    ]
    system_candidates = [
        r'C:\Program Files\LibreOffice\program\soffice.exe',
        r'C:\Program Files (x86)\LibreOffice\program\soffice.exe',
    ]
    for path in portable_candidates + system_candidates:
        if os.path.exists(path):
            return path
    found = shutil.which('soffice')
    if found:
        return found
    return None


def find_ms_office():
    """Проверяет, можно ли достучаться до MS Office через COM (comtypes)."""
    try:
        import comtypes.client
        return True
    except ImportError:
        return False


LIBREOFFICE_PATH = find_libreoffice()
HAS_MS_OFFICE = find_ms_office()

print(tr('===================================================\n    УНИВЕРСАЛЬНЫЙ PDF-КОМБАЙН (ВЕРСИЯ 4.0 — LIBREOFFICE)\n==================================================='))
if LIBREOFFICE_PATH:
    print(tr('[ДВИЖОК] Найден LibreOffice: {0}').format(LIBREOFFICE_PATH))
elif HAS_MS_OFFICE:
    print(tr('[ДВИЖОК] LibreOffice не найден, буду использовать Microsoft Office (COM)'))
else:
    print(tr('[ВНИМАНИЕ] Не найден ни LibreOffice, ни Microsoft Office!'))
    print(tr('Конвертация Word/Excel/PowerPoint работать не будет — только PDF и картинки.'))
    print(tr('Как это исправить: скачайте LibreOffice Portable с portableapps.com'))
    print(rf'и распакуйте в папку "{SCRIPT_DIR}\LibreOfficePortable"')
    print(rf'(или в корень флешки: "{os.path.dirname(SCRIPT_DIR)}\LibreOfficePortable")')
print(tr('\nПеретащите сюда ОДИН файл ЛЮБОГО формата\n(PDF, Word, Excel, PPTX, TXT, JPG, PNG, HEIC, WEBP),\nлибо ПАПКУ — тогда обработаются сразу ВСЕ подходящие файлы внутри неё.\n'))


def convert_via_libreoffice(src_path, out_dir):
    """Конвертирует документ в PDF через LibreOffice headless (без открытия окон)."""
    subprocess.run(
        [LIBREOFFICE_PATH, '--headless', '--norestore', '--convert-to', 'pdf', '--outdir', out_dir, src_path],
        check=True, timeout=120,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    base_name = os.path.splitext(os.path.basename(src_path))[0]
    produced = os.path.join(out_dir, base_name + '.pdf')
    return produced if os.path.exists(produced) else None


def convert_via_ms_office(src_path, pdf_path):
    """Запасной вариант через MS Office COM, если LibreOffice недоступен."""
    import comtypes.client
    ext = os.path.splitext(src_path)[1].lower()
    if ext in ('.docx', '.doc', '.txt'):
        app = comtypes.client.CreateObject('Word.Application'); app.Visible = False
        doc = app.Documents.Open(src_path); doc.SaveAs(pdf_path, FileFormat=17); doc.Close(); app.Quit()
    elif ext in ('.xlsx', '.xls'):
        app = comtypes.client.CreateObject('Excel.Application'); app.Visible = False
        wb = app.Workbooks.Open(src_path); wb.SaveAs(pdf_path, FileFormat=57); wb.Close(); app.Quit()
    elif ext in ('.pptx', '.ppt'):
        app = comtypes.client.CreateObject('Powerpoint.Application'); app.Visible = True
        pres = app.Presentations.Open(src_path, WithWindow=False); pres.SaveAs(pdf_path, FileFormat=32); pres.Close(); app.Quit()
    return pdf_path


def convert_to_pdf(src_path):
    ext = os.path.splitext(src_path)[1].lower()
    src_dir = os.path.dirname(src_path)
    pdf_path = os.path.splitext(src_path)[0] + "_temp.pdf"
    if ext == '.pdf':
        return src_path

    try:
        if ext in ('.jpg', '.jpeg', '.png', '.heic', '.heif', '.webp'):
            img = Image.open(src_path)
            if img.mode in ('RGBA', 'LA', 'P'):
                img = img.convert('RGB')
            img.save(pdf_path, "PDF", resolution=100.0)
            return pdf_path

        elif ext in ('.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt', '.txt'):
            # Приоритет 1: LibreOffice (не требует MS Office вообще)
            if LIBREOFFICE_PATH:
                result = convert_via_libreoffice(src_path, src_dir)
                if result:
                    if result != pdf_path:
                        os.replace(result, pdf_path)
                    return pdf_path
                print(tr('LibreOffice не смог сконвертировать {0}, пробую MS Office...').format(os.path.basename(src_path)))

            # Приоритет 2: MS Office COM, если LibreOffice не нашёлся или не справился
            if HAS_MS_OFFICE:
                return convert_via_ms_office(src_path, pdf_path)

            print(tr('Не удалось сконвертировать {0}: не найден ни LibreOffice, ни MS Office.').format(os.path.basename(src_path)))
            return None

    except Exception as e:
        print(tr('Ошибка конвертации {0}: {1}').format(os.path.basename(src_path), e))
        return None

try:
    user_input = input(tr('ВВОД: ')).strip()
    if not user_input: sys.exit()

    paths = parse_dragged_paths(user_input)
    valid_extensions = ('.pdf', '.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt', '.txt', '.jpg', '.jpeg', '.png', '.heic', '.heif', '.webp')
    files_to_process, target_dir = scan_files(paths, valid_extensions)

    if not files_to_process: print(tr('Файлы не найдены!')); sys.exit()
    files_to_process.sort()

    print(tr('\nНайдено файлов: {0}\nШаг 1: Конвертация файлов в PDF...').format(len(files_to_process)))
    pdf_files, temp_files = [], []
    for f_path in files_to_process:
        res_pdf = convert_to_pdf(f_path)
        if res_pdf:
            pdf_files.append(res_pdf)
            if res_pdf != f_path: temp_files.append(res_pdf)

    print(tr('\nШаг 2: Настройка сборки итогового документа...\n1 - Настройка каждого файла по отдельности\n2 - Объединить все файлы в один единый PDF'))
    main_choice = input(tr('Ваш выбор (1 или 2): ')).strip()

    def parse_skip_input(skip_str):
        pages = set()
        if not skip_str: return pages
        for part in skip_str.split(','):
            if '-' in part:
                start, end = map(int, part.split('-'))
                for p_num in range(start, end + 1): pages.add(p_num)
            else: pages.add(int(part))
        return pages

    if main_choice == "2":
        output_pdf = os.path.join(target_dir, tr('_ОБЪЕДИНЕННЫЙ_ДОКУМЕНТ.pdf')); writer = PdfWriter()
        for pdf_path in pdf_files:
            b_name = os.path.basename(pdf_path).replace('_temp.pdf', '.pdf')
            print(tr('\n--- Файл: {0} ---').format(b_name))
            try:
                reader = PdfReader(pdf_path); total_pages = len(reader.pages)
                print(tr('Страниц: {0}\nИсключить страницы? (Например: 2, 5 или 10-12). Или нажмите ENTER:').format(total_pages))
                pages_to_skip = parse_skip_input(input(tr('Исключить страницы: ')).strip())
                for idx in range(total_pages):
                    if (idx + 1) in pages_to_skip: continue
                    writer.add_page(reader.pages[idx])
            except Exception as e: print(tr('Ошибка: {0}').format(e))
        with open(output_pdf, 'wb') as f_out: writer.write(f_out)
        print(tr('\nУСПЕШНО! Создан файл: "{0}"').format(os.path.basename(output_pdf)))
    else:
        for pdf_path in pdf_files:
            is_temp = pdf_path in temp_files
            b_name = os.path.basename(pdf_path).replace('_temp.pdf', '.pdf') if is_temp else os.path.basename(pdf_path)
            clean_name, _ = os.path.splitext(b_name)
            print(tr('\n--- Файл: {0} ---\n1 - Стандартный PDF\n2 - Сжать структуру\n3 - Исключить часть страниц\n4 - Нарезать на отдельные листы').format(b_name))
            ind_choice = input(tr('Ваш выбор (1, 2, 3 или 4): ')).strip()
            try:
                reader = PdfReader(pdf_path); total_pages = len(reader.pages)
                if ind_choice == "1" and is_temp:
                    writer = PdfWriter()
                    for page in reader.pages: writer.add_page(page)
                    with open(os.path.join(target_dir, clean_name + '.pdf'), 'wb') as f: writer.write(f)
                elif ind_choice == "2":
                    writer = PdfWriter()
                    for page in reader.pages: writer.add_page(page).compress_content_streams()
                    with open(os.path.join(target_dir, clean_name + tr('_сжатый.pdf')), 'wb') as f: writer.write(f)
                elif ind_choice == "3":
                    print(tr('Всего страниц: {0}').format(total_pages)); pages_to_skip = parse_skip_input(input(tr('Исключить страницы (через запятую или дефис): ')).strip())
                    writer = PdfWriter()
                    for idx in range(total_pages):
                        if (idx + 1) in pages_to_skip: continue
                        writer.add_page(reader.pages[idx])
                    with open(os.path.join(target_dir, clean_name + tr('_обрезанный.pdf')), 'wb') as f: writer.write(f)
                elif ind_choice == "4":
                    for idx in range(total_pages):
                        writer = PdfWriter(); writer.add_page(reader.pages[idx])
                        with open(os.path.join(target_dir, tr('{0}_стр_{1}.pdf').format(clean_name, idx+1)), 'wb') as f: writer.write(f)
            except Exception as e: print(tr('Ошибка: {0}').format(e))
        print(tr('\nУСПЕШНО! Все настройки применены.'))

    for temp_f in temp_files:
        if os.path.exists(temp_f): os.remove(temp_f)
except Exception as main_error: print(tr('\n[КРИТИЧЕСКАЯ ОШИБКА]:'), main_error)
input(tr('\nНажмите Enter, чтобы закрыть окно...'))
