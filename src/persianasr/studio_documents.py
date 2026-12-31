"""Read-only, version-bound publication and independent library metadata."""

import io
import re
from html import escape
from itertools import groupby
from typing import Annotated, Literal
from zipfile import ZIP_DEFLATED, ZipFile

from pydantic import Field, StringConstraints

from persianasr.meeting_assistant import normalize
from persianasr.meeting_reviewed_summary import FA_DIGITS, HEADINGS
from persianasr.schemas import Contract
from persianasr.studio_intelligence import _current, history
from persianasr.studio_reviewed_summary import read
from persianasr.studio_storage import StudioRequestError
from persianasr.studio_transcript import subtitles

LIBRARY = "library-entry.v1.json"


class Entry(Contract):
    revision: int = Field(ge=0)
    name: str = Field(max_length=200)
    tags: tuple[
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)], ...
    ] = Field(max_length=16)
    favorite: bool
    archived: bool


def metadata(state, job):
    state.get(job)
    path = state.store.path(job, LIBRARY)
    if not path.exists():
        return Entry(revision=0, name="", tags=(), favorite=False, archived=False)
    return Entry.model_validate_json(state.store.read(path))


def update_entry(state, job, value):
    with state.lock:
        if metadata(state, job).revision != value.revision:
            raise StudioRequestError(409, "Library entry changed")
        data = value.model_dump(mode="json")
        data["revision"] += 1
        state.store.write(state.store.path(job, LIBRARY), data)
        return data


def catalog(state, query):
    """Only return matching job IDs and display metadata, never transcript excerpts."""
    terms = normalize(query).split()
    if len(query) > 200:
        raise StudioRequestError(400, "Search too long")
    with state.lock:
        jobs = state.info()["jobs"]
        results = []
        for job in jobs:
            key = job["id"]
            if job["backend"] == "mock" or (job.get("model") or {}).get("simulated"):
                continue
            try:
                entry = metadata(state, key)
                records = history(state, key).versions if job["status"] == "done" else ()
                report = records[-1].report if records else None
                job["library"] = entry.model_dump(mode="json")
                job["title"] = (
                    entry.name or job["title"] or (report.overview.title if report else None)
                )
                job["review"] = "pending"
                source = None
                if report or (terms and job["status"] == "done"):
                    source = _current(state, key)[1]
                if report:
                    job["review"] = (
                        "stale"
                        if source.fingerprint != report.source.fingerprint
                        else report.quality.review.status
                    )
                if terms:
                    fields = [job["title"] or "", *entry.tags]
                    if source:
                        fields.extend(r.text for r in source.regions)
                    haystack = normalize(" ".join(fields))
                    if not all(t in haystack for t in terms):
                        continue
            except (OSError, ValueError, StudioRequestError):
                job["review"] = "unavailable"
                if terms and not all(t in normalize(job.get("title") or "") for t in terms):
                    continue
            results.append(job)
        return {"jobs": results}


class Publication(Contract):
    template: Literal["minutes", "executive", "detailed", "actions", "evidence", "transcript"]
    format: Literal["print", "docx", "md", "txt", "srt", "vtt"]
    timestamps: bool
    report: int = Field(ge=0)
    summary: int = Field(ge=0)
    draft: int = Field(ge=0)
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")


def number(value):
    return str(value).translate(FA_DIGITS)


def stamp(seconds):
    if seconds is None:
        return "بدون زمان"
    minutes, s = divmod(int(seconds), 60)
    return number(f"{minutes // 60:02}:{minutes % 60:02}:{s:02}")


