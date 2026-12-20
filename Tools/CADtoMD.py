import os, sys, subprocess, warnings, re
warnings.filterwarnings("ignore", category=RuntimeWarning)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n import tr
from core_paths import parse_dragged_paths, scan_files

# ПРОВЕРКА И АВТОУСТАНОВКА БИБЛИОТЕК В PORTABLE-СРЕДУ
try:
    import ezdxf
except ImportError:
    print(tr('===================================================\n[СИСТЕМА] АВТОМАТИЧЕСКАЯ НАСТРОЙКА PORTABLE-СРЕДЫ\n===================================================\nЗагружаю модули анализа чертежей AutoCAD...'))
    # ИСПРАВЛЕНО: раньше здесь угадывался путь к ai_env/Scripts/pip.exe, а если
    # его не было — тихо ставилось в СИСТЕМНЫЙ pip (мимо портативной среды).
    # sys.executable -m pip корректен, если .bat уже запустил скрипт через
    # ai_env\Scripts\python.exe — тогда пакет гарантированно уйдёт именно туда.
    try:
        subprocess.run([sys.executable, '-m', 'pip', 'install', 'ezdxf', '--no-cache-dir'], check=True)
        import ezdxf; print(tr('\n[СИСТЕМА] Настройка успешно завершена! Перезапустите утилиту.')); sys.exit()
    except Exception as e: print(tr('\nОшибка автоустановки: {0}').format(e)); sys.exit()

print(tr('===================================================\n     УНИВЕРСАЛЬНЫЙ CAD-КОНВЕРТЕР (ВЕРСИЯ 5.3)\n===================================================\nПеретащите сюда ОДИН чертёж (.dwg / .dxf), либо перетащите ПАПКУ —\nтогда обработаются сразу ВСЕ чертежи внутри неё.\n'))

def extract_text_from_raw_dwg(dwg_path):
    strings = []
    try:
        with open(dwg_path, 'rb') as f: content = f.read()
        pattern = re.compile(b'[\\x20-\\x7E\\x80-\\xFF\\s\\-_\\.,:\\(\\)\\[\\]\\/]{4,}')
        for match in pattern.findall(content):
            for encoding in ('utf-8', 'cp1251'):
                try:
                    decoded = match.decode(encoding, errors='strict').strip()
                    if len(decoded) > 3 and not decoded.startswith('AcDb') and not decoded.isnumeric():
                        clean_str = re.sub(r'\\[pP][a-z0-9]*;', '', decoded)
                        clean_str = re.sub(r'[{}\\]', '', clean_str).strip()
                        if len(clean_str) > 3: strings.append(clean_str)
                    break
                except Exception: continue
    except Exception as e: print(tr('Ошибка DWG: {0}').format(e))
    return sorted(list(set(strings)))

try:
    user_input = input(tr('ВВОД: ')).strip()
    if not user_input: sys.exit()

    paths = parse_dragged_paths(user_input)
    valid_exts = ('.dwg', '.dxf')
    files_to_process, target_dir = scan_files(paths, valid_exts)

    if not files_to_process: print(tr('Чертежи не найдены!')); sys.exit()
    print(tr('\nНайдено чертежей: {0}\nИзвлекаю спецификации и текст...\n').format(len(files_to_process)))

    for file_path in files_to_process:
        file_dir = os.path.dirname(file_path)
        pure_name, ext = os.path.splitext(os.path.basename(file_path))
        final_md = os.path.join(file_dir, pure_name + '_cad_data.md')
        print(tr('Обработка: {0}{1}').format(pure_name, ext))

        if ext.lower() == '.dwg':
            text_data = extract_text_from_raw_dwg(file_path)
            with open(final_md, 'w', encoding='utf-8-sig') as out_f:
                out_f.write(tr('# ДАННЫЕ ИЗ БИНАРНОГО ЧЕРТЕЖА: {0}.dwg\n\n## 📝 ВСЕ НАЙДЕННЫЕ ВЫНОСКИ, МАРКИРОВКИ И ШТАМПЫ КМД:\n\n').format(pure_name))
                if text_data:
                    for line in text_data: out_f.write(f"- {line}\n")
                else: out_f.write(tr('*Текст не обнаружен.*\n'))
            print(tr('Успешно создан файл: "{0}_cad_data.md"').format(pure_name))
        elif ext.lower() == '.dxf':
            try:
                doc = ezdxf.readfile(file_path); msp = doc.modelspace()
                extracted_text, layer_lengths = [], {}
                for entity in msp:
                    dxftype = entity.dxftype()
                    if dxftype in ('TEXT', 'MTEXT'):
                        txt = entity.dxf.text if dxftype == 'TEXT' else entity.text
                        if txt.strip(): extracted_text.append(f"- [{entity.dxf.layer}] {txt.strip()}")
                    elif dxftype == 'INSERT' and entity.attribs:
                        for attrib in entity.attribs:
                            if attrib.dxf.text.strip(): extracted_text.append(tr('- [Блок: {0} / Слой: {1}] {2}').format(entity.dxf.name, entity.dxf.layer, attrib.dxf.text.strip()))
                    elif dxftype in ('LINE', 'LWPOLYLINE', 'POLYLINE'):
                        try:
                            length = (entity.dxf.start - entity.dxf.end).magnitude if dxftype == 'LINE' else entity.length()
                            if length > 0: layer_lengths[entity.dxf.layer] = layer_lengths.get(entity.dxf.layer, 0.0) + length
                        except Exception: pass
                with open(final_md, 'w', encoding='utf-8-sig') as out_f:
                    out_f.write(tr('# СВЕДЕНИЯ ИЗ ЧЕРТЕЖА: {0}.dxf\n\n## 📊 СВОДНЫЕ ДЛИНЫ ПО СЛОЯМ:\n\n').format(pure_name))
                    if layer_lengths:
                        for layer, total_len in sorted(layer_lengths.items()): out_f.write(tr("* **Слой '{0}':** {1:.2f} ед.\n").format(layer, total_len))
                    else: out_f.write(tr('*Линии не найдены.*\n'))
                    out_f.write(tr('\n## 📝 ВСЕ ВЫНОСКИ И МАРКИРОВКИ:\n\n'))
                    if extracted_text: out_f.write('\n'.join(extracted_text))
                    else: out_f.write(tr('*Текст не найден.*\n'))
                print(tr('Успешно создан файл: "{0}_cad_data.md"').format(pure_name))
            except Exception as e: print(tr('Ошибка структуры DXF: {0}').format(e))
        print()
    print(tr('===================================================\nОТЛИЧНО! Все чертежи успешно обработаны.\n==================================================='))
except Exception as main_error: print(tr('\n[КРИТИЧЕСКАЯ ОШИБКА]:'), main_error)
input(tr('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...'))
