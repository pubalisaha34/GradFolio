"""Steps 3.1 and 3.3: check that an upload is a usable PDF or Word file, then read its text and layout.

PyMuPDF gives us the text in small pieces called *spans*, each with its font,
size, boldness and position on the page. We join the spans of one visual line
into a `Line`, and keep the style details because they help find headings later.

Word files (.docx) are read with python-docx. They have no page positions, so each
paragraph becomes one `Line` with its font size, boldness and indent, in reading order.
Every later step works the same way for both kinds of file.
"""

import io
import re
import zipfile
from collections import Counter
from dataclasses import dataclass, field

import pymupdf


class ResumeValidationError(ValueError):
    """The upload cannot be used. The message is shown to the student as it is."""


@dataclass
class Line:
    """One line of text as it appears on the page."""

    text: str
    page: int  # 0-based page number
    size: float  # font size in points (the largest span on the line)
    bold: bool  # True if most of the line's characters are bold
    x0: float  # left edge
    x1: float  # right edge
    y0: float  # top edge
    y1: float  # bottom edge


@dataclass
class ExtractedPdf:
    """Everything later steps need from the PDF."""

    lines: list[Line]
    page_count: int
    page_width: float
    fonts: list[str]  # font families used, most used first
    image_count: int
    multi_column: bool  # True if text sits in two or more side-by-side columns
    body_font_size: float  # the most common font size (normal text)
    stats: dict = field(default_factory=dict)

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)


# PyMuPDF marks bold text with this bit in a span's "flags".
_BOLD_FLAG = 1 << 4
# Embedded fonts often have a random prefix, e.g. "ABCDEF+Calibri-Bold".
_SUBSET_PREFIX = re.compile(r"^[A-Z]{6}\+")
# Fewer readable characters than this means the PDF is probably a scanned image.
MIN_TEXT_CHARS = 150


DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def file_kind(data: bytes) -> str | None:
    """'pdf', 'docx' or None, from the file's first bytes (not its name, which can be wrong)."""
    if data[:1024].lstrip().startswith(b"%PDF-"):
        return "pdf"
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if "word/document.xml" in archive.namelist():
                    return "docx"
        except zipfile.BadZipFile:
            return None
    return None


def validate_upload(data: bytes, filename: str, content_type: str | None, max_bytes: int, max_pages: int) -> None:
    """Step 3.1: reject files we cannot or should not parse, with a clear reason."""
    name = filename.lower()
    if name.endswith(".doc") or content_type == "application/msword":
        raise ResumeValidationError(
            "Old Word files (.doc) cannot be read. Please save it as .docx or PDF and upload that."
        )
    if not name.endswith((".pdf", ".docx")) and content_type not in ("application/pdf", DOCX_TYPE):
        raise ResumeValidationError("Please upload your resume as a PDF or Word (.docx) file.")
    if len(data) == 0:
        raise ResumeValidationError("The file is empty.")
    if len(data) > max_bytes:
        raise ResumeValidationError(f"The file is too large. The limit is {max_bytes // (1024 * 1024)} MB.")
    if name.endswith(".docx") or content_type == DOCX_TYPE:
        _validate_docx(data, max_pages)
        return
    # Every real PDF starts with "%PDF-". This catches renamed Word files or images.
    if not data[:1024].lstrip().startswith(b"%PDF-"):
        raise ResumeValidationError("This file is not a valid PDF.")

    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # PyMuPDF raises several error types for broken files
        raise ResumeValidationError("This PDF could not be opened. It may be damaged.") from exc
    with document:
        if document.needs_pass:
            raise ResumeValidationError("This PDF is password-protected. Please upload an unlocked copy.")
        if document.page_count > max_pages:
            raise ResumeValidationError(
                f"The resume has {document.page_count} pages. Please keep it to {max_pages} pages or fewer."
            )
        text_chars = sum(len(page.get_text().strip()) for page in document)
    if text_chars < MIN_TEXT_CHARS:
        raise ResumeValidationError(
            "We could not find any text in this PDF. It looks like a scanned image. "
            "Please export your resume from Word, Google Docs or LaTeX as a PDF and upload that."
        )


