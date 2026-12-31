import io
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pytest
from test_studio_intelligence import get, put, running
from test_studio_reviewed_summary import operation, seed_summary, summary_regions

from persianasr.studio_intelligence import FILENAME


@pytest.mark.parametrize(
    "template", ["minutes", "actions", "executive", "evidence", "detailed", "transcript"]
)
def test_publication_requires_exact_revision(tmp_path, wav_factory, template):
    with running(tmp_path, summary_regions()) as studio:
        job, source, _, route = seed_summary(studio, wav_factory(frames=240000))
        content = studio[1].store.path(job, FILENAME).read_bytes()
        endpoint = f"/api/jobs/{job}/publication"
        value = dict(
            template=template,
            format="docx",
            report=3,
            summary=1,
            draft=source.draft_revision,
            fingerprint=source.fingerprint,
            timestamps=True,
        )
        assert operation(studio, route, source, 3, 0)[0] == 200
        if template != "transcript":
            assert put(studio, endpoint, value)[0] == 409
        assert operation(studio, route, source, 3, 1, "review", acknowledge_review=True)[0] == 200
        value["summary"] = 2
        status, body = put(studio, endpoint, value)
        assert status == 200, body
        with ZipFile(io.BytesIO(body)) as package:
            for name in package.namelist():
                ET.fromstring(package.read(name))
            xml = package.read("word/document.xml").decode()
            assert "w:bidi" in xml
            if template == "actions":
                assert "<w:tbl>" in xml
                assert "مهسا" in xml and "چهارشنبه" in xml and "اگر سامانه باز شد" in xml
        assert put(studio, endpoint, value | {"fingerprint": "f" * 64})[0] == 409
        assert put(studio, endpoint, value | {"format": "print"})[0] == 200
        assert put(studio, endpoint, value | {"format": "md"})[0] == 200
        assert studio[1].store.path(job, FILENAME).read_bytes() == content


def test_library_metadata_conflict_is_independent(tmp_path, wav_factory):
    with running(tmp_path, summary_regions()) as studio:
        job, _, _, _ = seed_summary(studio, wav_factory(frames=240000))
        path = studio[1].store.path(job, FILENAME)
        original = path.read_bytes()
        route = f"/api/jobs/{job}/library-entry"
        value = dict(name="دفتر", tags=["بازرسی"], revision=0, favorite=True, archived=True)
        assert put(studio, route, value)[0] == 200
        assert put(studio, route, value)[0] == 409
        assert get(studio, f"/api/jobs/{job}")["library_name"] == "دفتر"
        assert path.read_bytes() == original
