# Blender (bpy) scene builder + shot director for the "growing puppy" short.
# Usage: python3 scene.py --res 720 --samples 16 [--shots 1a,2a] [--stills] [--out DIR]
import bpy, math, sys, os, json, random
from mathutils import Vector, Euler, Matrix

ARGS = sys.argv[1:]
def arg(name, default=None):
    if name in ARGS:
        i = ARGS.index(name)
        return ARGS[i + 1] if i + 1 < len(ARGS) and not ARGS[i + 1].startswith('--') else True
    return default

RES = int(arg('--res', 720))
SAMPLES = int(arg('--samples', 16))
SHOTS_SEL = arg('--shots', None)
STILLS = bool(arg('--stills', False))
STILL_POS = arg('--pos', '0.5')
OUT = arg('--out', '/tmp/claude-0/s/011755116558/scratchpad/short/frames')
FPS = 30
PI = math.pi
rad = math.radians

# ---------------------------------------------------------------- reset
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
SC = bpy.context.scene
COL = SC.collection

# ---------------------------------------------------------------- helpers
def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

_mats = {}
def mat(rgb, rough=0.5, emit=0.0, spec=0.35):
    key = (tuple(rgb), rough, emit, spec)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new('m%d' % len(_mats))
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    col = (lin(rgb[0]), lin(rgb[1]), lin(rgb[2]), 1)
    b.inputs['Base Color'].default_value = col
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    if emit:
        b.inputs['Emission Color'].default_value = col
        b.inputs['Emission Strength'].default_value = emit
    _mats[key] = m
    return m

def link(o, parent=None):
    if o.name not in COL.objects:
        COL.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o

def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.2
    link(o, parent)
    o.location = loc
    return o

def box(name, size, loc, color, parent=None, bevel=0.05, rough=0.5, emit=0.0, rot=(0, 0, 0)):
    sx, sy, sz = [s / 2 for s in size]
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
         (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    o = bpy.data.objects.new(name, me)
    link(o, parent)
    o.location = loc
    o.rotation_euler = rot
    me.materials.append(mat(color, rough, emit))
    if bevel > 0:
        bw = min(bevel, 0.45 * min(size))
        md = o.modifiers.new('bev', 'BEVEL')
        md.width = bw
        md.segments = 3
        md.limit_method = 'NONE'
        md.harden_normals = True
        for p in me.polygons:
            p.use_smooth = True
    return o

def sphere(name, rad_, loc, color, parent=None, scale=(1, 1, 1), rough=0.45, emit=0.0, seg=24):
    me = bpy.data.meshes.new(name)
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=rad_)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    link(o, parent)
    o.location = loc
    o.scale = scale
    me.materials.append(mat(color, rough, emit))
    return o

def cyl(name, r, depth, loc, color, parent=None, rot=(0, 0, 0), verts=32, rough=0.5, emit=0.0, bevel=0.0, r2=None):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts,
                          radius1=r, radius2=r if r2 is None else r2, depth=depth)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    link(o, parent)
    o.location = loc
    o.rotation_euler = rot
    me.materials.append(mat(color, rough, emit))
    if bevel > 0:
        md = o.modifiers.new('bev', 'BEVEL')
        md.width = bevel
        md.segments = 3
        md.limit_method = 'ANGLE'
        md.angle_limit = rad(50)
        md.harden_normals = True
        for p in me.polygons:
            p.use_smooth = True
    else:
        for p in me.polygons:
            if len(p.vertices) == 4:
                p.use_smooth = True
    return o

def curve_obj(name, pts, depth, color, parent=None, loc=(0, 0, 0), taper=None):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = depth
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1)
        if taper:
            sp.points[i].radius = taper[i]
    o = bpy.data.objects.new(name, cu)
    link(o, parent)
    o.location = loc
    cu.materials.append(mat(color, 0.4))
    return o

def mesh_obj(name, verts, faces, color, parent=None, loc=(0, 0, 0), smooth=False, rough=0.5, emit=0.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    link(o, parent)
    o.location = loc
    me.materials.append(mat(color, rough, emit))
    return o

# ---------------------------------------------------------------- colors (sRGB)
GRASS = (0.30, 0.82, 0.22)
ROAD = (0.33, 0.34, 0.38)
WALK = (0.86, 0.85, 0.82)
WHITE = (1, 1, 1)
BLACK = (0.02, 0.02, 0.03)

# ---------------------------------------------------------------- world / sky
def build_world():
    w = bpy.data.worlds.new('sky')
    SC.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    bg = nt.nodes.new('ShaderNodeBackground')
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = (lin(0.62), lin(0.88), lin(1.0), 1)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (lin(0.22), lin(0.60), lin(1.0), 1)
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])

def tree(name, x, y, s=1.0, color=(0.2, 0.7, 0.2)):
    r = empty(name, (x, y, 0))
    box(name + 't', (0.5 * s, 0.5 * s, 2.0 * s), (0, 0, 1.0 * s), (0.55, 0.33, 0.15), r, 0.05)
    box(name + 'c1', (2.4 * s, 2.4 * s, 1.8 * s), (0, 0, 2.6 * s), color, r, 0.35 * s)
    box(name + 'c2', (1.6 * s, 1.6 * s, 1.2 * s), (0, 0, 3.8 * s), color, r, 0.3 * s)
    return r

def house(name, x, y, rotz, wall, roof, door_col, front_hole=False):
    r = empty(name, (x, y, 0))
    r.rotation_euler = (0, 0, rotz)
    W, Dp, H = 7.0, 5.0, 3.6
    # front wall (y = 0 .. 0.25)
    if front_hole:
        box(name + 'fl', (2.95, 0.25, H), (-2.025, 0.125, H / 2), wall, r, 0.03)
        box(name + 'fr', (2.95, 0.25, H), (2.025, 0.125, H / 2), wall, r, 0.03)
        box(name + 'ft', (1.1, 0.25, H - 2.2), (0, 0.125, 2.2 + (H - 2.2) / 2), wall, r, 0.03)
        # door frame trims
        box(name + 'tr1', (0.12, 0.08, 2.3), (-0.61, -0.02, 1.15), WHITE, r, 0.02)
        box(name + 'tr2', (0.12, 0.08, 2.3), (0.61, -0.02, 1.15), WHITE, r, 0.02)
        box(name + 'tr3', (1.34, 0.08, 0.12), (0, -0.02, 2.26), WHITE, r, 0.02)
        hinge = empty(name + 'hinge', (-0.55, -0.06, 0), r)
        hinge.rotation_euler = (0, 0, rad(-105))
        box(name + 'door', (1.08, 0.08, 2.17), (0.54, 0, 1.09), door_col, hinge, 0.03)
        sphere(name + 'knob', 0.06, (0.92, -0.07, 1.05), (1, 0.85, 0.2), hinge)
        # dark interior back so the door hole reads well
        box(name + 'in', (6.4, 0.1, H), (0, 4.6, H / 2), (0.55, 0.5, 0.6), r, 0)
        box(name + 'floor', (6.5, 4.6, 0.05), (0, 2.5, 0.03), (0.75, 0.55, 0.35), r, 0)
    else:
        box(name + 'f', (W, 0.25, H), (0, 0.125, H / 2), wall, r, 0.03)
        box(name + 'door', (1.1, 0.08, 2.2), (0, -0.02, 1.1), door_col, r, 0.03)
        sphere(name + 'knob', 0.06, (0.38, -0.08, 1.05), (1, 0.85, 0.2), r)
    box(name + 'b', (W, 0.25, H), (0, Dp - 0.125, H / 2), wall, r, 0.03)
    box(name + 'l', (0.25, Dp, H), (-W / 2 + 0.125, Dp / 2, H / 2), wall, r, 0.03)
    box(name + 'r', (0.25, Dp, H), (W / 2 - 0.125, Dp / 2, H / 2), wall, r, 0.03)
    # roof prism (gable along X)
    ov = 0.35
    xs = W / 2 + ov
    v = [(-xs, -ov, H), (xs, -ov, H), (xs, Dp + ov, H), (-xs, Dp + ov, H), (-xs, Dp / 2, H + 2.0), (xs, Dp / 2, H + 2.0)]
    f = [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)]
    mesh_obj(name + 'roof', v, f, roof, r)
    box(name + 'chim', (0.6, 0.6, 1.4), (2.0, Dp / 2 + 0.8, H + 1.6), (0.85, 0.45, 0.35), r, 0.04)
    # windows
    for sx in (-2.1, 2.1):
        box(name + 'w%d' % sx, (1.2, 0.06, 1.0), (sx, -0.02, 2.0), (0.55, 0.9, 1.0), r, 0.02, rough=0.15)
        box(name + 'wf1%d' % sx, (1.36, 0.1, 0.1), (sx, -0.04, 2.55), WHITE, r, 0.02)
        box(name + 'wf2%d' % sx, (1.36, 0.1, 0.1), (sx, -0.04, 1.45), WHITE, r, 0.02)
        box(name + 'wf3%d' % sx, (0.1, 0.1, 1.1), (sx - 0.63, -0.04, 2.0), WHITE, r, 0.02)
        box(name + 'wf4%d' % sx, (0.1, 0.1, 1.1), (sx + 0.63, -0.04, 2.0), WHITE, r, 0.02)
        box(name + 'wf5%d' % sx, (0.06, 0.1, 1.0), (sx, -0.04, 2.0), WHITE, r, 0.01)
        box(name + 'wb%d' % sx, (1.5, 0.3, 0.12), (sx, -0.12, 1.4), WHITE, r, 0.02)
        for k in range(4):
            sphere(name + 'fl%d%d' % (sx, k), 0.09, (sx - 0.5 + k * 0.33, -0.15, 1.52),
                   [(1, 0.3, 0.5), (1, 0.85, 0.1), (0.7, 0.3, 1), (1, 0.5, 0.1)][k], r)
    box(name + 'step', (1.6, 0.8, 0.12), (0, -0.4, 0.06), (0.8, 0.8, 0.8), r, 0.03)
    return r

