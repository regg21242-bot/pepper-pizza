"""Extra sets and props: interiors (classroom, kitchen, bedroom), lantern, buoys A/B, wet footprints."""
import bpy, math, random
from mathutils import Vector
from .common import box, sphere, cyl, curve_obj, mesh_obj, empty, mat, lrgb, point_light, link, descendants, PI, rad
from .town import text_obj

WARM = (1.0, 0.62, 0.28)
CLASS = Vector((500.0, 500.0, 0.0))
KITCHEN = Vector((520.0, 500.0, 0.0))
BEDROOM = Vector((540.0, 500.0, 0.0))


def area_light(name, loc, rot, size, energy, color=(1, 0.95, 0.85)):
    d = bpy.data.lights.new(name, 'AREA')
    d.size = size
    d.energy = energy
    d.color = color
    o = bpy.data.objects.new(name, d)
    link(o)
    o.location = loc
    o.rotation_euler = rot
    return o


def room(name, c, wall, floor, w=7.0, d=5.0, h=3.3):
    r = empty(name, tuple(c))
    box(name + '_floor', (w, d + 3, 0.1), (0, -1.5, -0.05), floor, r, 0.0, rough=0.8)
    box(name + '_back', (w, 0.2, h), (0, d / 2, h / 2), wall, r, 0.0, rough=0.9)
    for sx in (-1, 1):
        box(name + '_side%d' % sx, (0.2, d + 3, h), (sx * w / 2, -1.5, h / 2), wall, r, 0.0, rough=0.9)
    box(name + '_ceil', (w, d + 3, 0.1), (0, -1.5, h + 0.05), (0.95, 0.95, 0.92), r, 0.0)
    box(name + '_skirt', (w, 0.05, 0.15), (0, d / 2 - 0.12, 0.08), (0.45, 0.3, 0.2), r, 0.0)
    return r


