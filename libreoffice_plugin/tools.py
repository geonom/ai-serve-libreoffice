"""Which of Nelson's tools agents get, under which name, with which description -- and how their paths are kept inside
the working folder. Pure. Tests: tests/test_tools.py.

Nelson offers ~100-140 tools (about 19,000 tokens with a Writer document open, measured 2026-12-11); a long list
confuses a model, and some reach further than they should: a picture "path" may be a URL Nelson downloads (this
machine, the home network), `_document: "path:..."` names any file on disk, printing reaches a printer. So only the
tools below pass, each named office_* (ai-serve's tool hub has one namespace for every plugin) with a short
description of our own -- Nelson's descriptions mention tools that don't pass and Windows example paths. Every path is
relative to the working folder and checked by libreoffice_plugin/policy.py; `_document` only as "id:<doc id>"."""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Dict, List, Tuple

from libreoffice_plugin.policy import Refused, resolve, resolve_new

READ, WRITE = "read", "write"
DOCS = (".odt", ".docx", ".ods", ".xlsx", ".odp", ".pptx")
PICTURES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")
OPEN = DOCS + (".doc", ".xls", ".ppt", ".rtf", ".csv", ".txt")

# Measured 2026-12-11: doc_create's content with blank lines stays one paragraph (index 0) -- the description says so.
# our name -> (Nelson's name, risk, description, {argument: kind}); kinds: "existing" (a file that is there), or a
# tuple of extensions for a file to be written
T: Dict[str, Tuple[str, str, str, Dict[str, Any]]] = {
    "office_create": ("doc_create", WRITE,
        "Creates a new document in the working folder: doc_type writer (text), calc (spreadsheet) or impress "
        "(slides), saved at path (e.g. 'Briefe/Einladung.docx'; for Word, Excel or PowerPoint use .docx .xlsx .pptx, "
        "else .odt .ods .odp). A new impress document already has one slide. For writer, content "
        "is a first text: it becomes ONE paragraph (line breaks stay); add headings and further paragraphs with "
        "office_add_text. It becomes the active document; the saved file is handed on with the answer.",
        {"path": DOCS}),
    "office_open": ("doc_open", READ,
        "Opens a document from the working folder (file_path like 'Berichte/Q3.docx') and makes it the active one.",
        {"file_path": "existing"}),
    "office_info": ("doc_info", READ, "Says which document is active: its type, name and size.", {}),
    "office_read_text": ("text_read", READ,
        "Reads the active text document's paragraphs (with their numbers, for office_add_text).", {}),
    "office_add_text": ("text_insert", WRITE,
        "Adds a paragraph to the active text document, before or after a paragraph number (or replacing it), "
        "optionally with a style such as 'Heading 1'.", {}),
    "office_replace_text": ("text_replace", WRITE, "Replaces text in the active text document (search -> replace).", {}),
    "office_add_table": ("table_create", WRITE, "Adds a table (rows x cols) to the active text document.", {}),
    "office_table_row": ("table_write_row", WRITE, "Fills one row of a table in the active text document.", {}),
    "office_comment": ("comment_add", WRITE, "Adds a comment to the active document, at some text.", {}),
    "office_sheet_overview": ("calc_sheet_overview", READ,
        "Shows the active spreadsheet's sheets and which cells hold data.", {}),
    "office_read_cells": ("calc_read_range", READ, "Reads cells of the active spreadsheet, e.g. 'A1:D10'.", {}),
    "office_write_cells": ("calc_write_range", WRITE,
        "Writes values into the active spreadsheet, row by row from a start cell.", {}),
    "office_formula": ("calc_write_formula", WRITE, "Writes a formula (or values) into cells of the active spreadsheet.", {}),
    "office_chart": ("calc_chart", WRITE, "Adds or changes a chart in the active spreadsheet.", {}),
    "office_slides": ("draw_page_list", READ, "Lists the slides of the active presentation.", {}),
    "office_add_slide": ("draw_slide_add", WRITE,
        "Adds a slide to the active presentation at position index (0-based: a new presentation already has slide 0, "
        "so the next ones are index 1, 2, ...). Always give index.", {}),
    "office_slide_text": ("draw_placeholder_set", WRITE,
        "Sets the text of a slide's title or body placeholder in the active presentation.", {}),
    "office_read_slide": ("draw_slide_read", READ, "Reads the texts on one slide of the active presentation.", {}),
    "office_insert_image": ("image_insert", WRITE,
        "Inserts a picture from the working folder (image_path like 'Bilder/karte.png') into the active document.",
        {"image_path": "existing_picture"}),
    "office_save": ("doc_save", WRITE, "Saves the active document and hands the saved file on with the answer. Call "
        "it when you are done changing a document -- only then does the person get the new version.",
        {"path": DOCS}),
    "office_save_as": ("doc_save_as", WRITE,
        "Saves the active document under another name in the working folder (target_path like 'Kopie.docx'); it "
        "then lives there, and the file is handed on with the answer.", {"target_path": DOCS}),
    "office_export_pdf": ("doc_export_pdf", WRITE,
        "Exports the active document as a PDF into the working folder (path like 'Einladung.pdf'); the PDF is handed "
        "on with the answer (the assistant keeps it in the project).", {"path": (".pdf",)}),
    "office_close": ("doc_close", READ, "Closes the active document (save it first).", {}),
}
NELSON = {v[0]: k for k, v in T.items()}
PATH_HINT = "a path inside the working folder, like 'Briefe/Einladung.odt' (no absolute paths)"


