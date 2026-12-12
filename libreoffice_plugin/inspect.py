"""Looking into a written document without a language model: how many slides, which have no text, whether a text
document has any text. The answers go with a handed-on file as `facts` and `problems`; the assistant asks the model
once more when a document still has problems before it says "done" (ai-serve-assistant: assistant/completion.py).
Found live 2026-12-11: a three-slide deck came out with text only on the title slide. Tests: tests/test_inspect.py."""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

_PPTX_SLIDE = re.compile(r"^ppt/slides/slide(\d+)\.xml$")
_A_TEXT = re.compile(rb"<a:t>([^<]*)</a:t>")
_ODF_PAGE = re.compile(rb"<draw:page\b.*?</draw:page>", re.S)
_ODF_TEXT = re.compile(rb"<text:(?:p|span|h)\b[^>]*>([^<]+)")
_W_TEXT = re.compile(rb"<w:t(?:\s[^>]*)?>([^<]+)</w:t>")


def _has_text(chunks: List[bytes]) -> bool:
    return any(c.strip() for c in chunks)


GERMAN = {"the document has no text": "das Dokument hat noch keinen Text"}


def german(problem: str) -> str:
    """A problem in German (the assistant shows the person's language)."""
    m = re.match(r"slides? ([\d, ]+) of (\d+) (?:has|have) no text yet", problem)
    if m:
        many = "," in m.group(1)
        return f"Folie{'n' if many else ''} {m.group(1)} von {m.group(2)} {'haben' if many else 'hat'} noch keinen Text"
    return GERMAN.get(problem, problem)


def inspect(path: Path) -> Tuple[Dict[str, Any], List[str]]:
    """(facts, problems) of a document; nothing for formats it doesn't look into or files it can't read."""
    suffix = path.suffix.lower()
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if suffix == ".pptx":
                slides = sorted((int(m.group(1)), n) for n in names if (m := _PPTX_SLIDE.match(n)))
                empty = [i for i, (_, n) in enumerate(slides, 1) if not _has_text(_A_TEXT.findall(z.read(n)))]
                return _slides(len(slides), empty)
            if suffix == ".odp":
                pages = _ODF_PAGE.findall(z.read("content.xml"))
                empty = [i for i, p in enumerate(pages, 1) if not _has_text(_ODF_TEXT.findall(p))]
                return _slides(len(pages), empty)
            if suffix == ".docx":
                has = _has_text(_W_TEXT.findall(z.read("word/document.xml")))
                return {"text": has}, ([] if has else ["the document has no text"])
            if suffix == ".odt":
                has = _has_text(_ODF_TEXT.findall(z.read("content.xml")))
                return {"text": has}, ([] if has else ["the document has no text"])
    except (zipfile.BadZipFile, KeyError, OSError):
        return {}, []
    return {}, []


def _slides(count: int, empty: List[int]) -> Tuple[Dict[str, Any], List[str]]:
    problems = []
    if empty:
        listed = ", ".join(str(i) for i in empty)
        problems.append(f"slide{'s' if len(empty) > 1 else ''} {listed} of {count} {'have' if len(empty) > 1 else 'has'} "
                        "no text yet")
    return {"slides": count, "slides_without_text": empty}, problems
