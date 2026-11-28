"""Tez .xlsx yozuvchi (katta eksportlar uchun).

openpyxl har bir katak uchun obyekt yaratadi — 1 million katakda bu ~7-9 soniya.
Bu modul varaq XML'ini to'g'ridan-to'g'ri satr sifatida quradi (inline string katakchalar),
natijada bir necha barobar tezroq. Fayl Excel/LibreOffice/openpyxl tomonidan oddiy
.xlsx sifatida ochiladi.

Cheklov: faqat matnli kataklar (eksportimizdagi barcha qiymatlar matn) va bitta varaq.
"""
import io
import re
import zipfile
from xml.sax.saxutils import escape

# XML 1.0 da ruxsat etilmagan boshqaruv belgilari (ma'lumotda bo'lsa olib tashlanadi)
_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _col_letter(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _cell(v) -> str:
    if v is None or v == "":
        return "<c/>"
    s = v if isinstance(v, str) else str(v)
    if _ILLEGAL.search(s):
        s = _ILLEGAL.sub("", s)
    s = escape(s)
    if s[:1].isspace() or s[-1:].isspace():
        return f'<c t="inlineStr"><is><t xml:space="preserve">{s}</t></is></c>'
    return f'<c t="inlineStr"><is><t>{s}</t></is></c>'


def build_xlsx(sheet_title: str, headers: list, rows, max_width: int = 40) -> bytes:
    """Sarlavha + qatorlardan .xlsx fayl (bytes). Ustun kengliklari avtomatik."""
    rows = rows if isinstance(rows, list) else list(rows)
    ncols = len(headers)
    widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, v in enumerate(row):
            if v:
                n = len(v) if isinstance(v, str) else len(str(v))
                if n > widths[i]:
                    widths[i] = n

    parts = []
    parts.append('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                 '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">')
    parts.append("<cols>" + "".join(
        f'<col min="{i}" max="{i}" width="{min(w + 2, max_width)}" customWidth="1"/>'
        for i, w in enumerate(widths, start=1)) + "</cols>")
    parts.append("<sheetData>")
    # Sarlavha qatori — qalin (style 1)
    parts.append('<row r="1">' + "".join(
        f'<c t="inlineStr" s="1"><is><t>{escape(str(h))}</t></is></c>' for h in headers) + "</row>")
    cell = _cell
    for r, row in enumerate(rows, start=2):
        parts.append(f'<row r="{r}">' + "".join(cell(v) for v in row) + "</row>")
    parts.append("</sheetData>")
    if rows:
        # Sarlavhada filtr tugmalari
        parts.append(f'<autoFilter ref="A1:{_col_letter(ncols)}{len(rows) + 1}"/>')
    parts.append("</worksheet>")
    sheet_xml = "".join(parts)

    title = escape(re.sub(r"[\[\]\*\?/\\:]", "", sheet_title)[:31] or "Sheet1", {'"': "&quot;"})
    files = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            "</Types>"
        ),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        ),
        "xl/workbook.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets><sheet name="{title}" sheetId="1" r:id="rId1"/></sheets>'
            + (f'<definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">'
               f"'{title}'!$A$1:${_col_letter(ncols)}${len(rows) + 1}</definedName></definedNames>" if rows else "")
            + "</workbook>"
        ),
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            "</Relationships>"
        ),
        "xl/styles.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
            "</styleSheet>"
        ),
        "xl/worksheets/sheet1.xml": sheet_xml,
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for name, content in files.items():
            z.writestr(name, content.encode("utf-8"))
    return buf.getvalue()
