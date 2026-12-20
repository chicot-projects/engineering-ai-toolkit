# Engineering AI Toolkit

**Портативная инженерная экосистема:** набор утилит для флешки. Готовит проектную документацию, чертежи и записи совещаний к работе с ИИ-ассистентами (Claude, ChatGPT), а персональные данные из них вычищает заранее.

*English summary below.*

## Зачем

Инженеру, который работает с ИИ, мешают три вещи. ИИ плохо читает PDF-сканы, Excel и чертежи. У проектов Claude есть лимиты на объём загружаемого контекста. И в документах есть то, что отдавать в облако нельзя: ФИО, телефоны, паспортные данные.

Набор решает все три задачи на любом компьютере с Windows, без установки программ и без прав администратора. Python и библиотеки ставятся в папку рядом со скриптами при первом запуске.

```
документ / чертёж / видео  →  Markdown  →  обезличивание  →  склейка в тома  →  Claude Projects
```

## Что внутри

| № в меню | Утилита | Что делает |
|---|---|---|
| 1 | **OfficeConverter** | Word, Excel, PowerPoint, PDF → Markdown, без MS Office. Сканы распознаёт через OCR (Tesseract), сложные таблицы — через Docling. |
| 2 | **OfficeToPDF** | Офисные файлы и изображения → PDF с сохранением форматирования (LibreOffice или MS Office). |
| 3 | **MediaTranscriber** | Видео и аудио → текст (Whisper), полностью локально. |
| 4 | **ContextMerger** | Склеивает папку нормативов (.md/.txt) в плотные «тома» под лимиты Claude Projects. |
| 5 | **Anonymizer** | Заменяет ФИО, телефоны, e-mail, паспортные данные и ИНН на метки перед отправкой в ИИ. |
| 6 | **CADtoMD** | Чертежи AutoCAD → Markdown для ИИ. Из DXF: все тексты и атрибуты блоков со слоями, суммарные длины линий по слоям. Из DWG: тексты, выноски и штампы, найденные в двоичном файле. |
| 7 | **Downloader** | Скачивание видео по ссылке (yt-dlp) для последующей расшифровки. Для файлов на компьютере — обрезка фрагмента, извлечение звука, смена размера кадра (например, 1800×1200 → 1024×768: вписать, обрезать края или добавить полосы), стабилизация дрожащего видео и шумодав. |
| 8 | **PhotoTools** | HEIC → JPG, поиск дубликатов фото, переименование фото и видео по дате съёмки (EXIF / метаданные видео / дата в имени) с журналом и откатом. |
| 9 | — | Обновление yt-dlp. |
| U | **Updater** | Проверка и установка новой версии набора с GitHub (только по нажатию; Python и библиотеки не переустанавливаются). |

Вспомогательное: `core_paths.py` — общий разбор перетащенных в окно путей и обход папок. `compare_docling.py` — сравнение качества распознавания таблиц в PDF двумя движками (MarkItDown и Docling).

## Как запустить

1. Скопируйте `Launcher.bat` и папку `Tools` на флешку или в любую папку.
2. Запустите `Launcher.bat`. При первом запуске скачается портативный Python (~11 МБ) и нужные библиотеки. Интернет нужен только в этот раз.
3. Выберите пункт меню и перетащите файл или папку в окно.

Для OCR сканов нужен Tesseract, для PDF с форматированием — LibreOffice или MS Office. Если их нет, утилита скажет об этом.

## Язык интерфейса

Русский, English, Deutsch, Español, Italiano, Français, 简体中文 — язык берётся из настроек Windows, сменить можно пунктом **L** в меню. Переводы машинные: исправления приветствуются.

## Ограничения

- **Anonymizer ищет по шаблонам** (регулярные выражения). Гарантии полной обезличенности он не даёт: перед отправкой конфиденциальных документов результат нужно просмотреть глазами.
- **Downloader** используйте только для своего контента или там, где скачивание разрешено правилами площадки.
- Работает под Windows (батники, портативный Python для Windows).

## Как сделано

Инструменты придуманы мной для своей работы. Код написан ИИ-агентами (Claude) по моей постановке, а проверку на реальных проектных документах и доводку до рабочего состояния делал я. Проект живой: утилиты дорабатываются по мере появления новых задач. История изменений — в [CHANGELOG.md](CHANGELOG.md).

**Автор:** Дмитрий Горчаков — главный инженер-конструктор, мосты и инфраструктура. [LinkedIn](https://www.linkedin.com/in/dmitriygorchakov/)

---

## English summary

A portable Windows toolkit (runs from a USB stick, no installation or admin rights) that prepares engineering documents for AI assistants:

- **OfficeConverter**: Word/Excel/PowerPoint/PDF → Markdown, with OCR for scans and Docling for complex tables
- **CADtoMD**: AutoCAD drawings → Markdown for AI (DXF: texts, block attributes, line lengths per layer; DWG: texts found in the binary file)
- **Anonymizer**: masks names, phone numbers, e-mails, passport data and tax IDs before anything goes to the cloud (pattern-based, review the output)
- **ContextMerger**: packs standards and specs into dense volumes that fit Claude Projects limits
- **MediaTranscriber**: local speech-to-text (Whisper)
- Plus PDF conversion, a media downloader and photo tools

Interface languages: Russian, English, German, Spanish, Italian, French, Simplified Chinese. The language follows Windows; change it with menu item **L**. Translations are machine-made, corrections are welcome.

Designed by a bridge engineer for his own daily work. The code was written by AI agents (Claude) to my specification; I tested it on real project documents and brought it into everyday use.

## License

[MIT](LICENSE)
