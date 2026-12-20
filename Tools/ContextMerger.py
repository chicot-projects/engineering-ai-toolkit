import os
import sys
import warnings

warnings.filterwarnings("ignore", category=RuntimeWarning)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n import tr
from core_paths import parse_dragged_paths, scan_files

print(tr('===================================================\n     СБОРЩИК СУПЕР-ТОМОВ ДЛЯ CLAUDE PROJECTS\n===================================================\nПеретащите сюда ОДНУ ПАПКУ с текстовыми файлами нормативов (.md / .txt),\nчтобы упаковать их в плотные Тома под лимиты проектов.\n'))

try:
    user_input = input(tr('ВВОД ПАПКИ: ')).strip()
    if not user_input:
        sys.exit()

    paths = parse_dragged_paths(user_input)
    # recursive=True + автоматическое исключение ai_env/__pycache__/.git и т.п.
    # (раньше при перетаскивании всей папки "Програмки" сюда затягивался мусор
    #  из установленных библиотек — license.md, readme.txt и т.д.)
    files_to_merge, target_dir = scan_files(paths, ('.md', '.txt'), recursive=True)

    if not files_to_merge:
        print(tr('Текстовые файлы для сборки не найдены!'))
        input('Enter...')
        sys.exit()

    files_to_merge.sort()
    print(tr('Найдено файлов для упаковки: {0}').format(len(files_to_merge)))

    MAX_TOM_SIZE = 350000
    OVERLAP_SIZE = 1500

    current_tom_text = ""
    tom_counter = 1

    for f_path in files_to_merge:
        f_name = os.path.basename(f_path)
        try:
            with open(f_path, 'r', encoding='utf-8-sig', errors='ignore') as f_in:
                file_content = f_in.read()

            doc_xml = f"<document name=\"{f_name}\">\n{file_content}\n</document>\n\n"

            if len(current_tom_text) + len(doc_xml) > MAX_TOM_SIZE and current_tom_text:
                tom_file_name = tr('_ИНЖЕНЕРНЫЙ_ТОМ_{0}.md').format(tom_counter)
                with open(os.path.join(target_dir, tom_file_name), 'w', encoding='utf-8-sig') as f_out:
                    f_out.write(current_tom_text)
                print(tr("✓ Создан плотный: '{0}' ({1} симв.)").format(tom_file_name, len(current_tom_text)))

                current_tom_text = current_tom_text[-OVERLAP_SIZE:] + doc_xml
                tom_counter += 1
            else:
                current_tom_text += doc_xml
        except Exception as e:
            print(tr('Ошибка чтения файла {0}: {1}').format(f_name, e))

    if current_tom_text:
        tom_file_name = tr('_ИНЖЕНЕРНЫЙ_ТОМ_{0}.md').format(tom_counter)
        with open(os.path.join(target_dir, tom_file_name), 'w', encoding='utf-8-sig') as f_out:
            f_out.write(current_tom_text)
        print(tr("✓ Создан финальный: '{0}' ({1} симв.)").format(tom_file_name, len(current_tom_text)))

    print(tr('\n===================================================\nУСПЕШНО! Все нормативы упакованы в Супер-Тома.\n==================================================='))
except Exception as main_error:
    print(tr('\n[КРИТИЧЕСКАЯ ОШИБКА СБОРЩИКА]:'), main_error)
input(tr('\nНажмите Enter, чтобы закрыть окно...'))
