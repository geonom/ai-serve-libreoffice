# ai-serve-libreoffice

Writing and editing documents, spreadsheets and slides with [LibreOffice](https://www.libreoffice.org), as tools for
[ai-serve](https://github.com/geonom/ai-serve)'s agents -- the assistant
([ai-serve-assistant](https://github.com/geonom/ai-serve-assistant)) and anything else using ai-serve's tool hub.
AGPL-3.0, alpha. Linux for now.

It runs LibreOffice headless with the [Nelson](https://github.com/quazardous/nelson-mcp) extension (MPL-2.0), in a
profile of its own, and passes on a small part of Nelson's tools.

## Install

In the ai-serve dashboard: *Apps & Services → Plugins → LibreOffice → Install*, then *Run setup*. Or in your ai-serve
folder:

```bash
./ai-serve plugin add https://github.com/geonom/ai-serve-libreoffice
```

Setup downloads LibreOffice 26.8.0.3 (The Document Foundation's build, about 220 MB, unpacked into `vendor/` here --
not installed; your own LibreOffice stays as it is) and Nelson 0.15.2, both checked against their sha256, puts Nelson
into a LibreOffice profile of its own (`profile/`) listening on `127.0.0.1` with a random token, and installs FastAPI
into `.venv`. Nelson needs a newer LibreOffice than some distributions ship (with Ubuntu's 24.2 it crashed on start,
2026-12-11), hence its own copy.

Then switch the tools on under *Access & API → Tools for agents*. In its card, *Settings*: the working folder (empty:
`documents/` here) and whether agents may create and change documents at all.

## Tools

`office_create` (a new text, spreadsheet or slides document, optionally with a first text), `office_open`,
`office_info`, `office_read_text`, `office_add_text`, `office_replace_text`, `office_add_table`, `office_table_row`,
`office_comment`, `office_sheet_overview`, `office_read_cells`, `office_write_cells`, `office_formula`,
`office_chart`, `office_slides`, `office_add_slide` (with a title and text layout), `office_delete_slide`,
`office_slide_text`, `office_read_slide`,
`office_insert_image`, `office_save`, `office_save_as`, `office_export_pdf`, `office_close`, plus `office_files`
(what is in the working folder) and `office_take` (hand on a document, PDF or picture).

A file a tool writes (create, save with a path, save as, PDF export) is handed on with its answer: the assistant keeps
it in the project -- Word, Excel, PowerPoint and OpenDocument files as well as PDFs.

## What agents can't reach

- Every path is inside the working folder: no absolute paths, no `..`, no hidden files, and a link pointing out of
  the folder is refused. A working folder can't be a system folder, the whole home folder or a hidden folder.
- Pictures only from the working folder -- never an address Nelson would download (this computer, the home network).
- Other documents only by the id of one already open, never by a path.
- Nelson's other tools (printing, launching programs, tunnels, AI image services and the rest) don't pass.
- The settings change only from this computer (ai-serve's dashboard), never from another web page.

A working folder of your own counts as your data: ai-serve then shows these tools under *Your data* and doesn't offer
them to agents through MCP unless you allow it.

## State

Tested: which tools pass and how their paths are kept inside the working folder, the settings, the hand-over, the
check of written documents, and the answers against ai-serve's own checks (`pytest`, with a stand-in for LibreOffice;
also in CI on Linux and macOS).

Live on Linux, 2026-12-11: setup, then create, read, save, export to PDF and hand on through the plugin. Through the
assistant, "a small PowerPoint deck about owls, three slides": the plugin's own check of the saved file (slides
without text) found two faults of the plugin that no model noticed -- slide texts without a slide number all landed
on slide 1, and new slides had no title or text field -- both fixed. Afterwards Qwen4-35B-A3B (through Strata)
produced the three slides with title, text and facts (plus an empty extra slide); Gemma 4 12B filled only the title,
and the assistant named that under its answer. Not on a Mac.