def build_set():
    box('ground', (300, 300, 1), (0, 0, -0.5), GRASS, None, 0, rough=0.9)
    # street along X
    box('road', (300, 5, 0.04), (0, -9.5, 0.0), ROAD, None, 0, rough=0.8)
    for i in range(-40, 41):
        box('dash%d' % i, (1.6, 0.18, 0.05), (i * 3.2, -9.5, 0.006), (1, 0.95, 0.6), None, 0)
    box('walk1', (300, 1.0, 0.1), (0, -6.5, 0.0), WALK, None, 0.02)
    box('walk2', (300, 1.0, 0.1), (0, -12.5, 0.0), WALK, None, 0.02)
    box('curb1', (300, 0.15, 0.14), (0, -7.05, 0.0), (0.7, 0.7, 0.72), None, 0.02)
    box('curb2', (300, 0.15, 0.14), (0, -11.95, 0.0), (0.7, 0.7, 0.72), None, 0.02)
    # path to door
    for k in range(5):
        box('path%d' % k, (1.0, 0.8, 0.06), (0, -1.2 - k * 1.0, 0.0), (0.92, 0.88, 0.8), None, 0.03)
    house('home', 0, 0, 0, (0.55, 0.82, 1.0), (1.0, 0.25, 0.2), (1.0, 0.55, 0.1), True)
    house('nbL', -13, 0, 0, (1.0, 0.75, 0.85), (0.3, 0.45, 1.0), (0.4, 0.75, 0.3))
    house('ac1', -8, -16, PI, (0.6, 1.0, 0.75), (1.0, 0.55, 0.1), (0.95, 0.3, 0.4))
    house('ac2', 2, -16, PI, (1.0, 0.95, 0.55), (0.55, 0.35, 0.9), (0.2, 0.6, 1.0))
    house('ac3', 12, -16, PI, (1.0, 0.7, 0.55), (0.2, 0.7, 0.6), (1.0, 0.85, 0.2))
    house('ac4', 22, -16, PI, (0.8, 0.8, 1.0), (1.0, 0.3, 0.45), (0.5, 0.8, 0.2))
    # bushes near home
    for i, (x, y) in enumerate([(-3.0, -0.6), (3.0, -0.6), (-4.2, -0.5), (4.3, -0.4)]):
        box('bush%d' % i, (0.9, 0.9, 0.8), (x, y, 0.4), (0.15, 0.62, 0.2), None, 0.3)
    # flowers in yard corners
    random.seed(4)
    for i in range(26):
        x = random.choice([-1, 1]) * random.uniform(5.2, 6.8)
        y = random.uniform(-5.6, -1.2)
        c = random.choice([(1, 0.3, 0.5), (1, 0.85, 0.1), (0.7, 0.4, 1), (1, 1, 1), (1, 0.5, 0.15)])
        box('stem%d' % i, (0.05, 0.05, 0.35), (x, y, 0.17), (0.2, 0.6, 0.2), None, 0)
        sphere('flw%d' % i, 0.11, (x, y, 0.38), c)
    # trees (kept clear of the action areas)
    for i, (x, y, s) in enumerate([(-6.5, 3.5, 1.0), (-8, 9, 1.2), (6.3, 10.5, 1.1), (-17, -4, 1.0),
                                   (22, 4, 1.3), (25, -4, 1.1), (19, 9, 1.0), (-4, 13, 1.2),
                                   (-21, 6, 1.2), (-3, -19.5, 0.9), (7, -19.5, 1.0), (17, -19.5, 0.9),
                                   (30, 8, 1.4), (-28, -3, 1.3)]):
        tree('tree%d' % i, x, y, s, [(0.2, 0.72, 0.2), (0.35, 0.8, 0.15), (0.15, 0.65, 0.3)][i % 3])
    # far hills and clouds
    for i, (x, y, r, sz) in enumerate([(-60, 90, 40, 0.35), (10, 110, 55, 0.3), (80, 95, 45, 0.35),
                                       (-50, -100, 45, 0.3), (40, -110, 55, 0.3), (120, -10, 50, 0.3),
                                       (-120, 0, 50, 0.3)]):
        sphere('hill%d' % i, r, (x, y, -r * 0.1), (0.35, 0.78, 0.3), None, (1, 1, sz), rough=0.9)
    random.seed(7)
    for i, (x, y, z) in enumerate([(-25, 70, 30), (20, 80, 36), (55, 70, 28), (-10, 90, 45),
                                   (-30, -70, 30), (20, -80, 36), (55, -60, 26), (70, 10, 30), (-70, -10, 32)]):
        c = empty('cloud%d' % i, (x, y, z))
        for k in range(5):
            sphere('cl%d_%d' % (i, k), random.uniform(3, 5), (random.uniform(-6, 6), random.uniform(-1, 1), random.uniform(-1, 1.5)),
                   (1, 1, 1), c, (1, 0.8, 0.8), rough=1.0, emit=0.3)

# ---------------------------------------------------------------- characters
class Biped:
    def __init__(self, p, head_col, shirt, pants, hair=None, cap=None, arm_col=None):
        self.p = p
        arm_col = arm_col or head_col
        self.root = empty(p + 'root')
        R = self.root
        self.legN = empty(p + 'legN', (-0.225, 0, 0.92), R)
        self.legP = empty(p + 'legP', (0.225, 0, 0.92), R)
        for lg in (self.legN, self.legP):
            box(lg.name + 'm', (0.43, 0.43, 0.9), (0, 0, -0.46), pants, lg, 0.06)
        box(p + 'torso', (0.9, 0.45, 0.9), (0, 0, 1.36), shirt, R, 0.07)
        self.armN = empty(p + 'armN', (-0.67, 0, 1.70), R)
        self.armP = empty(p + 'armP', (0.67, 0, 1.70), R)
        for a in (self.armN, self.armP):
            box(a.name + 'm', (0.42, 0.42, 0.88), (0, 0, -0.36), arm_col, a, 0.07)
        self.head = empty(p + 'head', (0, 0, 1.81), R)
        H = self.head
        box(p + 'headm', (0.62, 0.56, 0.56), (0, 0, 0.29), head_col, H, 0.16)
        # face (front is -Y)
        self.eyes = empty(p + 'eyes', (0, -0.27, 0.36), H)
        for sx in (-0.13, 0.13):
            sphere(p + 'eye%.2f' % sx, 1, (sx, 0, 0), BLACK, self.eyes, (0.055, 0.03, 0.085), rough=0.2)
            sphere(p + 'hl%.2f' % sx, 0.022, (sx + 0.02, -0.025, 0.035), WHITE, self.eyes, rough=0.2, emit=0.5)
        for sx in (-0.2, 0.2):
            sphere(p + 'ck%.2f' % sx, 1, (sx, -0.27, 0.21), (1, 0.55, 0.6), H, (0.055, 0.015, 0.035))
        pts = [(0.11 * math.cos(a), 0, 0.11 * math.sin(a)) for a in [rad(d) for d in range(200, 341, 10)]]
        self.smile = curve_obj(p + 'smile', pts, 0.02, BLACK, H, (0, -0.285, 0.25))
        self.open = empty(p + 'open', (0, -0.275, 0.17), H)
        sphere(p + 'mo', 1, (0, 0, 0), (0.45, 0.05, 0.1), self.open, (0.1, 0.02, 0.075))
        sphere(p + 'mt', 1, (0, -0.012, -0.035), (1, 0.45, 0.55), self.open, (0.06, 0.015, 0.03))
        if hair:
            box(p + 'hair1', (0.68, 0.62, 0.16), (0, 0.0, 0.61), hair, H, 0.06)
            box(p + 'hair2', (0.68, 0.16, 0.42), (0, 0.27, 0.42), hair, H, 0.06)
            box(p + 'hair3', (0.3, 0.3, 0.3), (0, 0.38, 0.5), hair, H, 0.1)
        if cap:
            box(p + 'cap1', (0.66, 0.6, 0.2), (0, 0.0, 0.62), cap, H, 0.08)
            box(p + 'cap2', (0.5, 0.25, 0.05), (0, -0.38, 0.56), cap, H, 0.02)

    def pose(self, loc=(0, 0, 0), rotz=0.0, armN=(0, 0, 0), armP=(0, 0, 0), legN=(0, 0, 0), legP=(0, 0, 0),
             head=(0, 0, 0), mouth='smile', blink=0.0, lean=(0, 0), squash=1.0):
        self.root.location = loc
        self.root.rotation_euler = (lean[0], lean[1], rotz)
        self.root.scale = (1 / math.sqrt(squash), 1 / math.sqrt(squash), squash)
        self.armN.rotation_euler = armN
        self.armP.rotation_euler = armP
        self.legN.rotation_euler = legN
        self.legP.rotation_euler = legP
        self.head.rotation_euler = head
        o = 1.0 if mouth == 'open' else 0.0
        self.smile.scale = (1 - o, 1 - o, 1 - o)
        self.open.scale = (o, o, o)
        self.eyes.scale = (1, 1, max(0.12, 1 - blink))

    def hide(self):
        self.root.location = (0, 0, -200)

    def nodes(self):
        return [self.root, self.armN, self.armP, self.legN, self.legP, self.head, self.smile, self.open, self.eyes]

    def hand(self, side, local=(0, 0, -0.84)):
        a = self.armP if side == 'P' else self.armN
        return a.matrix_world @ Vector(local)