def _validate_docx(data: bytes, max_pages: int) -> None:
    if file_kind(data) != "docx":
        raise ResumeValidationError("This file is not a valid Word (.docx) document.")
    try:
        extracted = extract_docx(data)
    except Exception as exc:
        raise ResumeValidationError("This Word file could not be opened. It may be damaged.") from exc
    if extracted.page_count > max_pages:
        raise ResumeValidationError(
            f"The resume has {extracted.page_count} pages. Please keep it to {max_pages} pages or fewer."
        )
    if len(extracted.text.strip()) < MIN_TEXT_CHARS:
        raise ResumeValidationError(
            "We could not find enough text in this Word file. If your resume is a picture or uses text boxes "
            "only, please export it as a PDF and upload that."
        )


def extract_file(data: bytes) -> ExtractedPdf:
    """Read a PDF or a Word file, whichever this is."""
    return extract_docx(data) if file_kind(data) == "docx" else extract_pdf(data)


def extract_pdf(data: bytes) -> ExtractedPdf:
    """Step 3.3: read every line of text with its style and position."""
    lines: list[Line] = []
    font_usage: Counter[str] = Counter()  # font name -> number of characters
    size_usage: Counter[float] = Counter()  # font size -> number of characters
    image_count = 0
    page_width = 0.0
    multi_column_pages = 0

    with pymupdf.open(stream=data, filetype="pdf") as document:
        page_count = document.page_count
        for page_no, page in enumerate(document):
            page_width = page.rect.width
            image_count += len(page.get_images())
            page_lines: list[Line] = []

            # get_text("dict") returns blocks -> lines -> spans. Block type 0 is text.
            for block in page.get_text("dict")["blocks"]:
                if block.get("type") != 0:
                    continue
                for raw_line in block["lines"]:
                    spans = [s for s in raw_line["spans"] if s["text"].strip()]
                    if not spans:
                        continue
                    text = " ".join("".join(s["text"] for s in raw_line["spans"]).split())
                    bold_chars = sum(len(s["text"]) for s in spans if _is_bold(s))
                    total_chars = sum(len(s["text"]) for s in spans)
                    for s in spans:
                        font_usage[_font_family(s["font"])] += len(s["text"])
                        size_usage[round(s["size"], 1)] += len(s["text"])
                    x0, y0, x1, y1 = raw_line["bbox"]
                    page_lines.append(
                        Line(
                            text=text,
                            page=page_no,
                            size=round(max(s["size"] for s in spans), 1),
                            bold=bold_chars > total_chars / 2,
                            x0=x0,
                            x1=x1,
                            y0=y0,
                            y1=y1,
                        )
                    )

            split = _column_split(page_lines, page.rect.width)
            if split is not None:
                multi_column_pages += 1
                # Read the left column top to bottom, then the right one, as a person would.
                # Lines that start left of the gap belong to the left column (or span both,
                # like a name across the top of the page).
                left = [ln for ln in page_lines if ln.x0 < split - 2]
                right = [ln for ln in page_lines if ln.x0 >= split - 2]
                page_lines = _merge_same_row(left) + _merge_same_row(right)
            else:
                # In a single column, pieces at the same height belong to one line:
                # a "●" bullet and its text, or a heading and its right-aligned date.
                page_lines = _merge_same_row(page_lines)
            lines.extend(page_lines)

    return ExtractedPdf(
        lines=lines,
        page_count=page_count,
        page_width=page_width,
        fonts=[name for name, _ in font_usage.most_common()],
        image_count=image_count,
        multi_column=multi_column_pages > 0,
        body_font_size=size_usage.most_common(1)[0][0] if size_usage else 10.0,
    )


# Wider gaps than this (in points) between two pieces of one row are kept visible as a
# column gap, e.g. "Ericsson, Kolkata      05/25 - 06/25", so later steps can split them.
_COLUMN_GAP = 30
COLUMN_SEPARATOR = "   "