def shape(upstream: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Nelson's tools/list -> ours: only the allowed ones, renamed, our descriptions, path fields explained,
    `_document` only as an open document's id."""
    out = []
    for t in upstream:
        ours = NELSON.get(t.get("name")) if isinstance(t, dict) else None
        if ours is None:
            continue
        _, risk, desc, paths = T[ours]
        schema = copy.deepcopy(t.get("inputSchema") or {"type": "object"})
        props = schema.get("properties") or {}
        for arg in paths:
            if arg in props:
                props[arg]["description"] = PATH_HINT if arg != "image_path" else \
                    "a picture in the working folder, like 'Bilder/karte.png' (no addresses from the internet)"
        if "_document" in props:
            props["_document"] = {"type": "string",
                                  "description": "optional: another open document as 'id:<doc_id>' (office_info)"}
        out.append({"name": ours, "title": ours.replace("office_", "").replace("_", " ").capitalize(),
                    "description": desc, "inputSchema": schema, "risk": risk})
    return out


def rewrite(name: str, args: Dict[str, Any], folder: Path) -> Tuple[str, Dict[str, Any]]:
    """Our tool call -> Nelson's: its name, paths made absolute inside the working folder; Refused otherwise."""
    if name not in T:
        raise Refused(f"unknown tool {name!r}")
    nelson, _, _, paths = T[name]
    out = dict(args)
    doc = out.get("_document")
    if doc is not None and (not isinstance(doc, str) or not doc.startswith("id:") or len(doc) > 80):
        raise Refused("_document: only 'id:<doc_id>' of an open document")
    for arg, kind in paths.items():
        if arg not in out or out[arg] in (None, ""):
            continue
        v = out[arg]
        if not isinstance(v, str):
            raise Refused(f"{arg}: {PATH_HINT}")
        if "://" in v or v.lower().startswith(("http", "ftp", "file:", "data:")):
            raise Refused(f"{arg}: only files in the working folder, no addresses")
        if kind == "existing":
            real = resolve(folder, v)
            if not real.is_file() or not real.name.lower().endswith(OPEN):
                raise Refused(f"{arg}: no such document in the working folder")
        elif kind == "existing_picture":
            real = resolve(folder, v)
            if not real.is_file() or not real.name.lower().endswith(PICTURES):
                raise Refused(f"{arg}: no such picture in the working folder ({', '.join(PICTURES)})")
        else:
            real = resolve_new(folder, v, kind)
        out[arg] = str(real)
    return nelson, out