class Dog:
    BODY = (0.86, 0.62, 0.36)
    DARK = (0.58, 0.36, 0.2)
    CREAM = (1.0, 0.9, 0.72)

    def __init__(self):
        B, D, C = self.BODY, self.DARK, self.CREAM
        self.root = empty('dog_root')
        R = self.root
        self.legs = []
        for (x, y) in [(-0.17, -0.33), (0.17, -0.33), (-0.17, 0.33), (0.17, 0.33)]:
            lp = empty('dleg%.2f%.2f' % (x, y), (x, y, 0.36), R)
            box(lp.name + 'm', (0.16, 0.16, 0.34), (0, 0, -0.17), B, lp, 0.04)
            box(lp.name + 'p', (0.18, 0.2, 0.07), (0, -0.01, -0.325), C, lp, 0.025)
            self.legs.append(lp)
        box('dbody', (0.5, 0.95, 0.42), (0, 0, 0.53), B, R, 0.08)
        box('dchest', (0.3, 0.06, 0.26), (0, -0.475, 0.5), C, R, 0.03)
        box('dneck', (0.3, 0.26, 0.28), (0, -0.44, 0.76), B, R, 0.05)
        box('dcollar', (0.36, 0.3, 0.08), (0, -0.44, 0.74), (0.95, 0.08, 0.1), R, 0.03)
        cyl('dtag', 0.045, 0.02, (0, -0.6, 0.69), (1, 0.82, 0.15), R, rot=(PI / 2, 0, 0), rough=0.25)
        self.tail = empty('dtail', (0, 0.47, 0.66), R)
        box('dtailm', (0.09, 0.09, 0.32), (0, 0, 0.15), B, self.tail, 0.035)
        # head pivot (neck)
        self.head = empty('dhead', (0, -0.42, 0.78), R)
        Hp = Vector((0, -0.42, 0.78))
        def hl(v):
            return tuple(Vector(v) - Hp)
        H = self.head
        box('dheadm', (0.5, 0.45, 0.45), hl((0, -0.6, 0.92)), B, H, 0.1)
        box('dsnout', (0.3, 0.2, 0.19), hl((0, -0.88, 0.84)), C, H, 0.06)
        box('dnose', (0.12, 0.05, 0.07), hl((0, -0.985, 0.9)), BLACK, H, 0.025)
        sphere('dnosehl', 0.012, hl((0.02, -1.012, 0.915)), WHITE, H, emit=0.5)
        pts = [(0.05 * math.cos(a), 0, 0.05 * math.sin(a)) for a in [rad(d) for d in range(200, 341, 14)]]
        curve_obj('dsmile', pts, 0.009, BLACK, H, hl((0, -0.983, 0.815)))
        self.eyes = empty('deyes', hl((0, -0.826, 1.0)), H)
        for sx in (-0.11, 0.11):
            sphere('deye%.2f' % sx, 1, (sx, 0, 0), BLACK, self.eyes, (0.048, 0.025, 0.065), rough=0.2)
            sphere('dhl%.2f' % sx, 0.016, (sx + 0.016, -0.022, 0.028), WHITE, self.eyes, emit=0.5)
        self.ears = []
        for sx in (-1, 1):
            ep = empty('dear%d' % sx, hl((sx * 0.285, -0.58, 1.1)), H)
            box('dearm%d' % sx, (0.08, 0.22, 0.34), (0, 0, -0.16), D, ep, 0.035)
            self.ears.append(ep)
        # tongue (pivot at the front-bottom of the snout, extends along -Y)
        self.tongue = empty('dtongue', hl((0, -0.95, 0.765)), H)
        box('dtonguem', (0.12, 0.2, 0.035), (0, -0.1, 0), (1, 0.42, 0.55), self.tongue, 0.015)

    def set(self, loc=(0, 0, 0), rotz=0.0, s=1.0, pitch=0.0, head=(0, 0, 0), wag=0.0, walk=None, walk_amp=0.45,
            tongue=0.0, tongue_len=1.0, tongue_rot=rad(60), ears=0.0, blink=0.0, squash=0.0, legs=None):
        self.root.location = loc
        self.root.rotation_euler = (pitch, 0, rotz)
        self.root.scale = (s * (1 + squash * 0.5), s * (1 + squash * 0.5), s * (1 - squash))
        self.head.rotation_euler = head
        self.tail.rotation_euler = (rad(-40), wag, 0)
        for i, lp in enumerate(self.legs):
            if legs is not None:
                lp.rotation_euler = legs[i]
            elif walk is not None:
                ph = walk + (0 if i in (0, 3) else PI)
                lp.rotation_euler = (walk_amp * math.sin(ph), 0, 0)
            else:
                lp.rotation_euler = (0, 0, 0)
        for k, ep in enumerate(self.ears):
            sx = -1 if k == 0 else 1
            ep.rotation_euler = (0, sx * (0.08 + ears), 0)
        self.tongue.scale = (tongue, tongue * tongue_len, tongue)
        self.tongue.rotation_euler = (tongue_rot, 0, 0)
        self.eyes.scale = (1, 1, max(0.12, 1 - blink))

    def hide(self):
        self.root.location = (0, 0, -300)

    def nodes(self):
        return [self.root, self.head, self.tail, self.tongue, self.eyes] + self.legs + self.ears

    def snout_world(self):
        return self.head.matrix_world @ (Vector((0, -0.97, 0.80)) - Vector((0, -0.42, 0.78)))

