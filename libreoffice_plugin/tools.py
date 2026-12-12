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
import re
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
        "so the next ones are index 1, 2, ...), with a title and a text field (layout 'text'; 'title' for a title "
        "slide, 'title_only', 'two_column_text', 'blank'). Then fill it with office_slide_text (role title / body, "
        "same index as page_index).", {}),
    "office_delete_slide": ("draw_slide_delete", WRITE,
        "Removes slide index (0-based) from the active presentation -- e.g. an empty extra slide.", {}),
    "office_slide_text": ("draw_placeholder_set", WRITE,
        "Sets the text of a slide's title or body (role) on slide page_index of the active presentation (0 = first "
        "slide). Always give page_index -- without it every text lands on the first slide.", {}),
    "office_read_slide": ("draw_slide_read", READ,
        "Reads the texts on slide page_index of the active presentation (0 = first slide).", {}),
    "office_insert_image": ("image_insert", WRITE,
        "Inserts a picture from the working folder (image_path like 'Bilder/karte.png') into the active document.",
        {"image_path": "existing_picture"}),
    "office_save": ("doc_save", WRITE, "Saves the active document and hands the saved file on with the answer. Call "
        "it when you are done changing a document -- only then does the person get the new version. It saves where "
        "the document is (another name: office_save_as).", {}),
    "office_save_as": ("doc_save_as", WRITE,
        "Saves the active document under another name in the working folder (target_path like 'Kopie.docx'); it "
        "then lives there, and the file is handed on with the answer.", {"target_path": DOCS}),
    "office_export_pdf": ("doc_export_pdf", WRITE,
        "Exports the active document as a PDF into the working folder (path like 'Einladung.pdf'); the PDF is handed "
        "on with the answer (the assistant keeps it in the project).", {"path": (".pdf",)}),
    "office_close": ("doc_close", READ, "Closes the active document (save it first).", {}),
}
NELSON = {v[0]: k for k, v in T.items()}
# found live 2026-12-11: without page_index Nelson writes to the "active" slide, which stays the first one headless --
# all texts of a deck landed on slide 1, each over the last; the plugin's own check of the file showed it
# found in the assistant's evals 2026-12-12: office_create without a path made a document that was never a file -- the
# PDF was exported, the .docx the person asked for didn't exist
PATH_NEEDS = {"office_create": "path"}
NEEDS = {"office_slide_text": ("page_index",), "office_read_slide": ("page_index",), "office_add_slide": ("index",),
         "office_delete_slide": ("index",)}
# found live 2026-12-11: a slide Nelson adds has no placeholders ("available": []), so no text could be set on it --
# the plugin gives it a layout right after adding it (draw_layout_set), 'text' (title + text field) unless asked
LAYOUTS = ("text", "title", "title_only", "two_column_text", "blank")
PATH_HINT = "a path inside the working folder, like 'Briefe/Einladung.odt' (no absolute paths)"


def _there_are(folder: Path) -> str:
    """The documents at the top of the working folder, for a refusal the model can recover from."""
    try:
        names = sorted(p.name for p in folder.iterdir()
                       if p.is_file() and not p.name.startswith(".") and p.name.lower().endswith(OPEN))
    except OSError:
        return ""
    if not names:
        return " (it holds no documents yet)"
    return " -- there are: " + ", ".join(names[:12]) + (" ..." if len(names) > 12 else "")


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
        if ours == "office_save":
            props.pop("path", None)          # in place; another name: office_save_as
        for arg in NEEDS.get(ours, ()):
            schema["required"] = sorted(set(schema.get("required") or []) | {arg})
        if ours in PATH_NEEDS and PATH_NEEDS[ours] in props:
            schema["required"] = sorted(set(schema.get("required") or []) | {PATH_NEEDS[ours]})
        if ours == "office_add_slide":
            props["layout"] = {"type": "string", "enum": list(LAYOUTS),
                               "description": "text (default: a title and a text field), title, title_only, "
                                              "two_column_text or blank"}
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
    for arg in NEEDS.get(name, ()):
        if not isinstance(out.get(arg), int) or isinstance(out.get(arg), bool) or out[arg] < 0:
            raise Refused(f"{arg}: required, the slide's number (0 = first slide)")
    need = PATH_NEEDS.get(name)
    if need and not (isinstance(out.get(need), str) and out[need].strip()):
        raise Refused(f"{need}: required -- the file to save it as in the working folder, e.g. 'Einladung.docx' "
                      "(.docx .xlsx .pptx for Word, Excel, PowerPoint; else .odt .ods .odp)")
    doc = out.get("_document")
    if isinstance(doc, str) and re.fullmatch(r"[0-9a-f]{32}", doc):
        # found in the assistant's evals 2026-12-12: Gemma 4 E4B passed the id office_create's answer showed -- the
        # project's file_id (the assistant never sees LibreOffice's doc_id), so it means the document just made: the
        # active one. Read as "id:<it>" it ended in document_not_found (office_letter 1/10).
        del out["_document"]
        doc = None
    if doc is not None and (not isinstance(doc, str) or not doc.startswith("id:") or len(doc) > 80):
        # found in the assistant's evals 2026-12-11: a small model (Gemma 4 E4B) put the file name here and got stuck
        # on the bare refusal -- the message now says what to do instead
        raise Refused("_document: leave it out -- every tool works on the active document (the one created or "
                      "opened last); only for another open document 'id:<doc_id>' from office_info")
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
                raise Refused(f"{arg}: no such document in the working folder{_there_are(folder)}")
        elif kind == "existing_picture":
            real = resolve(folder, v)
            if not real.is_file() or not real.name.lower().endswith(PICTURES):
                raise Refused(f"{arg}: no such picture in the working folder ({', '.join(PICTURES)})")
        else:
            real = resolve_new(folder, v, kind)
            if name == "office_create" and real.exists():
                # never over a file that is there (found live 2026-12-11 with a deck made twice under one name)
                raise Refused(f"{v} exists already -- open it with office_open, or pick another name")
        out[arg] = str(real)
    if name == "office_save":
        out.pop("path", None)            # saving is in place; another name is office_save_as
    if name == "office_add_slide":
        layout = out.pop("layout", None) or "text"
        if layout not in LAYOUTS:
            raise Refused(f"layout: one of {', '.join(LAYOUTS)}")
        out["_layout"] = layout          # the app sets it right after adding the slide (not passed to Nelson)
    return nelson, out