def _merge_same_row(lines: list[Line]) -> list[Line]:
    """Join pieces of text that sit side by side on the same row, left to right.

    Word and Google Docs often write a bullet glyph, or a date pushed to the right
    with a tab, as a separate piece. Without this, "●" would be a line on its own
    and the bullet point's text would not look like a bullet point.
    """
    rows: list[list[Line]] = []
    for line in sorted(lines, key=lambda ln: (round(ln.y0), ln.x0)):
        row = rows[-1] if rows else None
        # Same row when the vertical overlap is at least half of the smaller line's height.
        if row and _overlap(row[-1], line) >= 0.5 * min(row[-1].y1 - row[-1].y0, line.y1 - line.y0):
            row.append(line)
        else:
            rows.append([line])

    merged = []
    for row in rows:
        row.sort(key=lambda ln: ln.x0)
        text = row[0].text
        for left, right in zip(row, row[1:]):
            gap = right.x0 - left.x1
            text += (COLUMN_SEPARATOR if gap > _COLUMN_GAP else " ") + right.text
        # The row is bold if its main text is (a bullet glyph alone does not count).
        main = max(row, key=lambda ln: len(ln.text))
        merged.append(Line(
            text=text, page=row[0].page, size=max(ln.size for ln in row), bold=main.bold,
            x0=row[0].x0, x1=row[-1].x1, y0=min(ln.y0 for ln in row), y1=max(ln.y1 for ln in row),
        ))
    return merged


def _overlap(a: Line, b: Line) -> float:
    return min(a.y1, b.y1) - max(a.y0, b.y0)


def _is_bold(span: dict) -> bool:
    return bool(span["flags"] & _BOLD_FLAG) or "bold" in span["font"].lower()


def _font_family(font_name: str) -> str:
    """'ABCDEF+Calibri-BoldItalic' -> 'Calibri'. Bold and italic are the same family."""
    name = _SUBSET_PREFIX.sub("", font_name)
    family = re.split(r"[-,]", name)[0] or name
    # "TimesNewRomanPSMT" and "TimesNewRomanPS-BoldMT" are the same family.
    return re.sub(r"(PS)?MT$|PS$", "", family) or family


def _looks_multi_column(lines: list[Line], page_width: float) -> bool:
    return _column_split(lines, page_width) is not None


def _column_split(lines: list[Line], page_width: float) -> float | None:
    """Guess whether the page has two columns of text side by side; return where the right one starts.

    Idea: in a column layout, many lines start at the same left edge in the middle of
    the page (the second column) while, at the same height, other lines sit to their
    left (the first column). Bullet indents are too close to count, and short pieces
    such as a right-aligned date are ignored.
    """
    if len(lines) < 10:
        return None
    # Left edges, rounded to 10 points, that are shared by at least 4 lines.
    edges = Counter(round(line.x0, -1) for line in lines)
    starts = sorted(edge for edge, count in edges.items() if count >= 4)
    for left_edge in starts:
        for right_edge in starts:
            if right_edge - left_edge < page_width * 0.2:
                continue
            left = [ln for ln in lines if round(ln.x0, -1) == left_edge and ln.x1 <= right_edge]
            right = [ln for ln in lines if round(ln.x0, -1) == right_edge and len(ln.text) >= 15]
            side_by_side = sum(1 for r in right if any(lf.y0 < r.y1 and r.y0 < lf.y1 for lf in left))
            if side_by_side >= 4:
                # The right column starts at the smallest left edge of its lines.
                return min(ln.x0 for ln in right)
    return None


# --- Word (.docx) files ------------------------------------------------------------

# Word measures sizes in EMU (English Metric Units): 12,700 per point.
_EMU_PER_PT = 12700
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_LIST_STYLE = re.compile(r"list|bullet", re.IGNORECASE)
_BULLET_START = re.compile(r"^\s*(?:[•●▪◦‣∙·➢➤►▸\-*–]|\d{1,2}[.)])\s")
# Rough words per page, used when the file does not say how many pages it has.
_WORDS_PER_PAGE = 550