# ---------------------------------------------------------------- props (no faces on food/objects)
def build_props():
    P = {}
    r = P['cookie'] = empty('cookie')
    cyl('cookiem', 0.16, 0.05, (0, 0, 0), (0.85, 0.6, 0.3), r, bevel=0.015)
    random.seed(2)
    for k in range(7):
        a = random.uniform(0, 2 * PI); d = random.uniform(0.02, 0.11)
        box('chip%d' % k, (0.04, 0.04, 0.03), (d * math.cos(a), d * math.sin(a), 0.03), (0.35, 0.18, 0.08), r, 0.01)
    r = P['apple'] = empty('apple')
    sphere('applem', 0.15, (0, 0, 0), (0.95, 0.1, 0.12), r, (1, 1, 0.9), rough=0.3)
    cyl('applest', 0.015, 0.09, (0, 0, 0.16), (0.45, 0.25, 0.1), r)
    sphere('appleleaf', 1, (0.05, 0, 0.17), (0.25, 0.75, 0.2), r, (0.06, 0.02, 0.03))
    r = P['pizza'] = empty('pizza')
    mesh_obj('pizzam', [(-0.3, 0.0, 0), (0.3, 0.0, 0), (0, -0.6, 0), (-0.3, 0.0, 0.05), (0.3, 0.0, 0.05), (0, -0.6, 0.05)],
             [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)], (1.0, 0.8, 0.2), r, (0, 0, -0.025))
    box('crust', (0.66, 0.12, 0.1), (0, 0.03, 0.0), (0.85, 0.55, 0.25), r, 0.04)
    for k, (x, y) in enumerate([(-0.1, -0.12), (0.1, -0.15), (0.0, -0.33)]):
        cyl('pep%d' % k, 0.06, 0.015, (x, y, 0.032), (0.85, 0.12, 0.1), r)
    r = P['cake'] = empty('cake')
    cyl('cplate', 1.2, 0.08, (0, 0, 0.04), WHITE, r, bevel=0.02)
    cyl('ct1', 1.0, 0.6, (0, 0, 0.38), (1.0, 0.55, 0.75), r, bevel=0.05)
    cyl('ct2', 0.75, 0.5, (0, 0, 0.93), WHITE, r, bevel=0.05)
    cyl('ct3', 0.5, 0.4, (0, 0, 1.38), (1.0, 0.55, 0.75), r, bevel=0.05)
    for k in range(8):
        a = k * 2 * PI / 8
        sphere('cdot%d' % k, 0.09, (0.98 * math.cos(a), 0.98 * math.sin(a), 0.62), (0.6, 0.35, 1.0), r)
        sphere('cdob%d' % k, 0.07, (0.74 * math.cos(a + 0.4), 0.74 * math.sin(a + 0.4), 1.15), (1, 0.85, 0.15), r)
    for k in range(5):
        a = k * 2 * PI / 5
        sphere('cher%d' % k, 0.08, (0.35 * math.cos(a), 0.35 * math.sin(a), 1.64), (0.9, 0.05, 0.15), r, rough=0.2)
    for k, (x, y) in enumerate([(-0.15, 0.1), (0.15, 0.1), (0, -0.15)]):
        cyl('cand%d' % k, 0.04, 0.3, (x, y, 1.73), [(0.3, 0.7, 1), (1, 0.85, 0.2), (0.4, 0.9, 0.4)][k], r)
        sphere('flame%d' % k, 1, (x, y, 1.93), (1, 0.7, 0.1), r, (0.04, 0.04, 0.07), emit=4)
    r = P['banana'] = empty('banana')
    pts = [(0.22 * math.sin(a), 0, 0.22 * (1 - math.cos(a)) - 0.05) for a in [rad(d) for d in range(-60, 61, 12)]]
    tap = [0.45, 0.75, 0.9, 1, 1, 1, 1, 1, 0.9, 0.75, 0.45]
    curve_obj('bananam', pts, 0.06, (1.0, 0.85, 0.1), r, taper=tap)
    sphere('bantip1', 0.022, (pts[0][0], 0, pts[0][2]), (0.4, 0.25, 0.1), r)
    cyl('banstem', 0.02, 0.07, (pts[-1][0] + 0.02, 0, pts[-1][2] + 0.02), (0.45, 0.4, 0.1), r, rot=(0, rad(-60), 0))
    r = P['melon'] = empty('melon')
    m = sphere('melonm', 1, (0, 0, 0), (0.2, 0.7, 0.2), r, (0.34, 0.26, 0.26), rough=0.3)
    # stripes material
    sm = bpy.data.materials.new('melon_stripes')
    sm.use_nodes = True
    nt = sm.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = 0.3
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    at = nt.nodes.new('ShaderNodeMath'); at.operation = 'ARCTAN2'
    mu = nt.nodes.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = 7
    si = nt.nodes.new('ShaderNodeMath'); si.operation = 'SINE'
    gt = nt.nodes.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.25
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    mx.inputs[6].default_value = (lin(0.35), lin(0.8), lin(0.25), 1)
    mx.inputs[7].default_value = (lin(0.05), lin(0.38), lin(0.1), 1)
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    nt.links.new(sep.outputs['Z'], at.inputs[0]); nt.links.new(sep.outputs['Y'], at.inputs[1])
    nt.links.new(at.outputs[0], mu.inputs[0]); nt.links.new(mu.outputs[0], si.inputs[0])
    nt.links.new(si.outputs[0], gt.inputs[0]); nt.links.new(gt.outputs[0], mx.inputs[0])
    nt.links.new(mx.outputs[2], bsdf.inputs['Base Color'])
    m.data.materials[0] = sm
    # FX: puff + stars
    fx = P['fx'] = empty('fx')
    P['puffs'] = []
    P['stars'] = []
    random.seed(11)
    for k in range(9):
        a = k * 2 * PI / 9 + random.uniform(-0.2, 0.2)
        d = Vector((math.cos(a), -0.35, math.sin(a) * 0.8 + 0.2)).normalized()
        o = sphere('puff%d' % k, 1, (0, 0, 0), WHITE, fx, rough=1.0, emit=0.6)
        P['puffs'].append((o, d))
    sv = []
    for i in range(8):
        a = i * PI / 4
        rr = 1.0 if i % 2 == 0 else 0.32
        sv.append((rr * math.cos(a), 0, rr * math.sin(a)))
    sv += [(0, -0.18, 0), (0, 0.18, 0)]
    sf = [(i, (i + 1) % 8, 8) for i in range(8)] + [((i + 1) % 8, i, 9) for i in range(8)]
    cols = [(1, 0.9, 0.1), (1, 1, 1), (1, 0.5, 0.8), (0.5, 0.9, 1), (1, 0.7, 0.2)]
    for k in range(14):
        a = k * 2 * PI / 14 + random.uniform(-0.15, 0.15)
        d = Vector((math.cos(a), -0.2, math.sin(a))).normalized()
        o = mesh_obj('star%d' % k, sv, sf, cols[k % 5], fx, emit=2.5)
        P['stars'].append((o, d, random.uniform(0.7, 1.3), random.uniform(-3, 3)))
    # hearts
    P['hearts'] = []
    for k in range(6):
        h = empty('heart%d' % k)
        c = (1, 0.25, 0.45)
        sphere('hA%d' % k, 0.3, (-0.2, 0, 0.12), c, h, (1, 0.6, 1), emit=0.6)
        sphere('hB%d' % k, 0.3, (0.2, 0, 0.12), c, h, (1, 0.6, 1), emit=0.6)
        box('hC%d' % k, (0.44, 0.18, 0.44), (0, 0, -0.12), c, h, 0.08, emit=0.6, rot=(0, rad(45), 0))
        P['hearts'].append(h)
    return P

# ---------------------------------------------------------------- build everything
build_world()
build_set()
KID = Biped('kid_', (1.0, 0.86, 0.1), (0.12, 0.45, 1.0), (0.2, 0.78, 0.2))
N1 = Biped('n1_', (1.0, 0.82, 0.66), (1.0, 0.4, 0.7), (0.6, 0.35, 0.9), hair=(0.45, 0.25, 0.12))
N2 = Biped('n2_', (0.85, 0.62, 0.45), (1.0, 0.6, 0.12), (0.22, 0.32, 0.75), cap=(0.15, 0.6, 0.95))
DOG = Dog()
P = build_props()

def join_static():
    dyn_roots = {KID.root, N1.root, N2.root, DOG.root} | {v for k, v in P.items() if isinstance(v, bpy.types.Object)}
    dyn_roots |= set(P['hearts'])
    def top(o):
        while o.parent is not None:
            o = o.parent
        return o
    stat = [o for o in COL.objects if o.type in ('MESH', 'CURVE') and top(o) not in dyn_roots]
    bpy.ops.object.select_all(action='DESELECT')
    for o in stat:
        o.select_set(True)
    bpy.context.view_layer.objects.active = stat[0]
    bpy.ops.object.convert(target='MESH')
    stat = [o for o in bpy.context.selected_objects]
    for o in stat:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    bpy.ops.object.join()
    bpy.ops.object.select_all(action='DESELECT')
    for o in list(COL.objects):
        if o.type == 'EMPTY' and not o.children and top(o) not in dyn_roots:
            bpy.data.objects.remove(o)
    print('JOINED static objects:', len(stat))

join_static()

cam_data = bpy.data.cameras.new('cam')
cam_data.sensor_fit = 'VERTICAL'
cam_data.sensor_height = 36
cam_data.clip_start = 0.05
cam_data.clip_end = 600
CAM = bpy.data.objects.new('cam', cam_data)
link(CAM)
SC.camera = CAM
sun_data = bpy.data.lights.new('sun', 'SUN')
sun_data.energy = 3.6
sun_data.angle = rad(12)
sun_data.color = (1.0, 0.97, 0.9)
SUN = bpy.data.objects.new('sun', sun_data)
link(SUN)

PROPS = ['cookie', 'apple', 'pizza', 'cake', 'banana', 'melon']
ANIM = KID.nodes() + N1.nodes() + N2.nodes() + DOG.nodes() + [P[k] for k in PROPS] + [P['fx']] + \
       [o for o, _ in P['puffs']] + [s[0] for s in P['stars']] + P['hearts'] + [CAM, SUN]

# ---------------------------------------------------------------- render settings
SC.render.engine = 'CYCLES'
SC.cycles.device = 'CPU'
SC.cycles.samples = SAMPLES
SC.cycles.use_adaptive_sampling = True
SC.cycles.adaptive_threshold = 0.06
SC.cycles.use_denoising = True
SC.cycles.max_bounces = 3
SC.cycles.diffuse_bounces = 1
SC.cycles.glossy_bounces = 1
SC.cycles.transmission_bounces = 0
SC.cycles.transparent_max_bounces = 2
SC.cycles.caustics_reflective = False
SC.cycles.caustics_refractive = False
SC.render.use_persistent_data = True
SC.render.resolution_x = RES * 9 // 16
SC.render.resolution_y = RES
SC.render.resolution_percentage = 100
SC.render.fps = FPS
SC.render.image_settings.file_format = 'PNG'
SC.render.image_settings.color_mode = 'RGB'
SC.view_settings.view_transform = 'Standard'
SC.view_settings.look = 'None'
SC.view_settings.exposure = 0.0
SC.render.film_transparent = False
SC.render.use_overwrite = False
SC.render.use_placeholder = True

# ---------------------------------------------------------------- animation utils
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))

def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)

def back_out(x):
    x = clamp(x)
    c1 = 1.9; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2

def mixv(a, b, k):
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(len(a)))

