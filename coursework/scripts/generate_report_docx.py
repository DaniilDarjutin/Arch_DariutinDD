from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Отчет_по_курсовой_работе.md"
TARGET = ROOT / "Отчет_по_курсовой_работе.docx"


def set_document_defaults(document: Document) -> None:
    section = document.sections[0]
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(3)
    section.right_margin = Cm(1.5)

    style = document.styles["Normal"]
    style.font.name = "Times New Roman"
    style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    style.font.size = Pt(14)


def set_paragraph_format(paragraph, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line_indent=True):
    fmt = paragraph.paragraph_format
    fmt.line_spacing = 1.5
    fmt.space_after = Pt(0)
    fmt.space_before = Pt(0)
    if first_line_indent:
        fmt.first_line_indent = Cm(1.25)
    else:
        fmt.first_line_indent = Cm(0)
    paragraph.alignment = align


def add_page_number(paragraph):
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")

    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = "PAGE"

    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")

    run._r.append(fld_char1)
    run._r.append(instr_text)
    run._r.append(fld_char2)


def add_title_page(document: Document) -> None:
    p = document.add_paragraph()
    set_paragraph_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, first_line_indent=False)
    p.add_run("МИНИСТЕРСТВО НАУКИ И ВЫСШЕГО ОБРАЗОВАНИЯ\n").bold = True
    p.add_run("РОССИЙСКОЙ ФЕДЕРАЦИИ\n").bold = True
    p.add_run("Национальный исследовательский технологический университет «МИСИС»\n")
    p.add_run("Курсовая работа по дисциплине «Архитектура программных систем»")

    for _ in range(6):
        document.add_paragraph()

    p = document.add_paragraph()
    set_paragraph_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, first_line_indent=False)
    p.add_run("МИКРОСЕРВИСНАЯ ПЛАТФОРМА ДЛЯ СТУДЕНТОВ\n").bold = True
    p.add_run("С КЕШИРОВАНИЕМ, EVENT-DRIVEN ВЗАИМОДЕЙСТВИЕМ,\n").bold = True
    p.add_run("МОНИТОРИНГОМ, CQRS И EVENT SOURCING").bold = True

    for _ in range(6):
        document.add_paragraph()

    p = document.add_paragraph()
    set_paragraph_format(p, align=WD_ALIGN_PARAGRAPH.RIGHT, first_line_indent=False)
    p.add_run("Выполнил: студент группы БИВТ-23-СП-2\n")
    p.add_run("Дарьютин Даниил Денисович\n\n")
    p.add_run("Проверил: ____________________")

    for _ in range(5):
        document.add_paragraph()

    p = document.add_paragraph()
    set_paragraph_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, first_line_indent=False)
    p.add_run("Москва\n2026")

    document.add_page_break()


def add_header_footer(document: Document) -> None:
    section = document.sections[0]
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(paragraph)


def add_markdown_content(document: Document, markdown_text: str) -> None:
    lines = markdown_text.splitlines()
    in_code = False
    code_buffer = []

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("```"):
            if in_code:
                p = document.add_paragraph()
                set_paragraph_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, first_line_indent=False)
                run = p.add_run("\n".join(code_buffer))
                run.font.name = "Courier New"
                run._element.rPr.rFonts.set(qn("w:eastAsia"), "Courier New")
                run.font.size = Pt(11)
                code_buffer = []
                in_code = False
            else:
                in_code = True
            continue

        if in_code:
            code_buffer.append(line)
            continue

        if not stripped:
            document.add_paragraph()
            continue

        if stripped == "---":
            document.add_page_break()
            continue

        if stripped.startswith("# "):
            p = document.add_paragraph()
            set_paragraph_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, first_line_indent=False)
            run = p.add_run(stripped[2:])
            run.bold = True
            run.font.size = Pt(16)
            continue

        if stripped.startswith("## "):
            p = document.add_paragraph()
            set_paragraph_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, first_line_indent=False)
            run = p.add_run(stripped[3:])
            run.bold = True
            run.font.size = Pt(14)
            continue

        if stripped.startswith("### "):
            p = document.add_paragraph()
            set_paragraph_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, first_line_indent=False)
            run = p.add_run(stripped[4:])
            run.bold = True
            continue

        if stripped.startswith("- "):
            p = document.add_paragraph(style="List Bullet")
            set_paragraph_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_line_indent=False)
            p.add_run(stripped[2:])
            continue

        p = document.add_paragraph()
        set_paragraph_format(p)

        cursor = 0
        while cursor < len(line):
            if line[cursor:cursor + 2] == "**":
                end = line.find("**", cursor + 2)
                if end == -1:
                    p.add_run(line[cursor:])
                    break
                run = p.add_run(line[cursor + 2:end])
                run.bold = True
                cursor = end + 2
                continue
            p.add_run(line[cursor])
            cursor += 1


def main():
    text = SOURCE.read_text(encoding="utf-8")
    document = Document()
    set_document_defaults(document)
    add_header_footer(document)
    add_title_page(document)
    add_markdown_content(document, text)
    document.save(TARGET)
    print(TARGET)


if __name__ == "__main__":
    main()
