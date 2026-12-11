"""Draw the built-in Phone Stand's schematic illustrations (author-made).

These are explanatory schematics of assumed FDM printing consequences, not
renders of measured results. Run from the repository root:

    python3 blender_native_tutorial/tools/make_example_visuals.py

Requires Pillow. Output: blender_native_tutorial/src/native_tutorial/tutorial/content/phone_stand/visuals/*.png
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = (Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'tutorial'/'content'/'phone_stand'/'visuals')
S = 2                      # supersampling factor
W, H = 640, 400
BG = (246, 247, 249)
PART = (120, 150, 190)
PART_EDGE = (45, 62, 86)
BED = (70, 76, 86)
GOOD = (46, 150, 95)
BAD = (214, 82, 64)
SUPPORT = (180, 184, 190)
MUTED = (120, 126, 136)


def font(size):
    for name in ('DejaVuSans.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
                 '/System/Library/Fonts/Supplemental/Arial.ttf'):
        try:return ImageFont.truetype(name, size*S)
        except OSError:pass
    return ImageFont.load_default()


def canvas():
    im = Image.new('RGB', (W*S, H*S), BG)
    return im, ImageDraw.Draw(im)


def p(*xy):return [v*S for v in xy]


def poly(d, pts, fill=PART, outline=PART_EDGE, width=3):
    d.polygon([(x*S, y*S) for x, y in pts], fill=fill)
    d.line([(x*S, y*S) for x, y in pts+[pts[0]]], fill=outline, width=width*S, joint='curve')


def bed(d, x0, x1, y):
    d.line(p(x0, y, x1, y), fill=BED, width=4*S)
    for x in range(int(x0), int(x1), 18):
        d.line(p(x, y+2, x-10, y+12), fill=BED, width=2*S)


def mark(d, x, y, ok):
    """Check or cross badge, drawn as shapes (no text)."""
    r = 20
    d.ellipse(p(x-r, y-r, x+r, y+r), fill=GOOD if ok else BAD)
    if ok:d.line(p(x-9, y+1, x-2, y+9, x+11, y-8), fill=(255, 255, 255), width=5*S, joint='curve')
    else:
        d.line(p(x-8, y-8, x+8, y+8), fill=(255, 255, 255), width=5*S)
        d.line(p(x-8, y+8, x+8, y-8), fill=(255, 255, 255), width=5*S)


def divider(d):
    d.line(p(W/2, 30, W/2, H-30), fill=(214, 218, 224), width=2*S)


def label(d, x, y, text, color=MUTED, size=15):
    f = font(size);w = d.textlength(text, font=f)/S
    d.text(((x-w/2)*S, y*S), text, font=f, fill=color)


def save(im, name):
    OUT.mkdir(parents=True, exist_ok=True)
    im.resize((W, H), Image.LANCZOS).save(OUT/name, optimize=True)
    print('wrote', OUT/name)


def one_piece():
    im, d = canvas();divider(d)
    # Left: one continuous L-shaped print.
    bed(d, 40, 290, 320)
    poly(d, [(70, 320), (260, 320), (260, 296), (230, 296), (230, 110), (200, 110), (200, 296), (70, 296)])
    mark(d, 165, 70, True);label(d, 165, 345, 'one print, no joint')
    # Right: base and wall printed separately, joined later.
    bed(d, 350, 600, 320)
    poly(d, [(370, 320), (520, 320), (520, 296), (370, 296)])
    poly(d, [(545, 320), (575, 320), (575, 140), (545, 140)])
    d.line(p(520, 300, 545, 300), fill=BAD, width=3*S)
    for y in (290, 270, 250):d.ellipse(p(528, y-5, 538, y+5), outline=BAD, width=3*S)
    mark(d, 475, 70, False);label(d, 475, 345, 'two prints + joining step')
    save(im, 'one_piece_vs_assembly.png')


def overhang():
    im, d = canvas();divider(d)
    # Left: ~8 degree lean, layers stacked mostly on one another.
    bed(d, 40, 290, 330)
    import math
    def leaning(x0, base_w, height, angle, fill):
        dx = height*math.tan(math.radians(angle))
        pts = [(x0, 330), (x0+base_w, 330), (x0+base_w+dx, 330-height), (x0+dx, 330-height)]
        poly(d, pts, fill=fill)
        for i in range(1, 12):
            y = 330-height*i/12;off = dx*i/12
            d.line(p(x0+off+3, y, x0+base_w+off-3, y), fill=(160, 180, 210), width=1*S)
        return dx
    leaning(130, 40, 220, 8, PART)
    d.line(p(130, 330, 130, 100), fill=MUTED, width=2*S)
    d.arc(p(80, 280, 180, 380), start=-90, end=-82, fill=GOOD, width=4*S)
    label(d, 165, 60, '≈ 8°', GOOD, 18);mark(d, 240, 75, True)
    # Right: beyond ~45 degrees the overhang needs support.
    bed(d, 350, 600, 330)
    dx = leaning(370, 36, 125, 55, PART)
    for x in range(418, int(370+36+dx)-6, 15):
        top = 330-(x-406)/dx*125
        d.rectangle(p(x, top+6, x+8, 330), fill=SUPPORT)
    d.line(p(370, 330, 370+150, 330-150), fill=BAD, width=2*S)
    label(d, 532, 160, '45°', BAD, 16);mark(d, 590, 75, False)
    label(d, 165, 350, 'small lean: self-supporting');label(d, 475, 350, 'steep overhang: support needed')
    save(im, 'overhang_angle.png')


def bevel_steps():
    im, d = canvas();divider(d)
    def corner(x0, bevel, ok):
        # Ideal profile (dashed) and the stair-stepped printed result.
        layer = 14;top = 90;right = x0+200;bottom = 320
        steps = []
        y = top
        while y < top+bevel:
            inset = bevel-(y-top)
            steps.append((right-inset, y));y += layer
        pts = [(x0, bottom), (x0, top)]
        for i, (sx, sy) in enumerate(steps):
            pts += [(sx, sy), (sx, sy+layer)] if i else [(sx, sy), (sx, sy+layer)]
        pts += [(right, steps[-1][1]+layer if steps else top), (right, bottom)]
        poly(d, pts, fill=PART)
        for yy in range(top+layer, bottom, layer):
            # Layer lines stay inside the printed (stair-stepped) profile.
            edge = next((sx for sx, sy in steps if sy <= yy < sy+layer), right)
            d.line(p(x0+3, yy, edge-3, yy), fill=(160, 180, 210), width=1*S)
        d.line(p(right-bevel, top, right, top+bevel), fill=GOOD if ok else BAD, width=3*S)
        bed(d, x0-20, right+20, bottom)
        mark(d, x0+100, 50, ok)
    corner(60, 84, True);corner(370, 12, False)
    label(d, 160, 345, 'bevel ≫ layer height: visible');label(d, 470, 345, 'bevel ≈ one layer: lost')
    save(im, 'bevel_layer_steps.png')


def notch():
    im, d = canvas();divider(d)
    # Front views of the lip. Left: closed hole with a bridged roof that sags.
    bed(d, 40, 290, 320)
    poly(d, [(60, 320), (270, 320), (270, 180), (60, 180)])
    d.rectangle(p(135, 250, 195, 320), fill=BG)
    d.line(p(135, 250, 195, 250), fill=PART_EDGE, width=3*S)
    d.arc(p(135, 236, 195, 268), start=0, end=180, fill=BAD, width=4*S)
    mark(d, 165, 70, False);label(d, 165, 345, 'closed hole: bridged roof sags')
    # Right: notch open to the front and down to the bed — only vertical walls.
    bed(d, 350, 600, 320)
    poly(d, [(370, 320), (445, 320), (445, 180), (370, 180)])
    poly(d, [(505, 320), (580, 320), (580, 180), (505, 180)])
    d.line(p(475, 210, 475, 330), fill=(60, 60, 60), width=6*S)
    mark(d, 475, 70, True);label(d, 475, 345, 'open notch: no bridge')
    save(im, 'notch_vs_bridge.png')


if __name__ == '__main__':
    one_piece();overhang();bevel_steps();notch()