def face(frm, to):
    dx = to[0] - frm[0]; dy = to[1] - frm[1]
    return math.atan2(dx, -dy)

def blink_at(t, times, d=0.14):
    for b in times:
        if b <= t <= b + d:
            return math.sin(PI * (t - b) / d)
    return 0.0

def grow(t, s0, s1, dur=0.5):
    """scale with overshoot + squash wobble after a POP at t=0"""
    if t < 0:
        return s0, 0.0
    k = back_out(t / dur)
    s = s0 + (s1 - s0) * k
    sq = 0.0
    if t > dur:
        u = t - dur
        sq = 0.10 * math.exp(-4.0 * u) * math.sin(15 * u)
    else:
        sq = -0.08 * math.sin(PI * t / dur)
    return s, sq

def set_cam(loc, target, lens):
    CAM.location = loc
    d = Vector(target) - Vector(loc)
    CAM.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    CAM.data.lens = lens

def sun_dir(rx=50, rz=-30):
    SUN.rotation_euler = (rad(rx), 0, rad(rz))

def fx_pop(t, pos, R, cam_loc):
    """puff + stars burst. t: seconds since pop (negative: hidden)."""
    fx = P['fx']
    if t < 0 or t > 1.1:
        fx.location = (0, 0, -250)
        return
    fx.location = pos
    fx.rotation_euler = (0, 0, face(pos, cam_loc))
    fx.scale = (R, R, R)
    pp = clamp(t / 0.45)
    for o, d in P['puffs']:
        o.location = d * (0.35 + 0.75 * ease(pp))
        sc = 0.42 * math.sin(PI * clamp(t / 0.5)) if t < 0.5 else 0.0
        o.scale = (sc, sc * 0.9, sc)
    ps = clamp(t / 1.1)
    for o, d, sp, spin in P['stars']:
        o.location = d * (0.3 + 1.5 * sp * (1 - (1 - ps) ** 2.2))
        sc = 0.17 * (1 - ps) ** 0.6 * min(1, t / 0.08)
        o.scale = (sc, sc, sc)
        o.rotation_euler = (0, spin * t, 0)

def hearts(t, base, cam_loc, size=1.0):
    for k, h in enumerate(P['hearts']):
        tk = t - k * 0.18
        if tk < 0 or tk > 1.6:
            h.location = (0, 0, -260)
            continue
        u = tk / 1.6
        x = base[0] + math.sin(k * 2.1) * 0.9 * size + 0.15 * math.sin(tk * 6 + k)
        y = base[1] - 1.1
        z = base[2] + u * 1.6 * size
        h.location = (x, y, z)
        h.rotation_euler = (0, 0.25 * math.sin(tk * 5 + k), face((x, y), cam_loc))
        s = 0.45 * size * math.sin(PI * clamp(tk / 0.25)) if tk < 0.25 else 0.45 * size * (1 - clamp((u - 0.75) / 0.25))
        h.scale = (s, s, s)

def place_on(obj, wpos, rotz=0.0, s=1.0):
    obj.location = wpos
    obj.rotation_euler = (0, 0, rotz)
    obj.scale = (s, s, s)

def hide_obj(obj):
    obj.location = (0, 0, -280)

DEFAULTS = {}
for o in ANIM:
    DEFAULTS[o.name] = (tuple(o.location), tuple(o.rotation_euler), tuple(o.scale))

def reset_all():
    for o in ANIM:
        l, r, s = DEFAULTS[o.name]
        o.location = l; o.rotation_euler = r; o.scale = s
    KID.hide(); N1.hide(); N2.hide(); DOG.hide()
    for k in PROPS:
        hide_obj(P[k])
    P['fx'].location = (0, 0, -250)
    for h in P['hearts']:
        h.location = (0, 0, -260)
    sun_dir()

def key_all():
    for o in ANIM:
        if o is CAM:
            continue
        o.keyframe_insert('location')
        o.keyframe_insert('rotation_euler')
        o.keyframe_insert('scale')

def upd():
    bpy.context.view_layer.update()

# arm rotation helpers (forward = negative X rotation)
def up_side(k, fwd=20, amt=135):
    """both arms lifted sideways (N, P) - never crosses the face"""
    return (rad(-fwd * k), rad(amt * k), 0), (rad(-fwd * k), rad(-amt * k), 0)

def arm(fwd_deg, side_deg=0.0, twist=0.0):
    return (rad(-fwd_deg), twist, rad(side_deg))

# ---------------------------------------------------------------- shot functions
# Each shot: fn(t, dur) sets poses for absolute time t (seconds from shot start).
KIDH = (0.0, -3.6)
GIANT = 11.0
HOOK_CAM = ((0, -12.5, 1.3), (0, 0, 6.2), 24)

def giant_peek(T, rise=1.0):
    """giant dog behind the house, peeking over the roof (hook pose). T = time for idle motion."""
    z = -7.5 * (1 - back_out(rise)) if rise < 1 else 0.0
    DOG.set(loc=(0, 11, z), rotz=0, s=GIANT, head=(rad(8), rad(6) * math.sin(T * 3.0), rad(5) * math.sin(T * 1.5)),
            wag=0.6 * math.sin(T * 10), tongue=1.0, tongue_len=0.9, tongue_rot=rad(70), ears=0.08 * math.sin(T * 6),
            blink=blink_at(T % 3.0, [1.1]))

def kid_tiny_gesture(t):
    sw = math.sin(t * 7) * 3
    KID.pose(loc=(KIDH[0], KIDH[1], 0), rotz=0, armN=arm(62, 32 + sw), armP=arm(62, -32 - sw),
             head=(rad(-4), 0, rad(4) * math.sin(t * 4)), mouth='smile', blink=blink_at(t, [1.3]))

def S_1a(t, D):
    kid_tiny_gesture(t)
    giant_peek(t + 0.0)
    k = ease(t / D)
    c0, tg, lens = HOOK_CAM
    set_cam(mixv(c0, (0, -11.6, 1.4), k), mixv(tg, (0, 0, 6.4), k), lens)

def kid_hold_tiny(t, rotz, extra_dog=None, hop=0.0, cookie=None):
    KID.pose(loc=(0, -3.6, 0), rotz=rotz, armP=arm(78, -14), armN=arm(10 if cookie is None else 70, 0 if cookie is None else 16),
             head=(rad(10), 0, rad(-8)), mouth='smile', blink=blink_at(t, [0.9, 2.6]))
    upd()
    p = KID.hand('P', (0, -0.215, -0.66))
    ry = KID.root.rotation_euler[2]
    DOG.set(loc=(p.x, p.y, p.z + hop), rotz=ry + rad(55), s=0.26, head=(0, rad(10) * math.sin(t * 4), rad(12) * math.sin(t * 2.5)),
            wag=0.8 * math.sin(t * 16), blink=blink_at(t, [1.4]), ears=0.1 * math.sin(t * 8))
    return p

def S_2a(t, D):
    kid_hold_tiny(t, rad(20))
    k = ease(t / D)
    set_cam(mixv((1.4, -8.6, 1.7), (1.25, -8.1, 1.7), k), (0.2, -3.6, 1.25), 35)

def S_2b(t, D):
    hop = 0.18 * max(0, math.sin(PI * clamp((t - 0.7) / 0.35))) + 0.18 * max(0, math.sin(PI * clamp((t - 1.1) / 0.35)))
    kid_hold_tiny(t, rad(-15), hop=hop)
    k = ease(t / D)
    set_cam(mixv((-1.4, -8.3, 1.8), (-1.2, -7.8, 1.75), k), (0.15, -3.6, 1.25), 35)

def S_3a(t, D):
    KID.pose(loc=(0, -3.6, 0), rotz=rad(5), armP=arm(82, -18), armN=arm(78, 22),
             head=(rad(14), 0, 0), mouth='smile', blink=blink_at(t, [0.5]))
    upd()
    p = KID.hand('P', (0, -0.215, -0.66))
    c = KID.hand('N', (0, -0.05, -0.95))
    bites = sum(1 for b in (0.3, 0.6, 0.9) if t > b)
    cs = [1.0, 0.72, 0.45, 0.0][bites]
    place_on(P['cookie'], c, 0, cs)
    P['cookie'].rotation_euler = (rad(70), 0, rad(5))
    chomp = sum(max(0, math.sin(PI * clamp((t - b + 0.12) / 0.2))) for b in (0.3, 0.6, 0.9))
    DOG.set(loc=(p.x, p.y, p.z), rotz=rad(5) + rad(-90) + rad(10), s=0.26, head=(rad(18) * chomp, 0, rad(-10)),
            wag=0.9 * math.sin(t * 18), ears=0.12 * chomp)
    set_cam(mixv((1.0, -8.3, 1.75), (0.9, -7.8, 1.75), ease(t / D)), (0.05, -3.6, 1.3), 35)

CATPOS = (0.85, -4.75, 0)

