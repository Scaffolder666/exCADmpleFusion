"""Low-level Blender GPU and font drawing primitives for tutorial overlays."""
import math

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

INK = (.04, .04, .05, 1)
ACCENT = (.10, .46, .82, 1)
UI_BOOST = .87
_SHADER = None


def shader():
    global _SHADER
    if _SHADER is None:
        _SHADER = gpu.shader.from_builtin('UNIFORM_COLOR')
    return _SHADER


def measure(value, size):
    blf.size(0, max(6, size))
    return blf.dimensions(0, str(value))[0]


def font(x, y, value, size=12, color=(.93, .97, .99, 1)):
    blf.size(0, max(6, size))
    blf.color(0, *color)
    blf.position(0, x, y, 0)
    blf.draw(0, str(value))


def rect(x, y, w, h, color):
    vertices = [(x, y), (x+w, y), (x+w, y+h), (x, y),
                (x+w, y+h), (x, y+h)]
    batch = batch_for_shader(shader(), 'TRIS', {'pos': vertices})
    shader().bind()
    shader().uniform_float('color', color)
    batch.draw(shader())


def line(points, color):
    batch = batch_for_shader(shader(), 'LINES', {'pos': points})
    shader().bind()
    shader().uniform_float('color', color)
    batch.draw(shader())


def segments(points, color):
    if len(points) < 2:
        return
    pairs = [point for a, b in zip(points, points[1:]) for point in (a, b)]
    line(pairs, color)


def stroke(points, width, color):
    """A thick line through the points, round at its corners and ends."""
    corners, faces = [], []
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        long = math.hypot(bx - ax, by - ay)
        if long < .01:
            continue
        nx, ny = (ay - by) / long * width / 2, (bx - ax) / long * width / 2
        n = len(corners)
        corners += [(ax + nx, ay + ny), (ax - nx, ay - ny), (bx - nx, by - ny), (bx + nx, by + ny)]
        faces += [(n, n + 1, n + 2), (n, n + 2, n + 3)]
    for x, y in points:
        n = len(corners)
        corners += [(x + width / 2 * math.cos(i * math.tau / 10), y + width / 2 * math.sin(i * math.tau / 10)) for i in range(10)]
        faces += [(n, n + i, n + i + 1) for i in range(1, 9)]
    s = shader()
    s.bind()
    s.uniform_float('color', color)
    batch_for_shader(s, 'TRIS', {'pos': corners}, indices=faces).draw(s)


def disc(x, y, radius, color):
    segments([(x + radius*j/4*math.cos(i*math.tau/24),
               y + radius*j/4*math.sin(i*math.tau/24))
              for j in range(1, 5) for i in range(25)], color)


def dpi():
    try:
        return max(.5, float(bpy.context.preferences.system.ui_scale))
    except Exception:
        return 1.


def scale():
    return dpi() * UI_BOOST


def rounded_rect(x, y, w, h, radius, color):
    radius = max(0., min(radius, w/2, h/2))
    if radius < 1:
        return rect(x, y, w, h, color)
    vertices = []

    def quad(a, b, c, d):
        vertices.extend((a, b, c, a, c, d))

    quad((x+radius, y), (x+w-radius, y), (x+w-radius, y+h), (x+radius, y+h))
    quad((x, y+radius), (x+radius, y+radius), (x+radius, y+h-radius), (x, y+h-radius))
    quad((x+w-radius, y+radius), (x+w, y+radius), (x+w, y+h-radius), (x+w-radius, y+h-radius))
    for cx, cy, start in ((x+w-radius, y+h-radius, 0), (x+radius, y+h-radius, 90),
                          (x+radius, y+radius, 180), (x+w-radius, y+radius, 270)):
        for i in range(6):
            t0 = math.radians(start+i*15)
            t1 = math.radians(start+(i+1)*15)
            vertices.extend(((cx, cy), (cx+radius*math.cos(t0), cy+radius*math.sin(t0)),
                             (cx+radius*math.cos(t1), cy+radius*math.sin(t1))))
    batch = batch_for_shader(shader(), 'TRIS', {'pos': vertices})
    shader().bind()
    shader().uniform_float('color', color)
    batch.draw(shader())