def build_interiors():
    I = {}
    # ---------------- classroom (daytime): blackboard with chalk drawings, desks
    r = room('class', CLASS, (0.95, 0.88, 0.62), (0.55, 0.42, 0.3))
    box('cl_board', (3.6, 0.08, 1.5), (0, 2.38, 1.75), (0.12, 0.32, 0.22), r, 0.02, rough=0.9)
    box('cl_frame', (3.8, 0.06, 1.7), (0, 2.42, 1.75), (0.5, 0.35, 0.2), r, 0.02)
    chalk = (0.95, 0.95, 0.92)
    text_obj('cl_t1', '2 + 2 = 4', (-0.9, 2.32, 2.2), 0.28, r, color=chalk)
    text_obj('cl_t2', 'LUNES', (-1.1, 2.32, 1.7), 0.22, r, color=chalk)
    # chalk smiley face (the board Nico talks to)
    fc = empty('cl_face', (0.9, 2.32, 1.75), r)
    pts = [(0.42 * math.cos(a), 0, 0.42 * math.sin(a)) for a in [k * 2 * PI / 28 for k in range(29)]]
    curve_obj('cl_face_c', pts, 0.015, chalk, fc, emit=0.3)
    for sx in (-0.14, 0.14):
        sphere('cl_face_e%.2f' % sx, 0.04, (sx, -0.01, 0.12), chalk, fc, emit=0.3, seg=10)
    pts = [(0.2 * math.cos(a), 0, -0.05 + 0.2 * math.sin(a)) for a in [rad(d) for d in range(200, 341, 10)]]
    curve_obj('cl_face_m', pts, 0.015, chalk, fc, emit=0.3)
    box('cl_tray', (3.4, 0.15, 0.05), (0, 2.3, 0.98), (0.5, 0.35, 0.2), r, 0.01)
    for k, (dx, dy) in enumerate([(-1.6, -0.2), (1.6, -0.2), (-1.6, -1.8), (1.6, -1.8), (0, -0.2)]):
        g = empty('desk%d' % k, (dx, dy, 0), r)
        box('dk_top%d' % k, (1.1, 0.6, 0.06), (0, 0, 0.72), (0.75, 0.55, 0.32), g, 0.01)
        for lx in (-0.5, 0.5):
            for ly in (-0.25, 0.25):
                box('dk_leg%d%.1f%.1f' % (k, lx, ly), (0.05, 0.05, 0.7), (lx, ly, 0.35), (0.3, 0.3, 0.32), g, 0.0)
    # window (daylight) on the left wall
    box('cl_win', (0.05, 1.6, 1.2), (-3.38, 0.5, 1.9), (0.75, 0.9, 1.0), r, 0.0, emit=3.0)
    I['class_lights'] = [area_light('cl_sun', CLASS + Vector((-2.5, 0.5, 2.6)), (0, rad(-60), 0), 2.0, 260, (1, 0.95, 0.85)),
                         area_light('cl_fill', CLASS + Vector((0, -3.5, 2.9)), (0, 0, 0), 4.0, 180, (1, 0.97, 0.9))]
    # ---------------- kitchen (night, warm): table, plate with tacos, glass
    r = room('kitchen', KITCHEN, (0.95, 0.75, 0.55), (0.6, 0.35, 0.25))
    for k in range(9):    # tile band
        box('kt_tile%d' % k, (0.7, 0.03, 0.35), (-2.8 + k * 0.7, 2.38, 1.2), (0.2, 0.45, 0.75) if k % 2 else (0.95, 0.95, 0.9), r, 0.01)
    box('kt_table', (1.8, 1.0, 0.07), (0, 0.4, 0.75), (0.55, 0.35, 0.2), r, 0.01)
    for lx in (-0.8, 0.8):
        for ly in (-0.4, 0.4):
            box('kt_leg%.1f%.1f' % (lx, ly), (0.07, 0.07, 0.72), (lx, 0.4 + ly, 0.37), (0.4, 0.25, 0.15), r, 0.0)
    cyl('kt_plate', 0.22, 0.03, (-0.3, 0.2, 0.8), (0.95, 0.95, 0.95), r, verts=24)
    for k in range(2):
        g = empty('kt_taco%d' % k, (-0.38 + k * 0.17, 0.2, 0.86), r)
        cyl('kt_tortilla%d' % k, 0.09, 0.14, (0, 0, 0), (0.95, 0.85, 0.55), g, rot=(PI / 2, 0, 0), verts=16, r2=0.09)
        box('kt_fill%d' % k, (0.1, 0.13, 0.04), (0, 0, 0.06), (0.85, 0.35, 0.2), g, 0.01)
    cyl('kt_glass', 0.05, 0.16, (0.25, 0.25, 0.87), (0.95, 0.92, 0.85), r, verts=16)
    box('kt_window', (1.2, 0.05, 1.0), (1.8, 2.37, 1.8), (0.1, 0.2, 0.45), r, 0.0, emit=1.0)
    cyl('kt_lampshade', 0.3, 0.3, (0, 0.4, 2.6), WARM, r, verts=20, r2=0.1, emit=2.0)
    I['kitchen_lights'] = [point_light('kt_lamp', KITCHEN + Vector((0, 0.4, 2.4)), (1.0, 0.75, 0.5), 220, 0.2),
                           area_light('kt_fill', KITCHEN + Vector((0, -3.5, 2.8)), (rad(20), 0, 0), 4.0, 60, (1, 0.85, 0.7))]
    # taco Nico holds (animated, follows his hand)
    I['taco_hand'] = empty('taco_hand')
    cyl('kt_handtaco', 0.09, 0.14, (0, 0, 0), (0.95, 0.85, 0.55), I['taco_hand'], rot=(PI / 2, 0, 0), verts=16)
    box('kt_handfill', (0.1, 0.13, 0.04), (0, 0, 0.06), (0.85, 0.35, 0.2), I['taco_hand'], 0.01)
    # ---------------- bedroom (night): bed, blanket, window with moonlight, little lamp
    r = room('bedroom', BEDROOM, (0.45, 0.6, 0.85), (0.45, 0.32, 0.25))
    box('bd_frame', (1.2, 2.3, 0.35), (0, 0.9, 0.25), (0.55, 0.35, 0.2), r, 0.03)
    box('bd_head', (1.2, 0.1, 1.0), (0, 2.05, 0.6), (0.55, 0.35, 0.2), r, 0.03)
    box('bd_matt', (1.1, 2.15, 0.2), (0, 0.9, 0.52), (0.95, 0.95, 0.95), r, 0.06)
    box('bd_pillow', (0.75, 0.38, 0.14), (0, 1.75, 0.68), (0.95, 0.95, 1.0), r, 0.06)
    I['blanket'] = box('bd_blanket', (1.16, 1.45, 0.22), (0, 0.42, 0.72), (0.95, 0.4, 0.2), r, 0.08)
    for k in range(4):
        box('bd_stripe%d' % k, (1.18, 0.1, 0.23), (0, -0.1 + k * 0.35, 0.72), (1.0, 0.85, 0.2), r, 0.02)
    box('bd_window', (1.3, 0.05, 1.1), (-1.6, 2.37, 1.8), (0.3, 0.5, 0.9), r, 0.0, emit=1.5)
    sphere('bd_moon', 0.14, (-1.3, 2.33, 2.05), (0.95, 0.95, 0.9), r, emit=4.0)
    box('bd_stand', (0.5, 0.45, 0.55), (0.95, 1.6, 0.27), (0.55, 0.35, 0.2), r, 0.02)
    cyl('bd_lamp', 0.13, 0.2, (0.95, 1.6, 0.7), WARM, r, r2=0.07, emit=3.0, verts=16)
    I['bed_lights'] = [area_light('bd_moonlight', BEDROOM + Vector((-1.6, 1.8, 2.0)), (rad(-60), 0, 0), 1.2, 60, (0.6, 0.75, 1.0)),
                       point_light('bd_lamplight', BEDROOM + Vector((0.95, 1.5, 1.0)), (1.0, 0.7, 0.45), 25, 0.1),
                       area_light('bd_fill', BEDROOM + Vector((0, -3.0, 2.8)), (rad(25), 0, 0), 4.0, 40, (0.55, 0.65, 1.0))]
    return I


