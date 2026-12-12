"""Looking into written documents without a language model (libreoffice_plugin/inspect.py)."""
import zipfile

from libreoffice_plugin.inspect import inspect


def _zip(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return path


def test_a_deck_with_text_only_on_the_title_slide(tmp_path):
    deck = _zip(tmp_path / "eulen.pptx", {
        "ppt/slides/slide1.xml": "<p:sld><a:t>Die Welt der Eulen</a:t></p:sld>",
        "ppt/slides/slide2.xml": "<p:sld><a:t> </a:t></p:sld>",
        "ppt/slides/slide3.xml": "<p:sld></p:sld>"})
    facts, problems = inspect(deck)
    assert facts == {"slides": 3, "slides_without_text": [2, 3]}
    assert problems == ["slides 2, 3 of 3 have no text yet"]


def test_an_odp_deck_and_text_documents(tmp_path):
    odp = _zip(tmp_path / "a.odp", {"content.xml": "<draw:page draw:name='1'><text:p>Titel</text:p></draw:page>"
                                                   "<draw:page draw:name='2'><text:p>Fakten</text:p></draw:page>"})
    assert inspect(odp) == ({"slides": 2, "slides_without_text": []}, [])
    docx = _zip(tmp_path / "b.docx", {"word/document.xml": "<w:body><w:p></w:p></w:body>"})
    assert inspect(docx)[1] == ["the document has no text"]
    odt = _zip(tmp_path / "c.odt", {"content.xml": "<office:text><text:p>Liebe Helga</text:p></office:text>"})
    assert inspect(odt) == ({"text": True}, [])


def test_other_or_broken_files_say_nothing(tmp_path):
    (tmp_path / "x.pdf").write_bytes(b"%PDF")
    (tmp_path / "y.pptx").write_bytes(b"not a zip")
    assert inspect(tmp_path / "x.pdf") == ({}, []) and inspect(tmp_path / "y.pptx") == ({}, [])


def test_problems_in_german():
    from libreoffice_plugin.inspect import german
    assert german("slides 2, 3 of 3 have no text yet") == "Folien 2, 3 von 3 haben noch keinen Text"
    assert german("slide 1 of 1 has no text yet") == "Folie 1 von 1 hat noch keinen Text"
    assert german("the document has no text") == "das Dokument hat noch keinen Text"
