"""Structure-aware chunker for financial reports, RBI circulars, and SEBI disclosures."""

from __future__ import annotations

import re
from src.config import settings
from src.ingestion.parser import PageText
from src.models import ChunkRecord, DocumentRecord

HEADING_PATTERNS = [
    re.compile(r"^(?:CHAPTER|SECTION|ANNEXURE|ANNEX|PART|SCHEDULE)\s+[IVXLC0-9A-Z]+.*$", re.I),
    re.compile(r"^(?:\d{1,2}\.)+\s+[A-Z][^\n]{4,90}$"),
    re.compile(r"^[IVXLC]+\.\s+[A-Z][^\n]{4,90}$"),
    re.compile(r"^[A-Z][A-Z0-9\s,\-&/()]{6,75}$"),
]

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[])")


def _looks_like_heading(line: str) -> bool:
    stripped = line.strip()
    if len(stripped) < 4 or len(stripped) > 100:
        return False
    if stripped.endswith(".") and not re.match(r"^\d+\.", stripped):
        return False
    return any(p.match(stripped) for p in HEADING_PATTERNS)


def _split_oversized_unit(text: str, max_chars: int) -> list[str]:
    sentences = SENTENCE_SPLIT.split(text)
    if len(sentences) <= 1:
        # Hard wrap on whitespace if no sentence boundary
        words = text.split()
        out, cur, cur_len = [], [], 0
        for w in words:
            if cur_len + len(w) + 1 > max_chars and cur:
                out.append(" ".join(cur))
                cur, cur_len = [w], len(w)
            else:
                cur.append(w)
                cur_len += len(w) + 1
        if cur:
            out.append(" ".join(cur))
        return out

    out, cur, cur_len = [], [], 0
    for s in sentences:
        if cur_len + len(s) + 1 > max_chars and cur:
            out.append(" ".join(cur))
            cur, cur_len = [s], len(s)
        else:
            cur.append(s)
            cur_len += len(s) + 1
    if cur:
        out.append(" ".join(cur))
    return out


def chunk_document(doc: DocumentRecord, pages: list[PageText]) -> list[ChunkRecord]:
    """Segment a parsed document into overlapping, section-tagged financial chunks."""
    max_chars = settings.chunk_size_chars
    overlap = settings.chunk_overlap_chars
    min_chars = settings.min_chunk_chars

    current_heading = "Overview"
    units: list[tuple[int, str, str]] = []  # (page_number, heading, paragraph)

    for page in pages:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n|\n(?=\d+\.\s)", page.text) if p.strip()]
        # Fallback if single block of lines with no blank lines (common in HTML extraction)
        if len(paragraphs) == 1 and len(paragraphs[0]) > max_chars:
            lines = [ln.strip() for ln in page.text.splitlines() if ln.strip()]
            rebuilt: list[str] = []
            acc: list[str] = []
            for ln in lines:
                if _looks_like_heading(ln):
                    if acc:
                        rebuilt.append(" ".join(acc))
                        acc = []
                    rebuilt.append(ln)
                else:
                    acc.append(ln)
                    if sum(len(x) for x in acc) > 420:
                        rebuilt.append(" ".join(acc))
                        acc = []
            if acc:
                rebuilt.append(" ".join(acc))
            paragraphs = rebuilt

        for para in paragraphs:
            lines = para.splitlines()
            first_line = lines[0].strip()
            if _looks_like_heading(first_line):
                current_heading = first_line
                rest = "\n".join(lines[1:]).strip()
                if not rest:
                    continue
                para = rest
            if len(para) > max_chars:
                for sub in _split_oversized_unit(para, max_chars):
                    units.append((page.page_number, current_heading, sub))
            else:
                units.append((page.page_number, current_heading, para))

    chunks: list[ChunkRecord] = []
    buf_texts: list[str] = []
    buf_page = 1
    buf_heading = "Overview"
    buf_len = 0

    def flush(force: bool = False) -> None:
        nonlocal buf_texts, buf_len
        if not buf_texts:
            return
        combined = "\n".join(buf_texts).strip()
        if len(combined) < min_chars and not force:
            return
        idx = len(chunks)
        chunks.append(
            ChunkRecord(
                chunk_id=f"{doc.doc_id}::c{idx:04d}",
                doc_id=doc.doc_id,
                doc_title=doc.title,
                issuer=doc.issuer,
                doc_type=doc.doc_type,
                circular_number=doc.circular_number,
                published_date=doc.published_date,
                chunk_index=idx,
                page_number=buf_page,
                section_heading=buf_heading,
                content=combined,
                token_count=len(combined.split()),
                source_url=doc.source_url,
            )
        )
        # Keep trailing overlap text for cross-boundary continuity
        if overlap > 0 and len(combined) > overlap:
            tail = combined[-overlap:]
            space_idx = tail.find(" ")
            tail = tail[space_idx + 1 :] if space_idx != -1 else tail
            buf_texts = [tail] if tail.strip() else []
            buf_len = len(tail)
        else:
            buf_texts = []
            buf_len = 0

    for page_num, heading, para in units:
        if not buf_texts:
            buf_page = page_num
            buf_heading = heading
        if buf_len + len(para) + 1 > max_chars and buf_len >= min_chars:
            flush(force=True)
            buf_page = page_num
            buf_heading = heading
        buf_texts.append(para)
        buf_len += len(para) + 1

    flush(force=True)
    return chunks
