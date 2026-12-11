"""Which of Nelson's tools pass and how their paths stay inside the working folder (libreoffice_plugin/tools.py).
Security-relevant: paths come from a model that may have read a document telling it what to ask for."""
import os

import pytest

from libreoffice_plugin.policy import Refused
from libreoffice_plugin.tools import T, rewrite, shape

UP = [{"name": n, "description": f"Nelson's {n}", "inputSchema": {"type": "object", "properties": {
        "path": {"type": "string", "description": "e.g. C:/Users/me/report.odt"},
        "_document": {"type": "string", "description": "id:, path: or title:"}}}}
      for n in ("doc_create", "doc_print", "text_read", "image_insert", "doc_recent")]


@pytest.fixture
def work(tmp_path):
    w = tmp_path / "home" / "me" / "Office"
    (w / "Briefe").mkdir(parents=True)
    (w / "Briefe" / "alt.odt").write_bytes(b"x")
    (w / "karte.png").write_bytes(b"\x89PNG")
    (tmp_path / "home" / "me" / "secret.odt").write_bytes(b"x")
    return w.resolve()


def test_only_allowed_tools_pass_renamed_with_our_descriptions():
    tools = {t["name"]: t for t in shape(UP)}
    assert set(tools) == {"office_create", "office_read_text", "office_insert_image"}
    create = tools["office_create"]
    assert create["description"] == T["office_create"][2] and "C:/" not in str(create)
    assert create["inputSchema"]["properties"]["_document"]["description"].startswith("optional: another open document")
    assert create["risk"] == "write" and tools["office_read_text"]["risk"] == "read"


def test_paths_become_absolute_inside_the_working_folder(work):
    name, args = rewrite("office_create", {"doc_type": "writer", "path": "Briefe/neu.odt"}, work)
    assert name == "doc_create" and args["path"] == str(work / "Briefe" / "neu.odt")
    name, args = rewrite("office_open", {"file_path": "Briefe/alt.odt"}, work)
    assert name == "doc_open" and args["file_path"] == str(work / "Briefe" / "alt.odt")
    assert rewrite("office_insert_image", {"image_path": "karte.png"}, work)[1]["image_path"] == str(work / "karte.png")
    assert rewrite("office_save", {}, work) == ("doc_save", {})                 # in place, no path


@pytest.mark.parametrize("name,args", [
    ("office_create", {"path": "/etc/passwd.odt"}),
    ("office_create", {"path": "../secret.odt"}),
    ("office_create", {"path": "Briefe/neu.exe"}),
    ("office_create", {"path": "Fehlt/neu.odt"}),
    ("office_create", {"path": ".versteckt.odt"}),
    ("office_open", {"file_path": "../secret.odt"}),
    ("office_open", {"file_path": "Briefe/fehlt.odt"}),
    ("office_insert_image", {"image_path": "http://127.0.0.1:8030/api/status"}),
    ("office_insert_image", {"image_path": "file:///etc/passwd"}),
    ("office_insert_image", {"image_path": "Briefe/alt.odt"}),
    ("office_export_pdf", {"path": "Briefe/x.odt"}),
    ("office_read_text", {"_document": "path:/home/me/secret.odt"}),
    ("doc_print", {}),
])
def test_escapes_addresses_and_other_documents_are_refused(work, name, args):
    with pytest.raises(Refused):
        rewrite(name, args, work)


def test_a_link_inside_the_working_folder_pointing_out_is_refused(work):
    os.symlink(work.parent / "secret.odt", work / "Briefe" / "link.odt")
    with pytest.raises(Refused):
        rewrite("office_open", {"file_path": "Briefe/link.odt"}, work)
    with pytest.raises(Refused):
        rewrite("office_save_as", {"target_path": "Briefe/link.odt"}, work)


def test_an_open_documents_id_is_fine(work):
    assert rewrite("office_read_text", {"_document": "id:abc123"}, work) == ("text_read", {"_document": "id:abc123"})
