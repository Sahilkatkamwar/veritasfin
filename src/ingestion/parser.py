"""PDF, HTML, and plain-text document extraction with page-level provenance."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from bs4 import BeautifulSoup
from pypdf import PdfReader


@dataclass
class PageText:
    page_number: int
    text: str


def _clean_text(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages(file_path: Path) -> list[PageText]:
    """Extract clean page-indexed text from PDF, HTML, or TXT/MD files."""
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(str(file_path))
        pages: list[PageText] = []
        for idx, page in enumerate(reader.pages, start=1):
            extracted = _clean_text(page.extract_text() or "")
            if extracted:
                pages.append(PageText(page_number=idx, text=extracted))
        return pages

    if suffix in {".html", ".htm"}:
        soup = BeautifulSoup(file_path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        raw = _clean_text(soup.get_text("\n"))
        return _paginate_plain_text(raw)

    raw = _clean_text(file_path.read_text(encoding="utf-8", errors="ignore"))
    return _paginate_plain_text(raw)


def _paginate_plain_text(text: str, chars_per_page: int = 3200) -> list[PageText]:
    if not text:
        return []
    lines = text.splitlines()
    pages: list[PageText] = []
    buf: list[str] = []
    buf_len = 0
    page_num = 1
    for line in lines:
        buf.append(line)
        buf_len += len(line) + 1
        if buf_len >= chars_per_page:
            pages.append(PageText(page_number=page_num, text="\n".join(buf).strip()))
            buf = []
            buf_len = 0
            page_num += 1
    if buf:
        pages.append(PageText(page_number=page_num, text="\n".join(buf).strip()))
    return pages