def S_3b(t, D):
    cam = (1.0, -9.0, 1.0)
    rz = face(CATPOS, cam)
    s, sq = grow(t, 0.26, 0.5)
    bl = blink_at(t, [1.2])
    sur = clamp((t - 0.1) / 0.25) * (1 - clamp((t - 1.1) / 0.3))
    aN, aP = up_side(sur)
    KID.pose(loc=(0, -3.6, 0), rotz=rad(10), armP=aP if sur > 0.05 else arm(80, -18), armN=aN if sur > 0.05 else arm(30, 10),
             head=(rad(18) * (1 - sur), 0, 0), mouth='open' if sur > 0.3 else 'smile', blink=0)
    DOG.set(loc=CATPOS, rotz=rz, s=s, squash=sq, wag=0.7 * math.sin(t * 16), blink=bl,
            head=(0, 0, rad(10) * math.sin(t * 3)), tongue=1 if t > 0.6 else 0, tongue_len=0.6)
    fx_pop(t, (CATPOS[0], CATPOS[1], 0.3), 0.7, cam)
    set_cam(mixv(cam, (0.95, -8.7, 1.0), ease(t / D)), (0.3, -4.1, 1.0), 29)

def S_3c(t, D):
    cam = (-2.6, -9.8, 1.3)
    hop = abs(math.sin(t * 6.0)) * 0.35
    laugh = 0.04 * abs(math.sin(t * 14))
    KID.pose(loc=(0, -3.6, laugh), rotz=face((0, -3.6), cam) * 0.6, armP=arm(20, -35), armN=arm(20, 35),
             head=(rad(8), 0, rad(6) * math.sin(t * 7)), mouth='open', blink=blink_at(t, [1.2]))
    DOG.set(loc=(CATPOS[0], CATPOS[1], hop), rotz=face(CATPOS, cam) + 0.4 * math.sin(t * 3), s=0.5,
            wag=0.9 * math.sin(t * 18), walk=t * 12, walk_amp=0.35, tongue=1, tongue_len=0.7,
            ears=0.25 * math.sin(t * 12), blink=blink_at(t, [0.6]))
    set_cam(mixv(cam, (-2.4, -9.4, 1.25), ease(t / D)), (0.25, -4.1, 1.0), 35)

KID4 = (0.0, -3.9)
DOG4 = (1.42, -3.9)

def S_4a(t, D):
    bt = (1.1, 1.4, 1.7)
    bites = sum(1 for b in bt if t > b)
    KID.pose(loc=(KID4[0], KID4[1], 0), rotz=rad(55), armP=arm(30, 0), armN=arm(10, 8),
             head=(rad(16), 0, rad(-10)), mouth='smile', blink=blink_at(t, [0.6]))
    upd()
    a = KID.hand('P', (0, 0, -1.0))
    place_on(P['apple'], a, 0, [1.0, 0.75, 0.5, 0.0][bites])
    jump = ease(clamp((t - 0.75) / 0.25)) * (1 - ease(clamp((t - 1.85) / 0.25)))
    chomp = sum(max(0, math.sin(PI * clamp((t - b + 0.12) / 0.2))) for b in bt)
    rest = (a.x + 0.75, a.y, 0)
    bite = (a.x + 0.40, a.y, max(0.0, a.z - 0.42))
    pos = mixv(rest, bite, jump)
    DOG.set(loc=pos, rotz=rad(-90), s=0.45, pitch=rad(-18) * jump, head=(rad(10) * chomp, 0, rad(25) * (1 - jump)),
            wag=0.8 * math.sin(t * 16), ears=0.15 * chomp + 0.2 * jump, blink=blink_at(t, [0.3]),
            legs=[(rad(-25) * jump, 0, 0)] * 2 + [(rad(15) * jump, 0, 0)] * 2)
    set_cam(mixv((2.6, -9.5, 1.3), (2.4, -9.0, 1.25), ease(t / D)), (0.6, -3.9, 1.0), 35)

HORSE = 2.2

def S_4b(t, D):
    cam = (1.6, -13.6, 2.1)
    s, sq = grow(t, 0.45, HORSE)
    k = (s - 0.45) / (HORSE - 0.45)
    x = DOG4[0] + (2.55 - DOG4[0]) * k
    sur = clamp(t / 0.25) * (1 - clamp((t - 1.3) / 0.3))
    back = ease(t / 0.5) * 0.7
    KID.pose(loc=(KID4[0] - back, KID4[1], 0.15 * math.sin(PI * clamp(t / 0.5))), rotz=rad(55) - rad(10) * ease(t / 0.3),
             armN=up_side(sur)[0] if sur > 0.05 else arm(10), armP=up_side(sur)[1] if sur > 0.05 else arm(30),
             head=(rad(-18) * ease(t / 0.4), 0, 0), mouth='open', blink=blink_at(t, [1.6]))
    DOG.set(loc=(x, DOG4[1], 0), rotz=rad(-90), s=s, squash=sq, wag=0.7 * math.sin(t * 12), blink=blink_at(t, [1.0]),
            head=(0, rad(8) * math.sin(t * 2.5), rad(30) * ease(t / 1.0)), tongue=1 if t > 0.7 else 0, tongue_len=0.7)
    fx_pop(t, (x - 0.25 * s + 0.35, DOG4[1] + 0.2, 0.9 * s), 1.5, cam)
    set_cam(mixv(cam, (1.4, -13.2, 2.05), ease(t / D)), (1.05, -3.9, 1.5), 27)

def door_dog(t, intensity=1.0):
    w = math.sin(t * 9) * intensity
    DOG.set(loc=(0.03 * w, 0.915, -0.37), rotz=0, s=HORSE, head=(rad(-4), rad(5) * w, rad(10) * math.sin(t * 4.5) * intensity),
            ears=0.35 * abs(math.sin(t * 9)), tongue=1, tongue_len=0.75, blink=blink_at(t, [0.7, 2.0]),
            squash=0.03 * math.sin(t * 18) * intensity)
    DOG.head.scale = (0.96 + 0.03 * math.sin(t * 18), 1, 1)

def S_4c(t, D):
    door_dog(t)
    k = (0.03 * abs(math.sin(t * 14)))
    KID.pose(loc=(1.35, -1.9, k), rotz=face((1.35, -1.9), (0.4, -6.4)) - rad(25), armN=arm(40, 25), armP=arm(40, -25),
             head=(rad(-6), 0, rad(-20)), mouth='open', blink=blink_at(t, [1.1]))
    set_cam(mixv((1.0, -8.2, 1.55), (0.95, -7.7, 1.55), ease(t / D)), (0.75, -0.9, 1.35), 35)

def S_4d(t, D):
    door_dog(t + 1.5, 1.4)
    k = 0.05 * abs(math.sin(t * 15))
    KID.pose(loc=(1.35, -1.9, k), rotz=face((1.35, -1.9), (-1.5, -5.4)), armN=arm(25, 30), armP=arm(25, -30),
             head=(rad(8), rad(6) * math.sin(t * 10), 0), mouth='open', blink=blink_at(t, [0.8]), lean=(rad(-6), 0))
    set_cam(mixv((-1.0, -7.8, 1.3), (-0.85, -7.4, 1.35), ease(t / D)), (1.05, -0.9, 1.35), 33)

KID5 = (-0.3, -3.9)
DOG5 = (2.55, -3.9)
CAR = 3.3

def S_5a(t, D):
    bites = sum(1 for b in (1.3, 1.65, 2.0) if t > b)
    lift = ease(t / 0.5)
    KID.pose(loc=(KID5[0], KID5[1], 0), rotz=rad(50), armP=arm(90 + 72 * lift, 0), armN=arm(12, 8),
             head=(rad(-14), 0, rad(-10)), mouth='smile', blink=blink_at(t, [0.4]))
    upd()
    a = KID.hand('P', (0, 0, -1.02))
    place_on(P['pizza'], a, rad(-90), [1.0, 0.7, 0.4, 0.0][bites] * 1.0)
    P['pizza'].rotation_euler = (rad(90), rad(-50), 0)
    chomp = sum(max(0, math.sin(PI * clamp((t - b + 0.12) / 0.2))) for b in (1.3, 1.65, 2.0))
    reach = ease(clamp((t - 0.8) / 0.4))
    DOG.set(loc=(DOG5[0], DOG5[1], 0), rotz=rad(-90), s=HORSE, head=(rad(-22) * reach + rad(10) * chomp, 0, 0),
            wag=0.7 * math.sin(t * 14), ears=0.15 * chomp, blink=blink_at(t, [0.9]))
    set_cam(mixv((1.4, -12.2, 1.9), (1.4, -11.7, 1.9), ease(t / D)), (1.4, -3.9, 1.6), 27)