def extract_docx(data: bytes) -> ExtractedPdf:
    """Read a Word file into the same structure as a PDF.

    - Paragraphs become lines, with their font size and boldness (from the text itself or its style).
    - Paragraphs in a bulleted or numbered list get a "•" in front, so they look like bullet points.
    - Tab stops ("Infosys<tab>Jun 2024 - Present") become a wide gap, like a right-aligned date in a PDF.
    - A table row with short cells ("B.Tech | NSEC | 2027 | 8.5") becomes one line with gaps between cells.
      A table used for page layout (cells with many paragraphs, e.g. a sidebar) is read cell by cell.
    - The page header comes first, because many templates put the contact details there.
    """
    import docx  # imported here so PDF-only use does not need python-docx loaded
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = docx.Document(io.BytesIO(data))
    default_size = _docx_size(document.styles["Normal"]) or 11.0
    lines: list[Line] = []
    size_usage: Counter[float] = Counter()
    font_usage: Counter[str] = Counter()
    theme_font = _docx_theme_font(data)
    stats = {"layout_tables": 0, "text_boxes": 0}

    def add(text: str, size: float, bold: bool, indent: float) -> None:
        text = " ".join(part for part in text.replace("\t", COLUMN_SEPARATOR).split(" ")).strip()
        text = re.sub(r" {4,}", COLUMN_SEPARATOR, text)
        if not text.strip():
            return
        y0 = lines[-1].y1 + 2 if lines else 0.0
        lines.append(Line(text=text, page=0, size=size, bold=bold, x0=indent,
                          x1=indent + len(text) * size * 0.5, y0=y0, y1=y0 + size * 1.2))
        size_usage[size] += len(text)

    def paragraph_style(paragraph) -> tuple[float, bool]:
        """(font size, bold) of a paragraph: what most of its characters use."""
        style = paragraph.style
        style_size = _docx_size(style) or default_size
        style_bold = _docx_bold(style)
        is_heading = style is not None and style.name.lower().startswith(("heading", "title"))
        sizes: Counter[float] = Counter()
        bold_chars = total = 0
        for run in paragraph.runs:
            n = len(run.text.strip())
            if not n:
                continue
            size = run.font.size.pt if run.font.size else style_size
            sizes[round(size, 1)] += n
            bold = run.bold if run.bold is not None else style_bold
            bold_chars += n if bold else 0
            total += n
            font_usage[run.font.name or _docx_font(style) or theme_font] += n
        size = sizes.most_common(1)[0][0] if sizes else style_size
        bold = bold_chars > total / 2 if total else style_bold
        if is_heading:
            bold, size = True, max(size, default_size + 1)
        return size, bold

    def is_list_item(paragraph) -> bool:
        p_pr = paragraph._p.pPr
        if p_pr is not None and p_pr.numPr is not None:
            return True
        style = paragraph.style
        while style is not None:
            if _LIST_STYLE.search(style.name or ""):
                return True
            s_pr = style.element.pPr
            if s_pr is not None and s_pr.numPr is not None:
                return True
            style = style.base_style
        return False

    def read_paragraph(paragraph) -> None:
        text = paragraph.text
        size, bold = paragraph_style(paragraph)
        indent = paragraph.paragraph_format.left_indent
        x0 = indent / _EMU_PER_PT if indent else 0.0
        if is_list_item(paragraph) and text.strip() and not _BULLET_START.match(text):
            text, x0 = "• " + text.strip(), max(x0, 18.0)
        add(text, size, bold, x0)
        # Text boxes inside the paragraph (some templates put whole sections in them).
        for box in paragraph._p.iter(f"{_W}txbxContent"):
            stats["text_boxes"] += 1
            for inner in box.iter(f"{_W}p"):
                read_paragraph(Paragraph(inner, paragraph._parent))

    def read_table(table) -> None:
        for row in table.rows:
            cells, seen = [], set()
            for cell in row.cells:  # merged cells repeat; keep each once
                if id(cell._tc) not in seen:
                    seen.add(id(cell._tc))
                    cells.append(cell)
            paragraphs = [[p for p in cell.paragraphs if p.text.strip()] for cell in cells]
            if any(len(ps) > 2 for ps in paragraphs) or any(cell.tables for cell in cells):
                # A layout table: read each cell as its own column.
                stats["layout_tables"] += 1
                for cell in cells:
                    read_blocks(cell)
                continue
            texts = [" ".join(p.text.strip() for p in ps) for ps in paragraphs]
            texts = [t for t in texts if t]
            if not texts:
                continue
            styles = [paragraph_style(p) for ps in paragraphs for p in ps]
            size = max(s for s, _ in styles)
            bold = sum(1 for _, b in styles if b) > len(styles) / 2
            add(COLUMN_SEPARATOR.join(texts), size, bold, 0.0)

    def read_blocks(container) -> None:
        """Paragraphs and tables in document order."""
        element = container.element.body if container is document else container._element
        for child in element.iterchildren():
            if child.tag == f"{_W}p":
                read_paragraph(Paragraph(child, container))
            elif child.tag == f"{_W}tbl":
                read_table(Table(child, container))

    for section in document.sections[:1]:
        if not section.header.is_linked_to_previous or section is document.sections[0]:
            read_blocks(section.header)
    read_blocks(document)

    words = sum(len(line.text.split()) for line in lines)
    page_count = _docx_page_count(data) or max(1, -(-words // _WORDS_PER_PAGE))
    multi_column = stats["layout_tables"] > 0 or stats["text_boxes"] > 0 or _docx_has_columns(document)
    image_count = sum(1 for _ in document.element.body.iter(f"{_W}drawing"))
    return ExtractedPdf(
        lines=lines,
        page_count=page_count,
        page_width=595.0,
        fonts=[name for name, _ in font_usage.most_common() if name],
        image_count=image_count,
        multi_column=multi_column,
        body_font_size=size_usage.most_common(1)[0][0] if size_usage else default_size,
        stats={"format": "docx", **stats},
    )


def _docx_size(style) -> float | None:
    """A style's font size in points, following its parent styles."""
    while style is not None:
        if style.font is not None and style.font.size:
            return style.font.size.pt
        style = style.base_style
    return None


def _docx_bold(style) -> bool:
    while style is not None:
        if style.font is not None and style.font.bold is not None:
            return bool(style.font.bold)
        style = style.base_style
    return False


def _docx_font(style) -> str | None:
    while style is not None:
        if style.font is not None and style.font.name:
            return style.font.name
        style = style.base_style
    return None


def _docx_theme_font(data: bytes) -> str:
    """The document's default body font (Word's theme "minor" font, e.g. Calibri)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            theme = archive.read("word/theme/theme1.xml").decode("utf-8", "ignore")
    except (KeyError, zipfile.BadZipFile):
        return "Calibri"
    match = re.search(r"<a:minorFont>\s*<a:latin typeface=\"([^\"]+)\"", theme)
    return match.group(1) if match else "Calibri"


def _docx_page_count(data: bytes) -> int | None:
    """Pages as Word saved them in docProps/app.xml (missing in files made by other tools)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            app = archive.read("docProps/app.xml").decode("utf-8", "ignore")
    except (KeyError, zipfile.BadZipFile):
        return None
    match = re.search(r"<Pages>(\d+)</Pages>", app)
    return int(match.group(1)) if match and int(match.group(1)) > 0 else None


def _docx_has_columns(document) -> bool:
    """True if a page section is set to two or more newspaper-style columns."""
    for section in document.sections:
        cols = section._sectPr.find(f"{_W}cols")
        if cols is not None and int(cols.get(f"{_W}num", "1")) > 1:
            return True
    return False
