# Engineering AI Toolkit

**Бесплатный набор утилит для Windows: готовит ваши файлы к работе с ChatGPT, Claude и другими ИИ, а заодно решает мелкие домашние задачи с фото, видео и документами.**

Одна папка на компьютере или флешке. В Windows ничего не устанавливается, права администратора не нужны. Обработка идёт на вашем компьютере.

*English summary below.*

## Что можно сделать

**Для всех**

| Задача | Утилита |
|---|---|
| Фото с айфона (HEIC) не открываются → сделать JPG | PhotoTools |
| Одинаковые фото забили диск → найти дубли | PhotoTools |
| Файлы `IMG_4821` → имена по дате съёмки, с возможностью вернуть старые | PhotoTools |
| Длинное голосовое, лекция или созвон → текст | MediaTranscriber |
| Word, Excel, PowerPoint, картинки → PDF, склеить или убрать страницы | OfficeToPDF |
| Документ или скан PDF → чистый текст, удобный для ИИ | OfficeConverter |
| Вырезать фрагмент видео, достать звук, поменять размер кадра | Downloader |

**Если вы работаете с документами**

| Кто вы | Задача | Утилита |
|---|---|---|
| Юрист, нормоконтролёр, студент | Собрать десятки документов в несколько файлов под лимиты ИИ | ContextMerger |
| Проектировщик | Чертёж DXF или DWG → тексты, штампы, длины линий по слоям | CADtoMD |
| Бухгалтер, кадровик, любой, у кого в файле чужие данные | Заменить ФИО, телефоны, e-mail, паспорта и ИНН на метки | Anonymizer |

⚠️ Anonymizer ищет по шаблонам и может что-то пропустить. Перед отправкой в ИИ просмотрите результат глазами.

## Как начать

1. На этой странице нажмите зелёную кнопку **Code**, затем **Download ZIP**.
2. Распакуйте архив в любую папку или на флешку.
3. Запустите `Launcher.bat`, выберите номер утилиты и перетащите файл или папку в окно.

Больше ничего искать и скачивать не нужно. При первом запуске набор сам загрузит то, что ему требуется, в свою же папку:

| Что | Когда | Сколько |
|---|---|---|
| Python и библиотеки | при первом запуске утилиты | от 11 МБ, для расшифровки аудио 400–500 МБ |
| Модель расшифровки Whisper | при первой расшифровке | около 150 МБ |
| Docling (точный разбор таблиц в PDF) | только если выбрать этот режим | около 2 ГБ |
| LibreOffice | когда впервые понадобится, спросит разрешения | около 360 МБ, на диске 1,5 ГБ |
| Tesseract (распознавание сканов) | когда впервые понадобится, спросит разрешения | около 30 МБ, на диске 80 МБ |

LibreOffice и Tesseract берутся с официальных страниц проектов и проверяются по контрольной сумме. Папку можно перенести на другой компьютер вместе со всем скачанным.

**Windows предупреждает о неизвестном файле?** Так она встречает любой скачанный `.bat` без платной подписи. Весь код открыт: его можно прочитать здесь до запуска.

## Обновление и язык

- Когда выходит новая версия, в меню появляется строка об этом. Обновление ставится пунктом **U**, только по вашему нажатию.
- Русский, English, Deutsch, Español, Italiano, Français, 简体中文. Язык берётся из Windows, сменить можно пунктом **L**. Переводы машинные, исправления приветствуются.

## Ограничения

- Только Windows, 64-разрядная.
- Утилиты работают в текстовом окне. Обычный интерфейс в планах.
- Downloader используйте для своих видео или там, где скачивание разрешено правилами площадки.

## Кто это сделал

Дмитрий Горчаков, инженер-мостовик. Собрал набор для себя, теперь делюсь. Код написан ИИ-агентами (Claude) по моей постановке, проверял я сам, на своих файлах. Ошибки и идеи пишите в [Issues](../../issues).

---

## English summary

A free portable toolkit for Windows. It prepares your files for ChatGPT, Claude and other AI assistants, and handles small everyday jobs with photos, video and documents. One folder, no installation, no admin rights, processing happens on your computer.

- **PhotoTools**: iPhone HEIC to JPG, duplicate photos, renaming by date taken
- **MediaTranscriber**: voice messages, lectures and calls to text
- **OfficeToPDF**: Word, Excel, PowerPoint and images to PDF
- **OfficeConverter**: documents and scanned PDFs to clean text for AI
- **Downloader**: download, trim and resize video
- **ContextMerger**: merge many documents into a few files that fit AI limits
- **CADtoMD**: text, title blocks and line lengths from DXF/DWG drawings
- **Anonymizer**: replaces names, phones, e-mails and ID numbers with labels (pattern-based, built for Russian data, always review the output)

**To start:** Code → Download ZIP → unpack → run `Launcher.bat`. Anything else the toolkit needs is downloaded into its own folder; it asks before the large downloads.

Interface languages: English, German, Spanish, Italian, French, Simplified Chinese, Russian.

## License

[MIT](LICENSE)
