"""Turn one document into plain text lines. Runs in its own process and never opens links.

Reads the file from standard input and writes JSON to standard output.
"""

import io
import json
import re
import sys
import zipfile
from collections.abc import Iterator
from dataclasses import asdict, dataclass

MAX_PAGES = 60
MAX_PARTS = 2000
MAX_UNPACKED_BYTES = 50_000_000
MAX_CHARACTERS = 1_000_000
FULL_LINE = 60  # a line this long has probably wrapped

MARKER = re.compile(r"^\s*(?:[\u2022\u25cf\u25aa\u25e6\u2023\u00b7*\u2013\u2014-]|\d{1,2}[.)])\s+")
# Characters that could change what Terminal shows, apart from tab and line breaks.
_CONTROL = re.compile(
    r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb]"
)


class Refused(Exception):
    """The file cannot be imported. The message is safe to show."""


@dataclass(frozen=True)
class Extracted:
    quote: str
    location: str
    item: bool


def is_clean(text: str) -> bool:
    return not _CONTROL.search(text)


def clean(text: str) -> str:
    return _CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n")).strip()


def _continues(block: list[str], line: str) -> bool:
    """Text can wrap onto the next line. Keep it whole, so a qualifier is not lost."""
    if MARKER.match(line):
        return False
    full = len(block[-1]) >= FULL_LINE
    if MARKER.match(block[0]):
        return not line[0].isupper() or (full and block[-1][-1] not in ".:;!?")
    return full and line[0].islower()


def _text_lines(text: str, prefix: str = "") -> Iterator[Extracted]:
    block: list[str] = []
    start = 0

    def finished() -> Extracted:
        end = start + len(block) - 1
        place = f"line {start}" if end == start else f"lines {start}-{end}"
        return Extracted("\n".join(block), prefix + place, bool(MARKER.match(block[0])))

    for number, raw in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        line = clean(raw)
        if block and line and _continues(block, line):
            block = [*block, line]
            continue
        if block:
            yield finished()
        block, start = ([line], number) if line else ([], 0)
    if block:
        yield finished()


def _pdf_lines(content: bytes) -> Iterator[Extracted]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    if reader.is_encrypted:
        raise Refused("it is protected by a password")
    if len(reader.pages) > MAX_PAGES:
        raise Refused(f"it has more than {MAX_PAGES} pages")
    for number, page in enumerate(reader.pages, 1):
        yield from _text_lines(page.extract_text(), f"page {number}, ")


def _check_archive(content: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        parts = archive.infolist()
        if len(parts) > MAX_PARTS or sum(part.file_size for part in parts) > MAX_UNPACKED_BYTES:
            raise Refused("it is too large when unpacked")


def _word_lines(content: bytes) -> Iterator[Extracted]:
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    _check_archive(content)
    document = docx.Document(io.BytesIO(content))

    def line(paragraph: Paragraph, place: str) -> Iterator[Extracted]:
        if text := clean(paragraph.text):
            style = paragraph.style.name if paragraph.style else ""
            numbered = bool(paragraph._p.xpath("./w:pPr/w:numPr"))
            listed = numbered or (style or "").startswith("List")
            yield Extracted(text, place, listed or bool(MARKER.match(text)))

    paragraphs = tables = 0
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            tables += 1
            seen: set[object] = set()  # a merged cell is listed once for each column it covers
            for row_number, row in enumerate(block.rows, 1):
                for cell_number, cell in enumerate(row.cells, 1):
                    if cell._tc in seen:
                        continue
                    seen.add(cell._tc)
                    place = f"table {tables}, row {row_number}, cell {cell_number}"
                    for paragraph in cell.paragraphs:
                        yield from line(paragraph, place)
        else:
            paragraphs += 1
            yield from line(block, f"paragraph {paragraphs}")
    boxes = document.element.body.xpath(
        ".//w:txbxContent[not(ancestor::*[local-name()='Fallback'])]"
    )
    for number, box in enumerate(boxes, 1):
        for element in box.xpath(".//w:p"):
            yield from line(Paragraph(element, document._body), f"text box {number}")


def _plain_lines(content: bytes) -> Iterator[Extracted]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Refused("it is not plain text saved as UTF-8") from None
    if "\x00" in text:
        raise Refused("it is not plain text")
    return _text_lines(text)


READERS = {".pdf": _pdf_lines, ".docx": _word_lines, ".txt": _plain_lines, ".md": _plain_lines}


def extract(content: bytes, suffix: str) -> list[Extracted]:
    lines: list[Extracted] = []
    characters = 0
    for line in READERS[suffix](content):
        characters += len(line.quote)
        if characters > MAX_CHARACTERS:
            raise Refused("it has too much text")
        lines.append(line)
    if not lines:
        raise Refused("it has no selectable text. It may be a scan")
    return lines


def main() -> int:
    try:
        lines = extract(sys.stdin.buffer.read(), sys.argv[1])
    except Refused as error:
        reply: dict[str, object] = {"refused": str(error)}
    except Exception:  # any failure inside a file reader means that the file is unusable
        reply = {"refused": "it is damaged or uses an unsupported format"}
    else:
        reply = {"lines": [asdict(line) for line in lines]}
    sys.stdout.write(json.dumps(reply))
    return 0


if __name__ == "__main__":
    sys.exit(main())
