import os, sys, subprocess, warnings, re
warnings.filterwarnings("ignore", category=RuntimeWarning)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core_paths import parse_dragged_paths, scan_files

# ПРОВЕРКА И АВТОУСТАНОВКА БИБЛИОТЕК В PORTABLE-СРЕДУ
try:
    import ezdxf
except ImportError:
    print('===================================================\n[СИСТЕМА] АВТОМАТИЧЕСКАЯ НАСТРОЙКА PORTABLE-СРЕДЫ\n===================================================\nЗагружаю модули анализа чертежей AutoCAD...')
    # ИСПРАВЛЕНО: раньше здесь угадывался путь к ai_env/Scripts/pip.exe, а если
    # его не было — тихо ставилось в СИСТЕМНЫЙ pip (мимо портативной среды).
    # sys.executable -m pip корректен, если .bat уже запустил скрипт через
    # ai_env\Scripts\python.exe — тогда пакет гарантированно уйдёт именно туда.
    try:
        subprocess.run([sys.executable, '-m', 'pip', 'install', 'ezdxf', '--no-cache-dir'], check=True)
        import ezdxf; print('\n[СИСТЕМА] Настройка успешно завершена! Перезапустите утилиту.'); sys.exit()
    except Exception as e: print(f'\nОшибка автоустановки: {e}'); sys.exit()

print('===================================================\n     УНИВЕРСАЛЬНЫЙ CAD-КОНВЕРТЕР (ВЕРСИЯ 5.3)\n===================================================\nПеретащите сюда ОДИН чертёж (.dwg / .dxf), либо перетащите ПАПКУ —\nтогда обработаются сразу ВСЕ чертежи внутри неё.\n')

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
    except Exception as e: print(f"Ошибка DWG: {e}")
    return sorted(list(set(strings)))

try:
    user_input = input('ВВОД: ').strip()
    if not user_input: sys.exit()

    paths = parse_dragged_paths(user_input)
    valid_exts = ('.dwg', '.dxf')
    files_to_process, target_dir = scan_files(paths, valid_exts)

    if not files_to_process: print('Чертежи не найдены!'); sys.exit()
    print(f'\nНайдено чертежей: {len(files_to_process)}\nИзвлекаю спецификации и текст...\n')

    for file_path in files_to_process:
        file_dir = os.path.dirname(file_path)
        pure_name, ext = os.path.splitext(os.path.basename(file_path))
        final_md = os.path.join(file_dir, pure_name + '_cad_data.md')
        print(f'Обработка: {pure_name}{ext}')

        if ext.lower() == '.dwg':
            text_data = extract_text_from_raw_dwg(file_path)
            with open(final_md, 'w', encoding='utf-8-sig') as out_f:
                out_f.write(f"# ДАННЫЕ ИЗ БИНАРНОГО ЧЕРТЕЖА: {pure_name}.dwg\n\n## 📝 ВСЕ НАЙДЕННЫЕ ВЫНОСКИ, МАРКИРОВКИ И ШТАМПЫ КМД:\n\n")
                if text_data:
                    for line in text_data: out_f.write(f"- {line}\n")
                else: out_f.write("*Текст не обнаружен.*\n")
            print(f'Успешно создан файл: "{pure_name}_cad_data.md"')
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
                            if attrib.dxf.text.strip(): extracted_text.append(f"- [Блок: {entity.dxf.name} / Слой: {entity.dxf.layer}] {attrib.dxf.text.strip()}")
                    elif dxftype in ('LINE', 'LWPOLYLINE', 'POLYLINE'):
                        try:
                            length = (entity.dxf.start - entity.dxf.end).magnitude if dxftype == 'LINE' else entity.length()
                            if length > 0: layer_lengths[entity.dxf.layer] = layer_lengths.get(entity.dxf.layer, 0.0) + length
                        except Exception: pass
                with open(final_md, 'w', encoding='utf-8-sig') as out_f:
                    out_f.write(f"# СВЕДЕНИЯ ИЗ ЧЕРТЕЖА: {pure_name}.dxf\n\n## 📊 СВОДНЫЕ ДЛИНЫ ПО СЛОЯМ:\n\n")
                    if layer_lengths:
                        for layer, total_len in sorted(layer_lengths.items()): out_f.write(f"* **Слой '{layer}':** {total_len:.2f} ед.\n")
                    else: out_f.write("*Линии не найдены.*\n")
                    out_f.write("\n## 📝 ВСЕ ВЫНОСКИ И МАРКИРОВКИ:\n\n")
                    if extracted_text: out_f.write('\n'.join(extracted_text))
                    else: out_f.write("*Текст не найден.*\n")
                print(f'Успешно создан файл: "{pure_name}_cad_data.md"')
            except Exception as e: print(f'Ошибка структуры DXF: {e}')
        print()
    print('===================================================\nОТЛИЧНО! Все чертежи успешно обработаны.\n===================================================')
except Exception as main_error: print('\n[КРИТИЧЕСКАЯ ОШИБКА]:', main_error)
input('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...')
