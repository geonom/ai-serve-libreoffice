"""The plugin's HTTP side with a stand-in for LibreOffice/Nelson: renamed tools, paths made absolute, file
hand-over, settings in ai-serve's format."""
import pytest
from fastapi.testclient import TestClient

from libreoffice_plugin import app as A


class FakeOffice:
    def __init__(self):
        self.calls = []

    def running(self):
        return True

    def stop(self):
        pass

    async def call(self, name, arguments):
        self.calls.append((name, arguments))
        url = arguments.get("path") or arguments.get("file_path") or ""
        return {"content": [{"type": "text", "text": f'{{"status": "ok", "file_url": "file://{url}"}}'}], "isError": False}


@pytest.fixture
def office(tmp_path, monkeypatch):
    fake = FakeOffice()
    work = tmp_path / "home" / "me" / "Office"
    work.mkdir(parents=True)
    (work / "Einladung.pdf").write_bytes(b"%PDF-1.7 x")
    monkeypatch.setattr(A, "OFFICE", fake)
    monkeypatch.setattr(A, "SETTINGS", tmp_path / "settings.json")
    monkeypatch.setattr(A, "DEFAULT_FOLDER", work)
    monkeypatch.setattr(A, "PORT", 8105)
    monkeypatch.setattr(A, "HOME", tmp_path / "home" / "me")
    return fake, work.resolve()


def _client(peer="127.0.0.1"):
    return TestClient(A.app, client=(peer, 50000), base_url="http://127.0.0.1:8105")


def _call(name, args, c=None):
    return (c or _client()).post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                "params": {"name": name, "arguments": args}}).json()["result"]


def test_the_list_is_ours_and_complete_without_starting_libreoffice(office):
    tools = _client().post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]
    names = [t["name"] for t in tools]
    assert len(names) == 26 and all(n.startswith("office_") for n in names) and office[0].calls == []
    assert not any(t.get("personal") for t in tools)          # its own documents folder: not the owner's data


def test_a_call_gets_an_absolute_path_and_answers_a_relative_one(office):
    fake, work = office
    out = _call("office_create", {"doc_type": "writer", "path": "Brief.odt", "content": "Hallo"})
    assert fake.calls == [("doc_create", {"doc_type": "writer", "path": str(work / "Brief.odt"), "content": "Hallo"})]
    assert out["isError"] is False and str(work) not in out["content"][0]["text"] and "Brief.odt" in out["content"][0]["text"]
    assert _call("office_open", {"file_path": "../../etc/passwd"})["isError"] is True and len(fake.calls) == 1


def test_a_pdf_is_handed_on_and_files_are_listed(office):
    c = _client()
    files = _call("office_files", {}, c)["structuredContent"]["files"]
    assert [f["path"] for f in files] == ["Einladung.pdf"]
    got = _call("office_take", {"path": "Einladung.pdf"}, c)["structuredContent"]
    r = c.get(f"/files/{got['file']['id']}")
    assert r.status_code == 200 and r.content.startswith(b"%PDF") and r.headers["content-type"] == "application/pdf"


def test_read_only_when_changing_is_switched_off(office):
    c = _client()
    assert c.put("/plugin/settings", json={"values": {"allow_change": False}}).status_code == 200
    names = [t["name"] for t in c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]]
    assert "office_create" not in names and "office_read_text" in names
    assert _call("office_create", {"doc_type": "writer"}, c)["isError"] is True


def test_a_folder_of_the_owners_own_counts_as_their_data(office, tmp_path):
    c = _client()
    mine = tmp_path / "home" / "me" / "Dokumente"
    mine.mkdir()
    assert c.put("/plugin/settings", json={"values": {"folder": str(mine)}}).status_code == 200
    tools = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()["result"]["tools"]
    assert all(t["personal"] is True and t["reads"] == "documents in Dokumente" for t in tools)
    bad = c.put("/plugin/settings", json={"values": {"folder": "/etc"}})
    assert bad.status_code == 400 and bad.json()["errors_i18n"]["de"]["folder"]
    assert c.put("/plugin/settings", json={"values": {"allow_change": True}},
                 headers={"origin": "https://evil.example"}).status_code == 403


def test_an_exported_pdf_is_handed_on_at_once(office):
    fake, work = office

    async def export(name, arguments):
        fake.calls.append((name, arguments))
        open(arguments["path"], "wb").write(b"%PDF-1.7 new")
        return {"content": [{"type": "text", "text": '{"status": "ok"}'}], "isError": False}
    fake.call = export
    c = _client()
    out = _call("office_export_pdf", {"path": "Neu.pdf"}, c)
    fid = out["structuredContent"]["file"]["id"]
    assert c.get(f"/files/{fid}").content == b"%PDF-1.7 new" and out["structuredContent"]["name"] == "Neu.pdf"


def test_a_created_word_document_is_handed_on_too(office):
    fake, work = office

    async def create(name, arguments):
        fake.calls.append((name, arguments))
        open(arguments["path"], "wb").write(b"PK\x03\x04docx")
        return {"content": [{"type": "text", "text": '{"status": "ok"}'}], "isError": False}
    fake.call = create
    c = _client()
    out = _call("office_create", {"doc_type": "writer", "path": "Brief.docx", "content": "Hallo"}, c)
    sc = out["structuredContent"]
    assert sc["mime"].endswith("wordprocessingml.document") and c.get(f"/files/{sc['file']['id']}").content.startswith(b"PK")


def test_saving_in_place_hands_on_the_active_file_and_changes_remind_to_save(office):
    fake, work = office
    (work / "Folien.pptx").write_bytes(b"PK\x03\x04pptx")

    async def office_call(name, arguments):
        fake.calls.append((name, arguments))
        if name == "doc_info":
            return {"content": [{"type": "text", "text": f'{{"file_url": "file://{work}/Folien.pptx"}}'}]}
        return {"content": [{"type": "text", "text": '{"status": "ok"}'}], "isError": False}
    fake.call = office_call
    c = _client()
    changed = _call("office_add_slide", {"index": 1}, c)
    assert "office_save" in changed["content"][-1]["text"] and "office_save" in changed["structuredContent"]["unsaved"]
    saved = _call("office_save", {}, c)["structuredContent"]
    assert saved["name"] == "Folien.pptx" and saved["mime"].endswith("presentationml.presentation")


def test_adding_a_slide_sets_its_layout_right_after(office):
    fake, work = office
    _call("office_add_slide", {"index": 1})
    assert fake.calls == [("draw_slide_add", {"index": 1}), ("draw_layout_set", {"page_index": 1, "layout": "text"})]