def lantern(name):
    r = empty(name)
    m = mat((0.1, 0.1, 0.1), 0.5, metal=0.6)
    box(name + '_base', (0.18, 0.18, 0.04), (0, 0, 0.02), (0, 0, 0), r, 0.01, material=m)
    box(name + '_glass', (0.14, 0.14, 0.2), (0, 0, 0.14), WARM, r, 0.01, emit=9.0)
    box(name + '_top', (0.2, 0.2, 0.04), (0, 0, 0.26), (0, 0, 0), r, 0.01, material=m)
    curve_obj(name + '_handle', [(-0.07, 0, 0.27), (0, 0, 0.34), (0.07, 0, 0.27)], 0.008, (0.1, 0.1, 0.1), r)
    point_light(name + '_light', (0, 0, 0.16), (1.0, 0.65, 0.35), 45, 0.05, r)
    return r


FONT = '/tmp/claude-0/s/011755116558/scratchpad/fonts/Fredoka%5Bwdth,wght%5D.ttf'


def buoy(name, letter, color, sign_color):
    """floating buoy with a wide sign; `letter` is the full sign text (may contain a newline)"""
    r = empty(name)
    cyl(name + '_float', 0.55, 0.7, (0, 0, 0.2), color, r, verts=24, rough=0.5)
    cyl(name + '_band', 0.56, 0.18, (0, 0, 0.3), (0.95, 0.95, 0.95), r, verts=24)
    for k in range(4):
        a = k * PI / 2 + PI / 4
        box(name + '_bar%d' % k, (0.05, 0.05, 1.2), (0.3 * math.cos(a), 0.3 * math.sin(a), 1.15), (0.2, 0.2, 0.22), r, 0.0)
    box(name + '_ring', (0.7, 0.7, 0.05), (0, 0, 1.72), (0.2, 0.2, 0.22), r, 0.01)
    sphere(name + '_lamp', 0.1, (0, 0, 1.85), (1.0, 0.85, 0.5), r, emit=10.0, seg=12)
    # wide sign board facing -Y (two lines of text)
    box(name + '_sign', (1.7, 0.08, 0.95), (0, -0.36, 1.3), sign_color, r, 0.04)
    box(name + '_signb', (1.82, 0.06, 1.07), (0, -0.33, 1.3), (0.95, 0.95, 0.95), r, 0.03)
    lines = letter.split('\n')
    for i, ln in enumerate(lines):
        zz = 1.3 + (0.2 if len(lines) > 1 else 0) - 0.4 * i
        t = text_obj(name + '_txt%d' % i, ln, (0, -0.42, zz), 0.33, r, color=(1, 1, 1), emit=1.5)
        try:
            t.data.font = bpy.data.fonts.load(FONT, check_existing=True)
        except Exception as ex:
            print('font', ex)
    point_light(name + '_light', (0, -1.2, 1.4), (1.0, 0.85, 0.6), 40, 0.2, r)
    return r


def footprints(n=12):
    """wet footprints: clear glossy water films (no colour), slightly raised, catching the light"""
    wet = bpy.data.materials.new('wetprint')
    if wet.node_tree is None:
        wet.use_nodes = True
    b = wet.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = lrgb((0.9, 0.95, 1.0))
    b.inputs['Roughness'].default_value = 0.02
    b.inputs['Transmission Weight'].default_value = 1.0
    b.inputs['IOR'].default_value = 1.33
    b.inputs['Specular IOR Level'].default_value = 1.0
    b.inputs['Coat Weight'].default_value = 1.0
    b.inputs['Coat Roughness'].default_value = 0.0
    b.inputs['Emission Strength'].default_value = 0.0
    dark = bpy.data.materials.new('wetwood')       # wood darkened by the water under the film
    if dark.node_tree is None:
        dark.use_nodes = True
    db = dark.node_tree.nodes['Principled BSDF']
    db.inputs['Base Color'].default_value = lrgb((0.12, 0.08, 0.05))
    db.inputs['Roughness'].default_value = 0.15
    db.inputs['Alpha'].default_value = 0.55
    out = []
    for k in range(n):
        r = empty('fp%d' % k)
        box('fp_wsole%d' % k, (0.3, 0.46, 0.002), (0, 0, 0.001), (0, 0, 0), r, 0.0, material=dark)
        box('fp_wheel%d' % k, (0.26, 0.18, 0.002), (0, 0.34, 0.001), (0, 0, 0), r, 0.0, material=dark)
        box('fp_sole%d' % k, (0.28, 0.44, 0.014), (0, 0, 0.008), (0, 0, 0), r, 0.006, material=wet)
        box('fp_heel%d' % k, (0.24, 0.16, 0.014), (0, 0.34, 0.008), (0, 0, 0), r, 0.006, material=wet)
        for j in range(3):
            sphere('fp_drop%d_%d' % (k, j), 0.03, (0.2 * (j - 1), -0.32 - 0.05 * (j % 2), 0.008), (0, 0, 0), r, (1, 1, 0.25),
                   material=wet, seg=8)
        out.append(r)
    return out
