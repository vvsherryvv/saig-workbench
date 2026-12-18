from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED
import re


def spreadsheet(rows):
    data = BytesIO()
    ns = "http://schemas.openxmlformats.org/"
    rel = ns + "officeDocument/2006/relationships"
    sheet = ns + "spreadsheetml/2006/main"

    def link(target, kind):
        return f'<Relationships xmlns="{ns}package/2006/relationships"><Relationship Id="rId1" Type="{rel}/{kind}" Target="{target}"/></Relationships>'

    def cell(value):
        value = escape(re.sub("[\\x00-\\x08\\x0b-\\x1f]", "", str(value)))
        return f'<c t="inlineStr"><is><t>{value}</t></is></c>'

    with ZipFile(data, "w", ZIP_DEFLATED) as out:
        out.writestr(
            "[Content_Types].xml",
            f'<Types xmlns="{ns}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        )
        out.writestr("_rels/.rels", link("xl/workbook.xml", "officeDocument"))
        out.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{sheet}" xmlns:r="{rel}"><sheets><sheet name="值班日报" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        out.writestr(
            "xl/_rels/workbook.xml.rels", link("worksheets/sheet1.xml", "worksheet")
        )
        body = "".join(
            "<row>" + "".join(cell(x) for x in row) + "</row>" for row in rows
        )
        out.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{sheet}"><cols><col min="1" max="7" width="24" customWidth="1"/><col min="8" max="8" width="65" customWidth="1"/></cols><sheetData>{body}</sheetData></worksheet>',
        )
    return data.getvalue()
