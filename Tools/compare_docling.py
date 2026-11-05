"""
compare_docling.py — сравнение Docling и MarkItDown на одном PDF.

Запуск (в вашем ai_env):
    python compare_docling.py "путь\\к\\файлу.pdf" [--ocr]

Что делает:
  1. Находит страницы с таблицами через pdfplumber (независимый «эталон»).
  2. Конвертирует PDF через MarkItDown (как сейчас в OfficeConverter) и через Docling.
  3. Для Docling проверяет: на каких страницах таблицы эталона НЕ найдены
     (риск «таблица одна на странице -> принята за картинку»).
  4. Пишет файлы <имя>_markitdown.md, <имя>_docling.md и отчёт <имя>_report.txt
     рядом с PDF.

Зависимости: pip install docling markitdown[pdf] pdfplumber
Первый запуск Docling скачивает модели (~0,5 ГБ) — нужен интернет.
"""
import sys, time, os
from pathlib import Path


def reference_table_pages(pdf_path):
    import pdfplumber
    pages = {}
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            n = len(page.find_tables())
            if n:
                pages[i] = n
    return pages


def run_markitdown(pdf_path):
    from markitdown import MarkItDown
    t = time.time()
    text = MarkItDown().convert(pdf_path).text_content or ''
    return text, time.time() - t


def run_docling(pdf_path, use_ocr):
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions

    opts = PdfPipelineOptions()
    opts.do_ocr = use_ocr
    opts.do_table_structure = True
    opts.table_structure_options.do_cell_matching = True

    conv = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
    )
    t = time.time()
    result = conv.convert(pdf_path)
    dt = time.time() - t
    doc = result.document
    tables_by_page = {}
    for tbl in doc.tables:
        for prov in tbl.prov:
            tables_by_page[prov.page_no] = tables_by_page.get(prov.page_no, 0) + 1
    return doc.export_to_markdown(), dt, tables_by_page, len(doc.pictures)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    pdf = sys.argv[1]
    use_ocr = '--ocr' in sys.argv
    stem = str(Path(pdf).with_suffix(''))

    ref = reference_table_pages(pdf)
    md_text, md_t = run_markitdown(pdf)
    dl_text, dl_t, dl_tables, dl_pics = run_docling(pdf, use_ocr)

    Path(stem + '_markitdown.md').write_text(md_text, encoding='utf-8-sig')
    Path(stem + '_docling.md').write_text(dl_text, encoding='utf-8-sig')

    missed = [p for p in ref if p not in dl_tables]
    lines = [
        f'Файл: {pdf}',
        f'MarkItDown: {md_t:.1f} c, {len(md_text)} симв.',
        f'Docling:    {dl_t:.1f} c, {len(dl_text)} симв., картинок: {dl_pics}',
        f'Страниц с таблицами по pdfplumber: {len(ref)} -> {sorted(ref)}',
        f'Страниц с таблицами по Docling:    {len(dl_tables)} -> {sorted(dl_tables)}',
        f'ПРОПУЩЕНО Docling (есть у pdfplumber, нет у Docling): {missed or "нет"}',
        '',
        'Дальше сравнить вручную таблицы 5.1, 6.1, 8.1, А.1, Б.1, Б.2 в двух .md.',
    ]
    report = '\n'.join(lines)
    Path(stem + '_report.txt').write_text(report, encoding='utf-8-sig')
    print(report)


if __name__ == '__main__':
    main()
