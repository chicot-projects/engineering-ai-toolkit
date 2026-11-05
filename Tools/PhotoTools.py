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


print('===================================================')
print('               ФОТО-ИНСТРУМЕНТЫ')
print('===================================================')
print('1 - Конвертировать HEIC/HEIF -> JPG')
print('2 - Найти и удалить дубликаты фотографий')
print()

try:
    mode = input('Выберите режим (1 или 2): ').strip()
    if mode == '1':
        run_heic_converter()
    elif mode == '2':
        run_duplicate_finder()
    else:
        print('Неверный выбор.')
except Exception as main_error:
    print('\n[КРИТИЧЕСКАЯ ОШИБКА]:', main_error)

input('\nРабота завершена. Нажмите Enter, чтобы закрыть окно...')