def card(x, y, w, h, unit, fill=(1, 1, 1, 1), border=INK, radius=12, shadow=True, line_width=2):
    if shadow:
        rounded_rect(x+4*unit, y-5*unit, w, h, radius*unit, (0, 0, 0, .20))
    thickness = line_width * unit
    rounded_rect(x-thickness, y-thickness, w+2*thickness, h+2*thickness,
                 radius*unit+thickness, border)
    rounded_rect(x, y, w, h, radius*unit, fill)


def wrap_px(text, width, size, max_lines):
    words = str(text).split()
    lines = ['']
    for word in words:
        candidate = (lines[-1]+' '+word).strip()
        if lines[-1] and measure(candidate, size) > width:
            lines.append(word)
        else:
            lines[-1] = candidate
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip('.,;') + '…'
    return [line for line in lines if line]


def curved_arrow(points, unit, color):
    """Draw a thick arrow along a path of 2D points, its head on the last one."""
    path = [Vector(p) for p in points]
    head, tip = 22*unit, path[-1]
    body = [p for p in path[:-1] if (tip-p).length > head*.8]
    if len(body) < 2:
        return arrow(*path[0], *tip, unit, color)
    towards = (tip-body[-1]).normalized()
    body.append(tip-towards*head*.9)
    sides = []
    for a, b in zip([body[0]]+body[:-1], body[1:]+[tip]):
        d = (b-a).normalized()
        sides.append(Vector((-d.y, d.x))*3.2*unit)
    vertices = []
    for a, b, m, n in zip(body, body[1:], sides, sides[1:]):
        vertices += [tuple(a+m), tuple(a-m), tuple(b+n), tuple(a-m), tuple(b-n), tuple(b+n)]
    base, across = tip-towards*head, Vector((-towards.y, towards.x))*13*unit
    vertices += [tuple(tip), tuple(base+across), tuple(base-across)]
    batch = batch_for_shader(shader(), 'TRIS', {'pos': vertices})
    shader().bind()
    shader().uniform_float('color', color)
    batch.draw(shader())


def arrow(ax, ay, bx, by, unit, color):
    """Draw a thick 2D arrow whose head touches the target."""
    direction = Vector((bx-ax, by-ay))
    if direction.length < 8*unit:
        return
    direction.normalize()
    normal = Vector((-direction.y, direction.x))
    width, head = 3.2*unit, 22*unit
    tip = Vector((bx, by))
    base = tip-direction*head
    start = Vector((ax, ay))
    vertices = [tuple(start+normal*width), tuple(start-normal*width), tuple(base+normal*width),
                tuple(start-normal*width), tuple(base-normal*width), tuple(base+normal*width),
                tuple(tip), tuple(base+normal*13*unit), tuple(base-normal*13*unit)]
    batch = batch_for_shader(shader(), 'TRIS', {'pos': vertices})
    shader().bind()
    shader().uniform_float('color', color)
    batch.draw(shader())


def keycap_width(label, unit):
    return max(34*unit, measure(label, round(18*unit))+22*unit)


def keycap(x, y, label, pressed=False, unit=None):
    """Draw one keyboard key badge."""
    unit = unit or scale()
    size = round(18*unit)
    width = keycap_width(label, unit)
    height = 32*unit
    dy = -3*unit if pressed else 0
    if not pressed:
        rounded_rect(x, y-4*unit, width, height, 6*unit, INK)
    rounded_rect(x-2*unit, y+dy-2*unit, width+4*unit, height+4*unit, 7*unit, INK)
    rounded_rect(x, y+dy, width, height, 6*unit, ACCENT if pressed else (1, 1, 1, 1))
    font(x+(width-measure(label, size))/2, y+dy+(height-size)/2+2*unit,
         label, size, (1, 1, 1, 1) if pressed else INK)
    return width