def blocks(state, job, opt):
    transcript = opt.template == "transcript"
    if transcript and not opt.report:
        source = _current(state, job)[1]
        title = "رونوشت کامل جلسه"
        status = "رونوشت جاری · فاقد تأیید مستقل"
    else:
        if not opt.report:
            raise StudioRequestError(409, "Select a report")
        records = history(state, job).versions
        if opt.report > len(records):
            raise StudioRequestError(409, "Report unavailable")
        record = records[opt.report - 1]
        source = record.source_snapshot
        report = record.report
        title = report.overview.title or "صورت‌جلسه"
        status = "نسخهٔ گزارش " + number(opt.report)
        if transcript:
            status += " · رونوشت مبنای گزارش · فاقد تأیید مستقل"
            if (
                records[-1] != record
                or read(state, job, "revision=" + str(opt.report))["source_state"] != "current"
            ):
                status += " · تاریخی"
        else:
            view = read(state, job, "summary=" + str(opt.summary))
            if not view["version"]["review_of"] or view["report_revision"] != opt.report:
                raise StudioRequestError(409, "Select a reviewed composition of this report")
            status += " · ترکیب " + number(opt.summary) + " · بازبینی‌شده"
            if view["historical"]:
                status += " · تاریخی"
            doc = view["document"]
    if source.fingerprint != opt.fingerprint or source.draft_revision != opt.draft:
        raise StudioRequestError(409, "Source changed")
    result = [("title", title), ("meta", status + " · نسخهٔ متن " + number(opt.draft))]
    if opt.report and report.overview.meeting_date:
        date = report.overview.meeting_date
        result.append(
            ("meta", number(date.date) + (" شمسی" if date.calendar == "persian" else " میلادی"))
        )
    if transcript:
        result.append(("heading", "رونوشت کامل"))
        for r in source.regions:
            result.append(("body", (stamp(r.start) + "   " if opt.timestamps else "") + r.text))
        return result
    groups = {
        "minutes": ["decisions", "actions", "questions"],
        "executive": ["executive"],
        "actions": ["actions"],
        "detailed": ["topics", "details"],
        "evidence": ["details", "topics"],
    }
    refs = {}
    times = {r.id: r.start for r in source.regions}

    def add(text, evidence):
        if opt.template == "evidence" or opt.timestamps:
            for ref in evidence:
                key = ref["region_id"], ref["quote"]
                refs.setdefault(key, len(refs) + 1)
                text += " 〔" + number(refs[key]) + "〕"
        result.append(("action" if opt.template == "actions" else "body", text))

    for section in groups[opt.template]:
        result.append(("heading", dict(HEADINGS)[section]))
        if not doc[section]:
            result.append(("body", "مورد تأییدشده‌ای ثبت نشده است."))
        if section == "topics":
            for topic in doc["topics"]:
                result.append(("sub", topic["title"]))
                for key in topic["fact_ids"]:
                    item = doc["findings"][key]
                    add(item["text"], item["evidence"])
                for ref in topic["context"]:
                    add("گزیدهٔ رونوشت — " + ref["quote"], [ref])
        else:
            for key in doc[section]:
                item = doc["findings"][key]
                add(item["text"] + " · " + item["provenance"], item["evidence"])
    for limit in doc["limitations"]:
        result.append(("meta", limit["label"] + " · " + number(len(limit["region_ids"])) + " بخش"))
    if refs:
        result.append(("heading", "شواهد و ارجاع‌ها"))
        for (region, quote), i in refs.items():
            result.append(
                (
                    "sub",
                    "〔"
                    + number(i)
                    + "〕 "
                    + (stamp(times[region]) + " · " if opt.timestamps else "")
                    + "\u200e"
                    + region
                    + "\u200e",
                )
            )
            result.append(("body", quote))
    return result


def layout(rows, paragraph, table):
    parts = []
    for action, group in groupby(rows, lambda row: row[0] == "action"):
        if action:
            grid = [("ردیف", "اقدام و مشخصات پیگیری", "منشأ")]
            for index, (_, line) in enumerate(group, 1):
                text, _, origin = line.rpartition(" · ")
                grid.append((number(index), text, origin))
            parts.append(table(grid))
        else:
            parts.extend(paragraph(*row) for row in group)
    return "".join(parts)


def print_html(rows):
    tags = {"title": "h1", "meta": "small", "heading": "h2", "sub": "h3", "body": "p"}

    def table(grid):
        header = "".join(f"<th>{escape(v)}</th>" for v in grid[0])
        content = "".join(
            "<tr>" + "".join(f"<td>{escape(v)}</td>" for v in row) + "</tr>" for row in grid[1:]
        )
        return f"<table><thead><tr>{header}</tr></thead><tbody>{content}</tbody></table>"

    body = layout(rows, lambda k, v: f"<{tags[k]}>{escape(v)}</{tags[k]}>", table)
    return (
        """<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><title>گزارش جلسه</title>
<style>@font-face{font-family:Vazir;src:url('/assets/Vazirmatn-Regular.woff2')}
@font-face{font-family:Vazir;src:url('/assets/Vazirmatn-Bold.woff2');font-weight:700}
@page{size:A4;margin:22mm 21mm 24mm;@bottom-center{content:counter(page);font:10pt Vazir}}
body{font:12pt/1.95 Vazir,Tahoma;color:#231f35;margin:0;overflow-wrap:anywhere}
h1,h2,h3{break-after:avoid;margin:18pt 0 5pt;line-height:1.55}
h1{font-size:23pt;border-bottom:2pt solid #66519b;padding-bottom:10pt;margin-top:0}
h2{font-size:16pt;color:#57438c}h3{font-size:11pt}
p{white-space:pre-wrap;orphans:3;widows:3;margin:0 0 9pt}
table{width:100%;border-collapse:collapse;text-align:right;font-size:11pt}
tr{break-inside:avoid}td,th{padding:7pt;vertical-align:top;border-bottom:1pt solid #cec8db}
th{color:#57438c;text-align:right}th:last-child{width:18%}
th:first-child{width:11%;white-space:nowrap}
small{display:block;color:#554d66;font-size:10pt}</style><body>"""
        + body
        + "</body></html>"
    ).encode()


