"""Steps 3.1 and 3.3: check that an upload is a usable PDF, then read its text and layout.

PyMuPDF gives us the text in small pieces called *spans*, each with its font,
size, boldness and position on the page. We join the spans of one visual line
into a `Line`, and keep the style details because they help find headings later.
"""

import re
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


def validate_upload(data: bytes, filename: str, content_type: str | None, max_bytes: int, max_pages: int) -> None:
    """Step 3.1: reject files we cannot or should not parse, with a clear reason."""
    if not filename.lower().endswith(".pdf") and content_type != "application/pdf":
        raise ResumeValidationError("Please upload your resume as a PDF file.")
    if len(data) == 0:
        raise ResumeValidationError("The file is empty.")
    if len(data) > max_bytes:
        raise ResumeValidationError(f"The file is too large. The limit is {max_bytes // (1024 * 1024)} MB.")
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

            if _looks_multi_column(page_lines, page.rect.width):
                multi_column_pages += 1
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


def _is_bold(span: dict) -> bool:
    return bool(span["flags"] & _BOLD_FLAG) or "bold" in span["font"].lower()


def _font_family(font_name: str) -> str:
    """'ABCDEF+Calibri-BoldItalic' -> 'Calibri'. Bold and italic are the same family."""
    name = _SUBSET_PREFIX.sub("", font_name)
    return re.split(r"[-,]", name)[0] or name


def _looks_multi_column(lines: list[Line], page_width: float) -> bool:
    """Guess whether the page has two columns of text side by side.

    Idea: in a column layout, many lines start at the same left edge in the middle of
    the page (the second column) while, at the same height, other lines sit to their
    left (the first column). Bullet indents are too close to count, and short pieces
    such as a right-aligned date are ignored.
    """
    if len(lines) < 10:
        return False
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
                return True
    return False
