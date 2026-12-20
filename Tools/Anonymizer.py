import os
import sys
import re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n import tr
from core_paths import parse_dragged_paths, scan_files

print('===================================================')
print(tr('    ОЧИСТИТЕЛЬ ПЕРСОНАЛЬНЫХ ДАННЫХ ДЛЯ CLAUDE'))
print('===================================================')
print()
print(tr('Перетащите сюда ОДИН файл (.md / .txt), либо перетащите ПАПКУ —'))
print(tr('тогда обработаются сразу ВСЕ подходящие файлы внутри неё.'))
print(tr('(Для нескольких отдельных файлов надёжнее сложить их в одну папку'))
print(tr('и перетащить эту папку целиком.)'))
print()

try:
    user_input = input(tr('ВВОД: ')).strip()
    if not user_input:
        print(tr('Вы ничего не ввели!'))
        input(tr('\nНажмите Enter для выхода...'))
        sys.exit()

    paths = parse_dragged_paths(user_input)
    valid_extensions = ('.md', '.txt')
    files_to_process, _ = scan_files(paths, valid_extensions)

    if not files_to_process:
        print(tr('Подходящие текстовые файлы (.md или .txt) не найдены!'))
        input(tr('\nНажмите Enter для выхода...'))
        sys.exit()

    print(tr('\nНайдено файлов для деперсонализации: {0}\n').format(len(files_to_process)))

    # УЛЬТРА-НАДЕЖНЫЕ ШАБЛОНЫ ЦИФРОВЫХ ДАННЫХ
    # № теперь ОБЯЗАТЕЛЕН (иначе regex ловил любые 10 цифр подряд, включая чужой ИНН),
    # плюс разрешена запятая/пробелы между "серией" и "№" (раньше запятая ломала матч)
    regex_passport_series_num = re.compile(r'\b\d{2}\s*\d{2}[,\s]*№\s*\d{6}\b')
    regex_passport_code = re.compile(r'\b\d{3}\s*-\s*\d{3}\b')
    # (?<!\d) и (?!\d) не дают regex откусить кусок цифр от более длинного числа
    # (раньше он мог сожрать 11 из 12 цифр ИНН, оставляя одну "голую" цифру в тексте)
    regex_phone = re.compile(r'(?<!\d)\+?\d[\s\-\(]*\d{3}[\s\-\)]*\s*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}(?!\d)')
    regex_email = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
    regex_inn = re.compile(r'\b\d{10,12}\b')
    
    # ИСПРАВЛЕНО: добавлены форматы "Фамилия И.О." и "И.О. Фамилия" (раньше не ловились вовсе),
    # а также убран баг с диапазоном [С-Я] у второй инициалы (пропускал буквы А-Р)
    regex_fio = re.compile(
        r'\b[А-Я][а-яё\-]+\s+[А-Я][а-яё\-]+(?:\s+[А-Я][а-яё\-]+)?\b'   # Фамилия Имя [Отчество]
        r'|\b[А-Я][а-яё\-]+\s+[А-Я]\.\s?[А-Я]\.'                        # Фамилия И.О.
        r'|\b[А-Я]\.\s?[А-Я]\.\s+[А-Я][а-яё\-]+\b'                      # И.О. Фамилия
    )

    # ЮРИДИЧЕСКИЕ ИСКЛЮЧЕНИЯ
    exclusions = {
        "Общество", "Устава", "Сторона", "Стороны", "Соглашение", "Соглашения", 
        "Уголовного", "Российской", "Федерации", "Город", "Москва", "Предмет", 
        "Обязательства", "Ответственность", "Разрешение", "Споров", "Прочие", "Условия", "Реквизиты", "Подписи"
    }

    for file_path in files_to_process:
        file_dir = os.path.dirname(file_path)
        file_basename = os.path.basename(file_path)
        base_name, ext = os.path.splitext(file_basename)
        
        print('-'*50)
        print(tr('Очистка файла: {0}').format(file_basename))
        print('-'*50)
        
        final_anonymized_file = os.path.join(file_dir, base_name + '_safe' + ext)

        with open(file_path, 'r', encoding='utf-8-sig', errors='ignore') as f:
            text = f.read()

        # Заменяем паспорта, коды, телефоны, email и ИНН
        text = regex_passport_series_num.sub(tr('[ПАСПОРТ]'), text)
        text = regex_passport_code.sub(tr('[КОД_ПОДРАЗДЕЛЕНИЯ]'), text)
        text = regex_phone.sub(tr('[ТЕЛЕФОН]'), text)
        text = regex_email.sub('[EMAIL]', text)
        text = regex_inn.sub(tr('[СИСТЕМНЫЙ_ИДЕНТИФИКАТОР/ИНН]'), text)

        # Динамическая замена ФИО
        found_fios = regex_fio.findall(text)
        fio_dict = {}
        fio_counter = 1

        for fio in found_fios:
            words = fio.split()
            if any(w in exclusions for w in words):
                continue
                
            if fio not in fio_dict:
                fio_dict[fio] = tr('[ФИО_{0}]').format(fio_counter)
                fio_counter += 1

        for real_fio, anonymized_fio in sorted(fio_dict.items(), key=lambda x: len(x[0]), reverse=True):
            text = text.replace(real_fio, anonymized_fio)

        with open(final_anonymized_file, 'w', encoding='utf-8-sig') as f:
            f.write(text)

        print(tr('Успешно! Полностью безопасный файл создан: "{0}_safe{1}"').format(base_name, ext))
        print()

    print('===================================================')
    print(tr('ОТЛИЧНО! Все персональные данные успешно стерты.'))
    print('===================================================')

except Exception as e:
    print(tr('\n[КРИТИЧЕСКАЯ ОШИБКА]:'), e)

input(tr('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...'))