def S_5b(t, D):
    cam = (1.8, -15.3, 2.6)
    s, sq = grow(t, HORSE, CAR)
    k = (s - HORSE) / (CAR - HORSE)
    x = DOG5[0] + (3.65 - DOG5[0]) * k
    sur = clamp(t / 0.25) * (1 - clamp((t - 1.3) / 0.3))
    back = ease(t / 0.5) * 0.6
    KID.pose(loc=(KID5[0] - back, KID5[1], 0.12 * math.sin(PI * clamp(t / 0.5))), rotz=rad(50) - rad(30) * ease(t / 0.6),
             armN=up_side(sur)[0] if sur > 0.05 else arm(12, 8), armP=up_side(sur)[1] if sur > 0.05 else arm(162),
             head=(rad(-20) * ease(t / 0.4), 0, 0), mouth='open', blink=blink_at(t, [1.7]))
    DOG.set(loc=(x, DOG5[1], 0), rotz=rad(-90), s=s, squash=sq, wag=0.7 * math.sin(t * 11), blink=blink_at(t, [1.2]),
            head=(0, 0, rad(30) * ease(t / 1.0)), tongue=1 if t > 0.7 else 0, tongue_len=0.7)
    fx_pop(t, (x - 0.4 * s, DOG5[1], 0.9 * s), 2.3, cam)
    set_cam(mixv(cam, (1.7, -15.0, 2.6), ease(t / D)), (1.7, -3.9, 2.1), 25)

def ride_pose(t, x):
    bob = 0.06 * abs(math.sin(t * 7))
    DOG.set(loc=(x, -9.5, bob), rotz=rad(90), s=CAR, walk=t * 7, walk_amp=0.4, wag=0.6 * math.sin(t * 9),
            head=(rad(-3), 0, rad(4) * math.sin(t * 3.5)), tongue=1, tongue_len=0.8, ears=0.2 * math.sin(t * 7),
            blink=blink_at(t, [0.8]))
    upd()
    seat = DOG.root.matrix_world @ Vector((-0.12, 0.12, 0.73))
    wave = math.sin(t * 9)
    KID.pose(loc=(seat.x, seat.y, seat.z + 0.24 - 0.92), rotz=0, legN=(rad(-80), 0, 0), legP=(rad(-80), 0, 0),
             armN=(rad(-15), rad(140 + 15 * wave), 0), armP=(rad(-15), rad(-140 + 15 * wave), 0),
             head=(rad(-4), 0, rad(8) * math.sin(t * 4)), mouth='open', blink=blink_at(t, [1.0]))

def S_5c(t, D):
    x = -6.0 + 2.3 * t
    ride_pose(t, x)
    set_cam((x + 0.3, -15.3, 4.3), (x + 0.3, -9.5, 3.0), 18)

def S_5d(t, D):
    x = -6.0 + 2.3 * (t + 1.5)
    ride_pose(t + 1.5, x)
    set_cam((x + 5.2, -15.0, 4.0), (x + 0.2, -9.5, 2.9), 26)

DOG6 = (8.6, -3.5)
CAKE = (5.6, -4.0)
KID6 = (3.6, -4.8)
GPOS = (12.0, -3.0)

def S_6a(t, D):
    cam = (5.2, -14.8, 2.4)
    bites = sum(1 for b in (1.0, 1.35, 1.7) if t > b)
    pr = clamp(t / 0.6)
    KID.pose(loc=(KID6[0], KID6[1], 0), rotz=face(KID6, cam) * 0.7 + rad(25), armN=arm(60 + 40 * math.sin(PI * pr), 40 * pr),
             armP=arm(60 + 40 * math.sin(PI * pr), -40 * pr), head=(0, 0, rad(-10)), mouth='open' if t < 0.8 else 'smile',
             blink=blink_at(t, [1.4]))
    place_on(P['cake'], (CAKE[0], CAKE[1], 0), 0, 1.0)
    P['cake'].scale = (1, 1, [1.0, 0.72, 0.45, 0.18][bites])
    chomp = sum(max(0, math.sin(PI * clamp((t - b + 0.12) / 0.2))) for b in (1.0, 1.35, 1.7))
    reach = ease(clamp((t - 0.4) / 0.5))
    DOG.set(loc=(DOG6[0], DOG6[1], 0), rotz=rad(-90), s=CAR, head=(rad(26) * reach + rad(8) * chomp, 0, 0),
            wag=0.7 * math.sin(t * 14), ears=0.15 * chomp, blink=blink_at(t, [0.3]))
    set_cam(mixv(cam, (5.2, -14.3, 2.4), ease(t / D)), (5.9, -3.9, 1.9), 24)

def giant_side(t, head=(0, 0, 0), wag_amp=0.6):
    DOG.set(loc=(GPOS[0], GPOS[1], 0), rotz=rad(-90), s=GIANT, head=head, wag=wag_amp * math.sin(t * 8),
            tongue=1, tongue_len=0.8, ears=0.1 * math.sin(t * 5), blink=blink_at(t % 3, [1.5]))

def S_6b(t, D):
    cam = (5.5, -15.3, 2.2)
    s, sq = grow(t, CAR, GIANT, 0.6)
    k = (s - CAR) / (GIANT - CAR)
    pos = mixv(DOG6, GPOS, k)
    sur = clamp(t / 0.3)
    KID.pose(loc=(KID6[0] - 0.4 * ease(t / 0.5), KID6[1], 0.1 * math.sin(PI * clamp(t / 0.5))),
             rotz=face(KID6, cam) * 0.4 + rad(40), armN=up_side(sur)[0], armP=up_side(sur)[1],
             head=(rad(-28) * sur, 0, 0), mouth='open', blink=0)
    DOG.set(loc=(pos[0], pos[1], 0), rotz=rad(-90), s=s, squash=sq, wag=0.6 * math.sin(t * 8),
            head=(0, 0, rad(10) * ease(t / 1.2)), tongue=1 if t > 0.8 else 0, tongue_len=0.8, blink=blink_at(t, [1.6]))
    fx_pop(t, (pos[0] - 0.4 * s, pos[1], 0.8 * s), 6.5, cam)
    set_cam(cam, mixv((6.8, -3.0, 5.0), (7.0, -3.0, 6.6), ease(t / D)), 18)

NB1 = (3.4, -12.6)
NB2 = (5.6, -12.45)

def neighbors(t, look_up=True, turn=0.0, laugh_from=1.0):
    for i, (N, pos) in enumerate([(N1, NB1), (N2, NB2)]):
        tt = t + i * 0.37
        lg = t > laugh_from
        sur = clamp(t / 0.25)
        bounce = 0.05 * abs(math.sin(tt * 13)) if lg else 0.0
        if lg:
            aN, aP = arm(35, 20), arm(35, -20)
        else:
            aN, aP = (rad(-25), rad(125 * sur), 0), (rad(-25), rad(-125 * sur), 0)
        N.pose(loc=(pos[0], pos[1], bounce), rotz=PI + turn * (1 if i == 0 else -1), armN=aN, armP=aP,
               head=(rad(-25) if look_up else 0, 0, rad(6) * math.sin(tt * 9) if lg else 0), mouth='open',
               blink=blink_at(tt, [0.9]), lean=(rad(-6) if lg else 0, 0))

def S_6c(t, D):
    neighbors(t, True, 0.0, 0.9)
    giant_side(t + 1.0)
    sun_dir(-48, 25)
    set_cam(mixv((4.5, -4.6, 1.3), (4.5, -5.1, 1.3), ease(t / D)), (4.5, -12.5, 1.55), 26)

def S_6d(t, D):
    neighbors(t + 2, False, 0.0, 0.0)
    N1.root.location = (3.0, -13.0, N1.root.location.z)
    N2.root.location = (2.8, -10.3, N2.root.location.z)
    N1.root.rotation_euler = (rad(-6), 0, face((3.0, -13.0), (-2.5, -15.6)))
    N2.root.rotation_euler = (rad(-6), 0, face((2.8, -10.3), (-2.5, -15.6)))
    giant_side(t + 2.6, head=(rad(-6), 0, rad(-18) + rad(6) * math.sin(t * 3)), wag_amp=0.9)
    # kid is off-screen in this wide reaction shot
    set_cam(mixv((-2.5, -15.6, 3.2), (-2.2, -15.5, 3.4), ease(t / D)), (5.5, -10.8, 3.8), 18)

KID7 = (5.05, -3.4)

def lower_head(k):
    return (rad(72) * k, 0, rad(-10) * k)

def S_7a(t, D):
    k = ease(clamp((t - 0.2) / 1.6))
    giant_side(t + 3.0, head=lower_head(k), wag_amp=0.8)
    DOG.tongue.scale = (1, 0.6, 1)
    KID.pose(loc=(KID7[0], KID7[1], 0), rotz=face(KID7, (3.0, -11.5)) + rad(10), armN=arm(30, 20), armP=arm(30, -20),
             head=(rad(-30) + rad(15) * k, 0, 0), mouth='open' if k < 0.6 else 'smile', blink=blink_at(t, [1.9]))
    set_cam(mixv((2.6, -11.8, 1.5), (2.8, -11.2, 1.6), ease(t / D)), (5.4, -3.0, 3.7), 28)