def word(rows):
    """A minimal offline OOXML package with RTL paragraphs and a live PAGE footer."""
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

    def paragraph(kind, text):
        size = {"title": 40, "heading": 30, "sub": 23, "meta": 20, "body": 24}[kind]
        bold = kind in ("title", "heading", "sub")
        keep = "<w:keepNext/>" if bold else ""
        weight = "<w:b/><w:bCs/>" if bold else ""
        color = "57438C" if kind == "heading" else "564F66" if kind == "meta" else "241F35"
        before = 200 if bold else 0
        content = escape(text).replace("\n", '</w:t><w:br/><w:t xml:space="preserve">')
        return (
            f"<w:p><w:pPr>{keep}<w:widowControl/><w:bidi/>"
            f'<w:spacing w:before="{before}" w:after="140" '
            'w:line="360" w:lineRule="auto"/></w:pPr><w:r>'
            f'<w:rPr><w:rFonts w:ascii="Tahoma" w:hAnsi="Tahoma" '
            f'w:cs="Tahoma"/>{weight}<w:color w:val="{color}"/><w:sz w:val="{size}"/>'
            f'<w:szCs w:val="{size}"/><w:rtl/><w:lang w:bidi="fa-IR"/></w:rPr><w:t '
            f'xml:space="preserve">{content}</w:t></w:r></w:p>'
        )

    if any(re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", value) for _, value in rows):
        raise StudioRequestError(409, "Invalid Word text control character")

    def link(kind, target):
        return (
            f"<Relationships "
            f'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Id="rId1" Type="{rel}/{kind}" Target="{target}"/>'
            f"</Relationships>"
        )

    def table(grid):
        widths = (990, 6420, 1950)
        cols = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        parts = [
            "<w:tbl><w:tblPr><w:bidiVisual/><w:tblBorders>"
            '<w:insideH w:val="single" w:sz="6" w:color="CEC8DB"/>'
            f"</w:tblBorders></w:tblPr><w:tblGrid>{cols}</w:tblGrid>"
        ]
        for i, row in enumerate(grid):
            header = "" if i else "<w:tblHeader/>"
            parts.append(f"<w:tr><w:trPr><w:cantSplit/>{header}</w:trPr>")
            for width, value in zip(widths, row, strict=True):
                cell = paragraph("body" if i else "sub", value)
                parts.append(
                    f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>{cell}</w:tc>'
                )
            parts.append("</w:tr>")
        return "".join(parts) + "</w:tbl>"

    body = layout(rows, paragraph, table)
    stream = io.BytesIO()
    with ZipFile(stream, "w", compression=ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            (
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" '
                'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/><Override '
                'PartName="/word/document.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.'
                'wordprocessingml.document.main+xml"/>'
                '<Override PartName="/word/footer1.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.'
                'wordprocessingml.footer+xml"/>'
                "</Types>"
            ),
        )
        z.writestr("_rels/.rels", link("officeDocument", "word/document.xml"))
        z.writestr("word/_rels/document.xml.rels", link("footer", "footer1.xml"))
        z.writestr(
            "word/document.xml",
            (
                f'<w:document xmlns:w="{ns}" xmlns:r="{rel}"><w:body>{body}<w:sectPr>'
                f'<w:footerReference w:type="default" r:id="rId1"/><w:pgSz w:w="11906" '
                f'w:h="16838"/><w:pgMar w:top="1250" w:bottom="1250" w:right="1250" '
                f'w:left="1250" w:header="600" w:footer="650" w:gutter="0"/></w:sectPr>'
                f"</w:body></w:document>"
            ),
        )
        z.writestr(
            "word/footer1.xml",
            (
                f'<w:ftr xmlns:w="{ns}"><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:fldSimple '
                f'w:instr="PAGE"/></w:p></w:ftr>'
            ),
        )
    return stream.getvalue()


def publish(state, job, opt):
    with state.lock:
        rows = blocks(state, job, opt)
        if opt.format in ("srt", "vtt", "txt"):
            if opt.template != "transcript":
                raise StudioRequestError(400, "Transcript format only")
            if opt.format != "txt":
                if _current(state, job)[1].fingerprint != opt.fingerprint:
                    raise StudioRequestError(409, "Subtitle source has changed")
                return subtitles(state, job, opt.format)
    if opt.format == "print":
        data = print_html(rows)
    elif opt.format == "docx":
        data = word(rows)
    elif opt.format == "md":
        prefixes = {"title": "# ", "heading": "## ", "sub": "### "}
        data = "\n\n".join(
            prefixes.get(kind, "")
            + re.sub(r"([\\\x60*_\[\]<>#!|~])", r"\\\1", " ".join(value.split()))
            for kind, value in rows
        ).encode()
    else:
        data = "\n\n".join(value for _, value in rows).encode()
    if len(data) > state.store.limits.max_export_bytes:
        raise StudioRequestError(413, "Export exceeds byte limit")
    return data
