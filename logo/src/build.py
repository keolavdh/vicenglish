import math
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen

_cache = {}
def font(path, w):
    k = (path, w)
    if k not in _cache:
        _cache[k] = instantiateVariableFont(TTFont(path), {'wght': w})
    return _cache[k]

def fmt(d):
    # round numbers to 1 decimal
    import re
    return re.sub(r'-?\d+\.\d+', lambda m: ('%.1f' % float(m.group())).rstrip('0').rstrip('.'), d)

def text_path(path, w, text, x, y, size, tracking=0, kern=None):
    """Return (d, bounds) for text with baseline at y, starting at x, em=size px."""
    f = font(path, w)
    gs = f.getGlyphSet(); cmap = f.getBestCmap(); hmtx = f['hmtx']
    upm = f['head'].unitsPerEm; s = size / upm
    cx = 0; out = []; bp = BoundsPen(gs)
    for i, c in enumerate(text):
        n = cmap[ord(c)]
        p = SVGPathPen(gs)
        gs[n].draw(TransformPen(p, (s, 0, 0, -s, x + cx * s, y)))
        gs[n].draw(TransformPen(bp, (s, 0, 0, -s, x + cx * s, y)))
        out.append(p.getCommands())
        cx += hmtx[n][0] + tracking + (kern or {}).get(text[i:i+2], 0)
    return fmt(' '.join(out)), bp.bounds

NAVY = '#1f3462'
LEX = '/home/user/w/Lexend.ttf'
DAN = '/home/user/w/Dancing.ttf'

def star4(cx, cy, rx, ry, pinch=0.18):
    # 4-point sparkle with concave sides
    px, py = rx * pinch, ry * pinch
    return (f'M{cx},{cy-ry} Q{cx+px},{cy-py} {cx+rx},{cy} Q{cx+px},{cy+py} {cx},{cy+ry} '
            f'Q{cx-px},{cy+py} {cx-rx},{cy} Q{cx-px},{cy-py} {cx},{cy-ry} Z')

def star5(cx, cy, R, r, rot=-90):
    pts = []
    for i in range(10):
        a = math.radians(rot + i * 36)
        rr = R if i % 2 == 0 else r
        pts.append(f'{cx+rr*math.cos(a):.1f},{cy+rr*math.sin(a):.1f}')
    return 'M' + ' L'.join(pts) + ' Z'

def face(ex1, ey1, ex2, ey2, er=5, smile=True, mouth_open=False):
    s = f'<circle cx="{ex1}" cy="{ey1}" r="{er}" fill="{NAVY}"/><circle cx="{ex2}" cy="{ey2}" r="{er}" fill="{NAVY}"/>'
    mx, my = (ex1 + ex2) / 2, (ey1 + ey2) / 2 + er * 1.6
    w = abs(ex2 - ex1) * 0.28
    if mouth_open:
        s += f'<path d="M{mx-w},{my-2} Q{mx},{my+w*1.6} {mx+w},{my-2} Z" fill="{NAVY}"/>'
    else:
        s += f'<path d="M{mx-w},{my} Q{mx},{my+w*0.9} {mx+w},{my}" fill="none" stroke="{NAVY}" stroke-width="{er*0.9:.1f}" stroke-linecap="round"/>'
    return s

def sticker(d, fill, outline=14, extra=''):
    """Filled shape with a navy outline drawn behind the fill."""
    return (f'<path d="{d}" fill="{NAVY}" stroke="{NAVY}" stroke-width="{outline}" stroke-linejoin="round"{extra}/>'
            f'<path d="{d}" fill="{fill}"{extra}/>')

