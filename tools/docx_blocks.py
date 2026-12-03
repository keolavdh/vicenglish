"""Turn a .docx into an ordered list of simple blocks.

Blocks keep the department's text exactly (only whitespace is tidied):
  {"t": "h", "level": 1-4, "text": str}
  {"t": "p", "text": str}            text may hold **bold** and [link](url)
  {"t": "li", "text": str, "depth": int}
  {"t": "table", "rows": [[[blocks...], ...], ...]}

Images are skipped. Run with python3 -I.
"""
import re
import sys
import json
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.text.hyperlink import Hyperlink

WS = re.compile(r"[ \t    ]+")


def tidy(s):
    s = s.replace("­", "").replace("​", "")
    s = WS.sub(" ", s)
    return s.strip()


def run_text(run):
    # Keep tabs and breaks as spaces, keep symbols.
    out = []
    for child in run._r.iterchildren():
        tag = child.tag
        if tag == qn("w:t"):
            out.append(child.text or "")
        elif tag in (qn("w:tab"),):
            out.append(" ")
        elif tag in (qn("w:br"), qn("w:cr")):
            out.append(" ")
        elif tag == qn("w:sym"):
            ch = child.get(qn("w:char"))
            try:
                out.append(chr(int(ch, 16)) if ch else "")
            except ValueError:
                pass
    return "".join(out)


def para_text(p, links=True):
    parts = []
    for item in p.iter_inner_content():
        if isinstance(item, Hyperlink):
            txt = "".join(run_text(r) for r in item.runs)
            url = item.url if links else ""
            if txt.strip() and url and url.startswith("http"):
                parts.append(("link", txt, url))
            else:
                parts.append(("text", txt, False))
        else:
            txt = run_text(item)
            bold = bool(item.bold)
            parts.append(("text", txt, bold))
    # merge adjacent bold runs
    out = []
    buf, bold_state = "", False
    def flush():
        nonlocal buf
        if buf:
            if bold_state and buf.strip():
                lead = buf[: len(buf) - len(buf.lstrip())]
                trail = buf[len(buf.rstrip()):]
                out.append(lead + "**" + buf.strip() + "**" + trail)
            else:
                out.append(buf)
        buf = ""
    for kind, txt, extra in parts:
        if kind == "link":
            flush()
            out.append("[" + txt.strip().replace("]", ")") + "](" + extra + ")")
            continue
        if extra != bold_state:
            flush()
            bold_state = extra
        buf += txt
    flush()
    s = tidy("".join(out))
    s = s.replace("****", "")
    return s


def heading_level(p):
    name = (p.style.name if p.style is not None else "") or ""
    m = re.match(r"(?i)heading\s*(\d)", name)
    if m:
        return int(m.group(1))
    if name.lower() == "title":
        return 1
    return 0


def list_depth(p):
    pPr = p._p.pPr
    if pPr is not None and pPr.numPr is not None:
        ilvl = pPr.numPr.ilvl
        return int(ilvl.val) if ilvl is not None else 0
    name = (p.style.name if p.style is not None else "") or ""
    if "list" in name.lower() or "bullet" in name.lower():
        return 0
    return None


def para_block(p):
    text = para_text(p)
    if not text:
        return None
    h = heading_level(p)
    if h:
        return {"t": "h", "level": h, "text": text.replace("**", "")}
    d = list_depth(p)
    if d is not None:
        return {"t": "li", "text": text, "depth": d}
    return {"t": "p", "text": text}


def iter_block_items(parent_elm, parent):
    for child in parent_elm.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, parent)
        elif child.tag == qn("w:tbl"):
            yield Table(child, parent)
        elif child.tag == qn("w:sdt"):
            content = child.find(qn("w:sdtContent"))
            if content is not None:
                yield from iter_block_items(content, parent)


def cell_blocks(cell):
    out = []
    for item in iter_block_items(cell._tc, cell):
        if isinstance(item, Paragraph):
            b = para_block(item)
            if b:
                out.append(b)
        else:
            out.append(table_block(item))
    return out


def table_block(tbl):
    rows = []
    for tr in tbl._tbl.tr_lst:
        row = []
        seen = set()
        for tc in tr.tc_lst:
            from docx.table import _Cell
            cell = _Cell(tc, tbl)
            if id(tc) in seen:
                continue
            seen.add(id(tc))
            span = tc.grid_span
            vmerge = tc.vMerge
            blocks = cell_blocks(cell)
            c = {"b": blocks}
            if span and span > 1:
                c["span"] = span
            if vmerge == "continue":
                c["vcont"] = True
            row.append(c)
        rows.append(row)
    return {"t": "table", "rows": rows}


def docx_blocks(path):
    doc = Document(path)
    out = []
    for item in iter_block_items(doc.element.body, doc):
        if isinstance(item, Paragraph):
            b = para_block(item)
            if b:
                out.append(b)
        else:
            out.append(table_block(item))
    return out


def blocks_text(blocks):
    """Flatten blocks to plain text lines (for searching / parsing)."""
    lines = []
    for b in blocks:
        if b["t"] == "table":
            for row in b["rows"]:
                for c in row:
                    lines.extend(blocks_text(c["b"]))
        else:
            lines.append(b["text"])
    return lines


if __name__ == "__main__":
    json.dump(docx_blocks(sys.argv[1]), sys.stdout, indent=1, ensure_ascii=False)