def S_7b(t, D):
    cam = (2.9, -8.9, 1.7)
    lk = [0.25, 0.95]  # lick times
    lick = sum(math.sin(PI * clamp((t - b) / 0.4)) for b in lk)
    k = 1.0
    giant_side(t + 4.5, head=(rad(72) + rad(4) * lick, 0, rad(-10) - rad(5) * lick), wag_amp=1.0)
    DOG.tongue.scale = (1, 0.6 + 0.55 * lick, 1)
    DOG.tongue.rotation_euler = (rad(60) - rad(20) * lick, 0, 0)
    laugh = t > 0.3
    KID.pose(loc=(KID7[0], KID7[1], 0.04 * abs(math.sin(t * 14)) if laugh else 0), rotz=face(KID7, cam) + rad(10),
             armN=arm(20, 30), armP=arm(20, -30), head=(rad(-12), rad(-10) * lick, rad(10) * math.sin(t * 8) if laugh else 0),
             mouth='open' if laugh else 'smile', blink=0, lean=(rad(6) * lick, rad(10) * lick), squash=1 - 0.06 * lick)
    upd()
    hearts(t - 0.6, (KID7[0], KID7[1] - 0.2, 2.5), cam, 1.0)
    set_cam(mixv(cam, (3.0, -8.4, 1.7), ease(t / D)), (5.0, -3.0, 2.6), 30)

KID8 = (4.2, -5.0)

def kid_fruits(t, pos, rotz, tb=0.0, tm=0.0):
    rb = ease(clamp((t - tb) / 0.3))
    rm = ease(clamp((t - tm) / 0.3))
    KID.pose(loc=(pos[0], pos[1], 0), rotz=rotz, armP=arm(45 + 45 * rb, -12), armN=arm(45 + 45 * rm, 12),
             head=(0, 0, rad(5) * math.sin(t * 3)), mouth='smile', blink=blink_at(t, [1.0, 2.5]))
    upd()
    b = KID.hand('P', (0, -0.02, -1.0))
    m = KID.hand('N', (0, -0.05, -1.12))
    place_on(P['banana'], b, rotz, 1.25)
    P['banana'].rotation_euler = (rad(10), rad(-25), rotz)
    place_on(P['melon'], m, rotz + rad(90), 1.25)

def S_8a(t, D):
    cam = (4.2, -10.6, 1.45)
    kid_fruits(t, KID8, face(KID8, cam), 0.45, 1.05)
    giant_side(t + 6.0, head=(rad(-5), 0, rad(-14)), wag_amp=0.8)
    set_cam(mixv(cam, (4.2, -10.1, 1.45), ease(t / D)), (4.2, -5.0, 1.3), 35)

def S_8b(t, D):
    kid_fruits(5.0 + t, (KIDH[0], KIDH[1]), 0)
    rise = clamp((t - 0.15) / 0.9)
    # idle time chosen so that the last frame equals S_1a frame 0 (T=0 at the end)
    giant_peek(t - D + 1.0 / FPS, rise)
    k = ease(clamp(t / (D - 0.35)))
    c0, tg, lens = HOOK_CAM
    set_cam(mixv((0, -10.6, 1.5), c0, k), mixv((0, 0, 4.0), tg, k), lens)

SHOTS = [
    ('1a', 0, 60, S_1a), ('2a', 60, 108, S_2a), ('2b', 108, 156, S_2b), ('3a', 156, 191, S_3a),
    ('3b', 191, 252, S_3b), ('3c', 252, 306, S_3c), ('4a', 306, 374, S_4a), ('4b', 374, 438, S_4b),
    ('4c', 438, 483, S_4c), ('4d', 483, 528, S_4d), ('5a', 528, 598, S_5a), ('5b', 598, 669, S_5b),
    ('5c', 669, 714, S_5c), ('5d', 714, 756, S_5d), ('6a', 756, 816, S_6a), ('6b', 816, 888, S_6b),
    ('6c', 888, 936, S_6c), ('6d', 936, 984, S_6d), ('7a', 984, 1050, S_7a), ('7b', 1050, 1122, S_7b),
    ('8a', 1122, 1194, S_8a), ('8b', 1194, 1284, S_8b)]

def bake(fn, f0, f1, frames=None):
    for o in ANIM:
        o.animation_data_clear()
    CAM.data.animation_data_clear()
    D = (f1 - f0) / FPS
    # phase 1: compute every pose with no animation data present (nothing can overwrite it)
    rec = {}
    for f in (frames if frames is not None else range(f0, f1)):
        t = (f - f0) / FPS
        reset_all()
        fn(t, D)
        rec[f] = ([(tuple(o.location), tuple(o.rotation_euler), tuple(o.scale)) for o in ANIM], CAM.data.lens)
    # phase 2: write keyframes at explicit frames
    for f, (vals, lens) in rec.items():
        for o, (l, r, sc) in zip(ANIM, vals):
            o.location = l; o.rotation_euler = r; o.scale = sc
            o.keyframe_insert('location', frame=f)
            o.keyframe_insert('rotation_euler', frame=f)
            o.keyframe_insert('scale', frame=f)
        CAM.data.lens = lens
        CAM.data.keyframe_insert('lens', frame=f)


CHECK = bool(arg('--check', False))
from bpy_extras.object_utils import world_to_camera_view

def mesh_desc(root):
    out = []
    stack = list(root.children)
    while stack:
        o = stack.pop()
        if o.type in ('MESH', 'CURVE') and min(o.matrix_world.to_scale()) > 1e-4:
            out.append(o)
        stack.extend(o.children)
    return out

def frame_report(sid, f):
    msgs = []
    dg = bpy.context.evaluated_depsgraph_get()
    for ch in (KID, N1, N2):
        if ch.root.location.z < -50:
            continue
        xs, ys = [], []
        for o in mesh_desc(ch.root):
            for c in o.bound_box:
                v = world_to_camera_view(SC, CAM, o.matrix_world @ Vector(c))
                xs.append(v.x); ys.append(v.y)
        if min(xs) < 0.01 or max(xs) > 0.99 or min(ys) < 0.01 or max(ys) > 0.99:
            msgs.append('%s OUT x[%.2f,%.2f] y[%.2f,%.2f]' % (ch.p, min(xs), max(xs), min(ys), max(ys)))
    # eye visibility for the kid (ray from camera to each eye)
    if KID.root.location.z > -50:
        origin = CAM.matrix_world.translation
        for o in KID.eyes.children:
            if 'eye' not in o.name:
                continue
            tgt = o.matrix_world.translation
            d = tgt - origin
            hit, loc, nor, idx, obj, mw = SC.ray_cast(dg, origin, d.normalized(), distance=d.length + 0.05)
            if hit and obj is not None and not obj.name.startswith('kid_eye') and not obj.name.startswith('kid_hl'):
                msgs.append('kid eye %s hidden by %s' % (o.name, obj.name))
            # eye facing camera?
            fwd = (KID.head.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
            if fwd.dot((origin - tgt).normalized()) < 0.05:
                msgs.append('kid eyes face away')
                break
    if msgs:
        print('CHK', sid, f, '; '.join(msgs))

EXPORT = arg('--export-faces', None)
FACES = {}
def face_points():
    pts = []
    for ch in (KID, N1, N2):
        if ch.root.location.z < -50:
            continue
        c = ch.head.matrix_world @ Vector((0, 0, 0.3))
        top = ch.head.matrix_world @ Vector((0, 0, 0.62))
        bot = ch.head.matrix_world @ Vector((0, 0, -0.02))
        pts.append([world_to_camera_view(SC, CAM, v)[:] for v in (c, top, bot)])
    if DOG.root.location.z > -50:
        hp_ = Vector((0, -0.42, 0.78))
        c = DOG.head.matrix_world @ (Vector((0, -0.75, 0.92)) - hp_)
        top = DOG.head.matrix_world @ (Vector((0, -0.75, 1.17)) - hp_)
        bot = DOG.head.matrix_world @ (Vector((0, -0.95, 0.70)) - hp_)
        pts.append([world_to_camera_view(SC, CAM, v)[:] for v in (c, top, bot)])
    return pts
os.makedirs(OUT, exist_ok=True)
sel = SHOTS_SEL.split(',') if SHOTS_SEL else None
for sid, f0, f1, fn in SHOTS:
    if sel and sid not in sel:
        continue
    if EXPORT:
        D = (f1 - f0) / FPS
        for f in range(f0, f1):
            reset_all()
            fn((f - f0) / FPS, D)
            upd()
            FACES[f] = face_points()
        continue
    if CHECK:
        D = (f1 - f0) / FPS
        for f in range(f0, f1):
            reset_all()
            fn((f - f0) / FPS, D)
            upd()
            frame_report(sid, f)
        print('CHECKED', sid, flush=True)
        continue
    if STILLS:
        fr = []
        for pstr in STILL_POS.split(':'):
            fr.append(min(f1 - 1, f0 + int((f1 - f0) * float(pstr))))
        for f in fr:
            bake(fn, f0, f1, [f])
            SC.frame_set(f)
            SC.render.filepath = os.path.join(OUT, 'still_%s_%04d.png' % (sid, f))
            bpy.ops.render.render(write_still=True)
            print('STILL', sid, f, flush=True)
    else:
        bake(fn, f0, f1)
        SC.frame_start = f0
        SC.frame_end = f1 - 1
        SC.render.filepath = os.path.join(OUT, 'f_')
        bpy.ops.render.render(animation=True)
        print('SHOT', sid, 'done', flush=True)

if EXPORT:
    json.dump(FACES, open(EXPORT, 'w'))
    print('EXPORTED', len(FACES))