def stroke_sticker(d, color, w, outline=12, extra=''):
    return (f'<path d="{d}" fill="none" stroke="{NAVY}" stroke-width="{w+2*outline}" stroke-linecap="round" stroke-linejoin="round"{extra}/>'
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"{extra}/>')

def letter_a(pts, fill, r=30, outline=13):
    d = 'M' + ' L'.join(f'{x},{y}' for x, y in pts) + ' Z'
    return (f'<path d="{d}" fill="{NAVY}" stroke="{NAVY}" stroke-width="{2*r+2*outline}" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="{fill}" stroke="{fill}" stroke-width="{2*r}" stroke-linejoin="round"/>')

def mark_body():
    o = []
    # ---------- defs ----------
    o.append(f'''<defs>
<linearGradient id="gYel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fcd45a"/><stop offset="1" stop-color="#f39a26"/></linearGradient>
<linearGradient id="gHdr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f8c43c"/><stop offset="1" stop-color="#f0a024"/></linearGradient>
<linearGradient id="gRed" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ec4f5f"/><stop offset="1" stop-color="#c4304a"/></linearGradient>
<linearGradient id="gSpark" x1="0" y1="1" x2="1" y2="0"><stop offset="0.15" stop-color="#9b2bcf"/><stop offset="0.8" stop-color="#3471e2"/></linearGradient>
<linearGradient id="gOrSpark" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f9b42e"/><stop offset="1" stop-color="#ef8a24"/></linearGradient>
<linearGradient id="gBubB" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8cc6f0"/><stop offset="1" stop-color="#4f8fd6"/></linearGradient>
<linearGradient id="gLens" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#a6d6f6"/><stop offset="1" stop-color="#6ea9e2"/></linearGradient>
</defs>''')
    # ---------- back layers ----------
    # yellow swoosh + orange underside
    o.append('<path d="M118,172 C140,90 210,38 285,38 C360,40 440,62 505,84 C430,98 340,108 250,130 Z" fill="#f6bb22"/>')
    o.append('<path d="M120,180 C150,120 215,88 270,86 C320,86 360,102 392,116 L250,140 Z" fill="#ec8a22"/>')
    # blue back panel
    o.append('<path d="M70,172 C40,182 25,220 28,262 L78,690 C90,760 170,792 290,792 C400,792 470,778 520,760 L560,190 C540,140 500,122 460,122 C360,126 200,145 110,162 Z" fill="#2c55b5"/>')
    o.append('<path d="M90,176 C230,150 380,130 470,128" fill="none" stroke="#5c82cf" stroke-width="14" stroke-linecap="round"/>')
    # white sheet
    o.append('<path d="M100,242 C102,225 115,218 135,214 L320,182 C420,165 500,170 545,190 L540,600 L140,575 C125,570 118,560 116,545 Z" fill="#ffffff"/>')
    # red swoosh under the board
    o.append('<path d="M300,720 L775,700 C760,745 715,768 640,778 C540,790 450,786 380,772 Z" fill="#a51d33"/>')
    # ---------- board ----------
    o.append(f'<rect x="148" y="182" width="662" height="550" rx="48" fill="{NAVY}"/>')
    o.append('<rect x="210" y="212" width="570" height="492" rx="36" fill="#cf2a3d"/>')
    o.append('<rect x="266" y="240" width="500" height="452" rx="22" fill="#fbf6ef"/>')
    # grid
    g = []
    for x in (400, 512, 628):
        g.append(f'M{x},286 V692')
    for y in (430, 535, 652):
        g.append(f'M266,{y} H766')
    o.append(f'<path d="{" ".join(g)}" stroke="#d8d2e0" stroke-width="7" fill="none"/>')
    # header bar
    o.append('<path d="M266,250 C266,229 280,214 302,214 L790,214 L790,288 L266,288 Z" fill="url(#gHdr)"/>')
    o.append('<circle cx="301" cy="248" r="11" fill="#fdf3dc"/><circle cx="343" cy="248" r="11" fill="#fdf3dc"/>')
    # ---------- board content ----------
    # cursive letters (Dancing Script glyphs)
    for txt, x, y, sz in (('Aa', 282, 420, 118), ('Cc', 640, 420, 118), ('Bb', 455, 618, 118)):
        d, _ = text_path(DAN, 700, txt, x, y, sz)
        o.append(f'<path d="{d}" fill="{NAVY}"/>')
    # open book
    o.append(f'<path d="M436,350 H604 V474 Q604,486 592,486 H536 Q520,500 504,486 H448 Q436,486 436,474 Z" fill="#c8384c" stroke="{NAVY}" stroke-width="8" stroke-linejoin="round"/>')
    o.append(f'<path d="M446,340 Q480,330 520,352 Q560,330 594,340 V468 Q560,458 520,478 Q480,458 446,468 Z" fill="#fbf6ef" stroke="{NAVY}" stroke-width="8" stroke-linejoin="round"/>')
    o.append(f'<path d="M520,352 V478" stroke="{NAVY}" stroke-width="6"/>')
    o.append('<rect x="458" y="360" width="40" height="22" rx="3" fill="#f5b02c"/>')
    lines = ' '.join([f'M458,{y} Q480,{y-5} 506,{y+2}' for y in (398, 416, 434, 452)] +
                     [f'M534,{y+2} Q560,{y-5} 582,{y}' for y in (380, 398, 416, 434, 452)])
    o.append(f'<path d="{lines}" stroke="{NAVY}" stroke-width="5" stroke-linecap="round" fill="none"/>')
    o.append(f'<path d="M552,328 H572 V362 L562,354 L552,362 Z" fill="#d8344a" stroke="{NAVY}" stroke-width="4" stroke-linejoin="round"/>')
    # speech bubbles
    blue_bub = 'M300,560 C285,520 305,502 345,502 C395,502 404,530 402,555 C400,585 370,600 340,598 L314,612 L318,590 C305,582 302,572 300,560 Z'
    o.append(sticker(blue_bub, 'url(#gBubB)', 14))
    o.append(''.join(f'<circle cx="{x}" cy="551" r="8.5" fill="#ffffff"/>' for x in (324, 347, 370)))
    back_bub = 'M660,575 C660,545 690,530 712,532 C740,535 752,560 750,580 C748,600 738,610 726,614 L734,632 L708,618 C680,618 660,600 660,575 Z'
    o.append(sticker(back_bub, '#3a6fd2', 14))
    red_bub = 'M604,548 C600,515 625,498 655,498 C690,498 712,515 712,545 C712,572 690,590 660,590 L636,606 L634,588 C615,580 606,566 604,548 Z'
    o.append(sticker(red_bub, 'url(#gRed)', 14))
    o.append(''.join(f'<circle cx="{x}" cy="546" r="8.5" fill="#ffffff"/>' for x in (633, 656, 679)))
    # ---------- magnifier ----------
    o.append(stroke_sticker('M86,426 L132,382', '#d53043', 26, 9))
    o.append(f'<circle cx="185" cy="323" r="74" fill="{NAVY}"/>')
    o.append('<circle cx="185" cy="323" r="62" fill="#cbd5e8"/>')
    o.append('<circle cx="185" cy="323" r="50" fill="url(#gLens)"/>')
    o.append(f'<path d="M163,350 L182,295 Q185,288 188,295 L207,350 M171,330 H199" fill="none" stroke="{NAVY}" stroke-width="15" stroke-linecap="round" stroke-linejoin="round"/>')
    o.append('<ellipse cx="214" cy="304" rx="9" ry="7" fill="#ffffff" opacity="0.6"/>')
    # ---------- sparkles ----------
    o.append(f'<path d="{star4(606, 86, 68, 70, 0.17)}" fill="url(#gSpark)"/>')
    o.append(f'<path d="{star4(731, 56, 35, 37, 0.17)}" fill="url(#gOrSpark)"/>')
    # ---------- red A (top) ----------
    o.append(stroke_sticker('M674,276 L694,165 L764,250', 'url(#gRed)', 46, 13))
    o.append('<path d="M694,168 L681,238 L736,232 Z" fill="#d93a50" stroke="#d93a50" stroke-width="10" stroke-linejoin="round"/>')
    o.append(f'<path d="M705,192 L695,222 L721,219 Z" fill="{NAVY}" stroke="{NAVY}" stroke-width="7" stroke-linejoin="round"/>')
    o.append(face(680, 166, 716, 158, 5.5))
    # ---------- yellow B ----------
    d, b = text_path(LEX, 800, 'B', 0, 0, 200)
    bx, by = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    tr = f' transform="translate(853,196) rotate(8) translate({-bx:.1f},{-by:.1f})"'
    o.append(f'<g{tr}>' + sticker(d, 'url(#gYel)', 26) + '</g>')
    # ---------- pencil ----------
    p = []
    p.append(f'<path d="M0,-32 L-44,0 L0,32 Z" fill="#f6c9a6" stroke="{NAVY}" stroke-width="10" stroke-linejoin="round"/>')
    p.append(f'<path d="M-44,0 L-28,-12 L-28,12 Z" fill="{NAVY}"/>')
    p.append(sticker('M0,-32 H110 V32 H0 Z', 'url(#gYel)', 16))
    p.append(sticker('M110,-32 H134 V32 H110 Z', '#c3c9d6', 16))
    p.append('<path d="M122,-32 V32" stroke="#e9edf4" stroke-width="6"/>')
    p.append(sticker('M134,-32 H150 Q166,-32 166,-16 V16 Q166,32 150,32 H134 Z', '#e8596a', 16))
    p.append('<g transform="rotate(90 70 0)">' + face(58, -14, 82, -14, 4.5).replace('-14', '-12') + '</g>')
    o.append(f'<g transform="translate(796,452) rotate(-48)">{"".join(p)}</g>')
    # ---------- red C ----------
    cpath = 'M902,612 C872,584 806,582 786,640 C770,690 812,728 860,724 C880,722 894,716 904,708'
    o.append(stroke_sticker(cpath, 'url(#gRed)', 52, 14))
    o.append(face(832, 594, 870, 596, 6))
    # ---------- star ----------
    s5 = star5(376, 724, 60, 30, -92)
    o.append(f'<path d="{s5}" fill="{NAVY}" stroke="{NAVY}" stroke-width="26" stroke-linejoin="round"/>')
    o.append(f'<path d="{s5}" fill="url(#gYel)" stroke="url(#gYel)" stroke-width="8" stroke-linejoin="round"/>')
    o.append(face(359, 718, 393, 718, 5.5, mouth_open=True))
    # ---------- big yellow A with arms ----------
    o.append(f'<path d="M104,656 Q80,650 64,628 M262,590 Q268,575 274,560" fill="none" stroke="{NAVY}" stroke-width="8" stroke-linecap="round"/>')
    o.append(f'<circle cx="62" cy="624" r="9" fill="{NAVY}"/><circle cx="276" cy="556" r="9" fill="{NAVY}"/>')
    o.append(stroke_sticker('M136,728 L176,596 L244,708', 'url(#gYel)', 54, 13))
    o.append('<path d="M176,600 L152,684 L218,676 Z" fill="#f9c046" stroke="#f9c046" stroke-width="10" stroke-linejoin="round"/>')
    o.append(f'<path d="M178,624 L165,664 L197,661 Z" fill="{NAVY}" stroke="{NAVY}" stroke-width="8" stroke-linejoin="round"/>')
    o.append(face(145, 588, 186, 584, 6))
    return '\n'.join(o)

MARK_BOX = (18, 12, 948, 808)  # x0,y0,x1,y1 in drawing coords

def logo_svg():
    x0, y0, x1, y1 = MARK_BOX
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {x1-x0} {y1-y0}" '
            f'width="{x1-x0}" height="{y1-y0}">\n<title>VicEnglish</title>\n{mark_body()}\n</svg>\n')

def wordmark():
    # Lexend SemiBold, cap height matched to the original (189px at mark scale)
    size = 189 / 0.7
    d, b = text_path(LEX, 600, 'VicEnglish', 0, 0, size, tracking=-38)
    return d, b

def logo_full_svg():
    # original layout: mark crop starts at (260,370); text baseline at y=870, left at x=1302 in original px
    x0, y0, x1, y1 = MARK_BOX
    d, b = wordmark()
    tx = 1302 - 260 - b[0]
    ty = 870 - 370
    right = tx + b[2] + 20
    W = right - x0
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {W:.0f} {y1-y0}" '
            f'width="{W:.0f}" height="{y1-y0}">\n<title>VicEnglish</title>\n{mark_body()}\n'
            f'<path transform="translate({tx:.1f},{ty})" d="{d}" fill="#18315c"/>\n</svg>\n')

if __name__ == '__main__':
    import sys
    out = sys.argv[1]
    open(f'{out}/logo.svg', 'w').write(logo_svg())
    open(f'{out}/logo-full.svg', 'w').write(logo_full_svg())
