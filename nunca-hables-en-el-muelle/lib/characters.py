"""Reusable block characters for "Nunca hables en el muelle" (original designs).

Every character is built at the origin facing -Y. Use .pose(...) once per frame, then key the nodes()."""
import bpy, math, random
from mathutils import Vector
from .common import (box, sphere, cyl, curve_obj, mesh_obj, empty, mat, lrgb, point_light, descendants, link,
                     rad, PI, clamp)

BLACK = (0.02, 0.02, 0.03)
WHITE = (1, 1, 1)
CORAL = (1.0, 0.45, 0.55)


def avatar_head(name, color, parent):
    """rounded cylinder head (vertical axis), the classic blocky-avatar head"""
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=48, radius1=0.29, radius2=0.29, depth=0.56)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    link(o, parent)
    o.location = (0, 0, 0.29)
    me.materials.append(mat(color, 0.32))
    md = o.modifiers.new('bev', 'BEVEL')
    md.width = 0.1
    md.segments = 6
    md.limit_method = 'ANGLE'
    md.angle_limit = math.radians(40)
    for p in me.polygons:
        p.use_smooth = True
    return o


class Biped:
    """Block kid/adult. Base height ~2.37 units before `scale` (Nico uses 0.62 -> ~1.47 m)."""

    def __init__(self, p, skin, shirt, pants, sleeve=None, boots=None, scale=1.0):
        self.p = p
        self.scale = scale
        sleeve = sleeve or shirt
        self.root = empty(p + 'root')
        R = self.root
        self.body = empty(p + 'body', (0, 0, 0), R)       # whole body (for lying down, bobbing)
        Bd = self.body
        self.legN = empty(p + 'legN', (-0.225, 0, 0.92), Bd)
        self.legP = empty(p + 'legP', (0.225, 0, 0.92), Bd)
        # blocky avatar style (R6-like): flush rectangular blocks, crisp small bevels, smooth plastic
        PL = 0.32
        for lg in (self.legN, self.legP):
            if boots:
                box(lg.name + 'm', (0.44, 0.44, 0.58), (0, 0, -0.29), pants, lg, 0.018, rough=PL)
                box(lg.name + 'b', (0.44, 0.44, 0.34), (0, 0, -0.75), boots, lg, 0.018, rough=0.28)
            else:
                box(lg.name + 'm', (0.44, 0.44, 0.92), (0, 0, -0.46), pants, lg, 0.018, rough=PL)
        self.torso = box(p + 'torso', (0.9, 0.45, 0.9), (0, 0, 1.36), shirt, Bd, 0.022, rough=PL)
        self.armN = empty(p + 'armN', (-0.67, 0, 1.70), Bd)
        self.armP = empty(p + 'armP', (0.67, 0, 1.70), Bd)
        for a in (self.armN, self.armP):
            box(a.name + 'm', (0.44, 0.44, 0.68), (0, 0, -0.23), sleeve, a, 0.018, rough=PL)
            box(a.name + 'h', (0.44, 0.44, 0.22), (0, 0, -0.68), skin, a, 0.018, rough=PL)
        self.head = empty(p + 'head', (0, 0, 1.81), Bd)
        H = self.head
        self.headm = avatar_head(p + 'headm', skin, H)
        # face (front is -Y)
        # flat "decal" face: two black ovals, thin brows, simple mouth lines (no 3D bulges)
        self.eyes = empty(p + 'eyes', (0, -0.262, 0.34), H)
        for sx in (-0.1, 0.1):
            sphere(p + 'eye%.2f' % sx, 1, (sx, 0, 0), BLACK, self.eyes, (0.036, 0.012, 0.064), rough=0.3)
        self.brows = []
        for sx in (-0.105, 0.105):
            b = empty(p + 'brow%.2f' % sx, (sx, -0.262, 0.45), H)
            box(b.name + 'm', (0.09, 0.012, 0.024), (0, 0, 0), BLACK, b, 0.004)
            self.brows.append(b)
        self.mouths = {}
        pts = [(0.1 * math.cos(a), 0, 0.1 * math.sin(a)) for a in [rad(d) for d in range(205, 336, 10)]]
        self.mouths['smile'] = curve_obj(p + 'smile', [(x * 0.85, y, z) for x, y, z in pts], 0.012, BLACK, H, (0, -0.282, 0.22))
        self.mouths['closed'] = box(p + 'mclosed', (0.11, 0.012, 0.02), (0, -0.284, 0.17), BLACK, H, 0.004)
        op = empty(p + 'mopen', (0, -0.282, 0.16), H)
        sphere(p + 'mo', 1, (0, 0, 0), (0.25, 0.03, 0.06), op, (0.075, 0.01, 0.055))
        sphere(p + 'mt', 1, (0, -0.004, -0.025), (1, 0.45, 0.55), op, (0.045, 0.01, 0.02))
        self.mouths['open'] = op
        oo = empty(p + 'mo_o', (0, -0.282, 0.16), H)
        sphere(p + 'moo', 1, (0, 0, 0), (0.2, 0.02, 0.04), oo, (0.04, 0.01, 0.048))
        self.mouths['o'] = oo
        self.extra = []          # extra animated nodes (accessories)
        R.scale = (scale, scale, scale)

    # ------------------------------------------------------------------ pose
    def pose(self, loc=(0, 0, 0), rotz=0.0, armN=(0, 0, 0), armP=(0, 0, 0), legN=(0, 0, 0), legP=(0, 0, 0),
             head=(0, 0, 0), mouth='closed', blink=0.0, brows=0.0, body=(0, 0, 0), body_loc=(0, 0, 0)):
        self.root.location = loc
        self.root.rotation_euler = (0, 0, rotz)
        s = self.scale
        self.root.scale = (s, s, s)
        self.body.rotation_euler = body
        self.body.location = body_loc
        self.armN.rotation_euler = armN
        self.armP.rotation_euler = armP
        self.legN.rotation_euler = legN
        self.legP.rotation_euler = legP
        self.head.rotation_euler = head
        for k, o in self.mouths.items():
            v = 1.0 if k == mouth else 0.0
            o.scale = (v, v, v)
        self.eyes.scale = (1, 1, max(0.1, 1 - blink))
        # brows: >0 worried (inner ends up), <0 angry
        self.brows[0].rotation_euler = (0, rad(-18) * brows, 0)
        self.brows[1].rotation_euler = (0, rad(18) * brows, 0)
        for b in self.brows:
            b.location.z = 0.45 + 0.02 * abs(brows)

    def hide(self):
        self.root.location = (0, 0, -300)

    def nodes(self):
        return [self.root, self.body, self.armN, self.armP, self.legN, self.legP, self.head, self.eyes] + \
               self.brows + list(self.mouths.values()) + self.extra

    def hand(self, side, local=(0, 0, -0.78)):
        a = self.armP if side == 'P' else self.armN
        return a.matrix_world @ Vector(local)

    def meshes(self):
        return descendants(self.root)


def arm(fwd_deg, side_deg=0.0, roll=0.0):
    """forward raise (deg), sideways lift (deg, + lifts the arm away from the body for the N arm), roll"""
    return (rad(-fwd_deg), rad(side_deg), rad(roll))


# ---------------------------------------------------------------- the cast
def build_nico(p='nico_'):
    skin = (0.86, 0.62, 0.42)
    B = Biped(p, skin, (1.0, 0.82, 0.08), (0.18, 0.24, 0.45), boots=(0.12, 0.38, 0.95), scale=0.62)
    H, Bd = B.head, B.body
    hair = (0.05, 0.05, 0.07)
    # messy black hair: on top and at the back only (never over the eyes)
    box(p + 'hair0', (0.68, 0.62, 0.16), (0, 0.01, 0.62), hair, H, 0.05)
    box(p + 'hair1', (0.68, 0.18, 0.36), (0, 0.24, 0.45), hair, H, 0.05)
    random.seed(21)
    for k in range(9):
        x = random.uniform(-0.26, 0.26); y = random.uniform(-0.12, 0.25)
        box(p + 'tuft%d' % k, (0.12, 0.12, 0.2), (x, y, 0.7 + random.uniform(0, 0.05)), hair, H, 0.04,
            rot=(random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6), random.uniform(0, 1.5)))
    for sx in (-1, 1):  # side tufts above the ears, behind the face plane
        box(p + 'side%d' % sx, (0.08, 0.3, 0.18), (sx * 0.32, 0.08, 0.5), hair, H, 0.03, rot=(0, sx * 0.3, 0))
    # raincoat: flared hem, hood folded behind the neck, toggles
    yel = (1.0, 0.82, 0.08)
    box(p + 'hem', (0.98, 0.52, 0.32), (0, 0, 0.84), yel, Bd, 0.06)
    box(p + 'hood', (0.7, 0.26, 0.24), (0, 0.27, 1.84), (0.95, 0.76, 0.05), Bd, 0.1)
    for k in range(3):
        cyl(p + 'tog%d' % k, 0.03, 0.04, (0.06, -0.24, 1.15 + k * 0.2), (0.3, 0.2, 0.1), Bd, rot=(PI / 2, 0, 0))
    # net backpack
    bp = empty(p + 'pack', (0, 0.36, 1.3), Bd)
    box(p + 'packframe', (0.62, 0.08, 0.7), (0, 0.0, 0), (0.15, 0.45, 0.5), bp, 0.03)
    net = box(p + 'net', (0.56, 0.22, 0.58), (0, 0.13, -0.02), (1.0, 0.45, 0.1), bp, 0.0)
    w = net.modifiers.new('wire', 'WIREFRAME'); w.thickness = 0.018
    sub = net.modifiers.new('sub', 'SUBSURF'); sub.levels = 0
    net.modifiers.move(1, 0)
    sub.subdivision_type = 'SIMPLE'; sub.levels = 2; sub.render_levels = 2
    for k in range(2):
        sphere(p + 'float%d' % k, 0.07, (-0.12 + k * 0.24, 0.16, -0.16), (1, 0.95, 0.9), bp)
    return B


def build_chela():
    skin = (0.72, 0.5, 0.34)
    B = Biped('chela_', skin, (0.92, 0.9, 0.85), (0.22, 0.25, 0.32), sleeve=(0.92, 0.9, 0.85),
              boots=(0.25, 0.2, 0.18), scale=0.7)
    H, Bd = B.head, B.body
    gray = (0.75, 0.75, 0.78)
    box('chela_hair0', (0.68, 0.62, 0.15), (0, 0.01, 0.62), gray, H, 0.06)
    box('chela_hair1', (0.68, 0.2, 0.42), (0, 0.24, 0.42), gray, H, 0.06)
    for sx in (-1, 1):
        box('chela_side%d' % sx, (0.06, 0.32, 0.3), (sx * 0.33, 0.1, 0.45), gray, H, 0.03)
    # braid hanging down the back
    br = empty('chela_braid', (0, 0.34, 0.35), H)
    for k in range(6):
        box('chela_br%d' % k, (0.14 - k * 0.008, 0.12, 0.15), (0.03 * (-1) ** k, 0.02, -0.13 * k), gray, br, 0.04,
            rot=(0, 0.35 * (-1) ** k, 0))
    box('chela_tie', (0.12, 0.12, 0.05), (0, 0.02, -0.84), (0.9, 0.15, 0.15), br, 0.02)
    # orange boat vest (lanchera)
    orange = (1.0, 0.45, 0.05)
    box('chela_vestF1', (0.34, 0.08, 0.86), (-0.27, -0.25, 1.36), orange, Bd, 0.05)
    box('chela_vestF2', (0.34, 0.08, 0.86), (0.27, -0.25, 1.36), orange, Bd, 0.05)
    box('chela_vestB', (0.96, 0.08, 0.86), (0, 0.25, 1.36), orange, Bd, 0.05)
    for sx in (-1, 1):
        box('chela_vestS%d' % sx, (0.08, 0.5, 0.86), (sx * 0.47, 0, 1.36), orange, Bd, 0.04)
        box('chela_strip%d' % sx, (0.3, 0.09, 0.06), (sx * 0.27, -0.26, 1.2), (0.85, 0.85, 0.8), Bd, 0.02, emit=0.3)
    # small wrinkles / kind eyes: lighter cheeks
    for sx in (-0.2, 0.2):
        sphere('chela_ck%.1f' % sx, 1, (sx * 0.8, -0.232, 0.22), (0.85, 0.5, 0.42), H, (0.045, 0.01, 0.028))
    return B


def build_beto():
    B = Biped('beto_', (0.9, 0.66, 0.46), (0.2, 0.62, 0.35), (0.35, 0.32, 0.3), boots=(0.25, 0.22, 0.2), scale=0.6)
    H = B.head
    red = (0.9, 0.08, 0.08)
    box('beto_cap', (0.66, 0.6, 0.18), (0, 0.01, 0.62), red, H, 0.07)
    box('beto_brim', (0.5, 0.26, 0.04), (0, -0.38, 0.6), red, H, 0.02)   # brim at forehead height, above the brows
    box('beto_hairB', (0.64, 0.14, 0.2), (0, 0.27, 0.42), (0.2, 0.12, 0.06), H, 0.04)
    return B


def build_maru():
    B = Biped('maru_', (0.82, 0.58, 0.4), (0.97, 0.96, 0.94), (0.97, 0.96, 0.94), boots=(0.7, 0.55, 0.45), scale=0.6)
    H, Bd = B.head, B.body
    hair = (0.1, 0.06, 0.05)
    box('maru_hair0', (0.68, 0.62, 0.15), (0, 0.01, 0.62), hair, H, 0.06)
    box('maru_hairB', (0.68, 0.2, 0.62), (0, 0.25, 0.32), hair, H, 0.06)
    for sx in (-1, 1):  # pigtails behind the ears
        box('maru_tail%d' % sx, (0.14, 0.14, 0.4), (sx * 0.38, 0.18, 0.25), hair, H, 0.06)
        sphere('maru_bow%d' % sx, 0.06, (sx * 0.37, 0.16, 0.48), (0.2, 0.75, 0.85), H)
    # white dress skirt
    box('maru_skirt', (1.0, 0.6, 0.42), (0, 0, 0.78), (0.97, 0.96, 0.94), Bd, 0.08)
    return B


# ---------------------------------------------------------------- coral transformation
def add_coral(B, level_obj):
    """Every point of B below level_obj's Z turns into pink coral (bumpy, rough). Animate level_obj.location.z."""
    done = {}
    for o in B.meshes():
        new = []
        for m in o.data.materials:
            if m.name in done:
                new.append(done[m.name]); continue
            c = m.copy()
            c.name = m.name + '_coral_' + B.p
            nt = c.node_tree
            bsdf = nt.nodes['Principled BSDF']
            base = tuple(bsdf.inputs['Base Color'].default_value)
            base_src = bsdf.inputs['Base Color'].links[0].from_socket if bsdf.inputs['Base Color'].is_linked else None
            tc = nt.nodes.new('ShaderNodeTexCoord'); tc.object = level_obj
            sep = nt.nodes.new('ShaderNodeSeparateXYZ')
            nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 9.0
            nz.inputs['Detail'].default_value = 6
            mr = nt.nodes.new('ShaderNodeMapRange')
            mr.inputs['From Min'].default_value = 0.0; mr.inputs['From Max'].default_value = 1.0
            mr.inputs['To Min'].default_value = -0.08; mr.inputs['To Max'].default_value = 0.08
            add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'
            lt = nt.nodes.new('ShaderNodeMath'); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.0
            mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
            mix.inputs[6].default_value = base
            if base_src is not None:
                nt.links.new(base_src, mix.inputs[6])
            # coral colour with darker pores
            cr = nt.nodes.new('ShaderNodeMix'); cr.data_type = 'RGBA'
            cr.inputs[6].default_value = lrgb(CORAL)
            cr.inputs[7].default_value = lrgb((0.75, 0.25, 0.35))
            vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 28.0
            nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
            pores = nt.nodes.new('ShaderNodeMath'); pores.operation = 'LESS_THAN'; pores.inputs[1].default_value = 0.12
            nt.links.new(vor.outputs['Distance'], pores.inputs[0])
            nt.links.new(pores.outputs[0], cr.inputs[0])
            nt.links.new(tc.outputs['Object'], sep.inputs[0])
            nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
            nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
            nt.links.new(sep.outputs['Z'], add.inputs[0]); nt.links.new(mr.outputs['Result'], add.inputs[1])
            nt.links.new(add.outputs[0], lt.inputs[0])
            nt.links.new(lt.outputs[0], mix.inputs[0])
            nt.links.new(cr.outputs[2], mix.inputs[7])
            nt.links.new(mix.outputs[2], bsdf.inputs['Base Color'])
            # rough + bumpy where coral
            rm = nt.nodes.new('ShaderNodeMath'); rm.operation = 'MAXIMUM'
            rm.inputs[0].default_value = bsdf.inputs['Roughness'].default_value
            mulr = nt.nodes.new('ShaderNodeMath'); mulr.operation = 'MULTIPLY'; mulr.inputs[1].default_value = 0.85
            nt.links.new(lt.outputs[0], mulr.inputs[0]); nt.links.new(mulr.outputs[0], rm.inputs[1])
            nt.links.new(rm.outputs[0], bsdf.inputs['Roughness'])
            bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 0.02
            bh = nt.nodes.new('ShaderNodeMath'); bh.operation = 'MULTIPLY'
            nt.links.new(vor.outputs['Distance'], bh.inputs[0]); nt.links.new(lt.outputs[0], bh.inputs[1])
            nt.links.new(bh.outputs[0], bump.inputs['Height'])
            nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
            done[m.name] = c
            new.append(c)
        for i, c in enumerate(new):
            o.data.materials[i] = c if o.data.users == 1 else c
    return level_obj


def coral_branches(B, n=14, seed=5):
    """little coral branches that sprout from the body; returns list of (obj, z_local, full_scale) to scale with level"""
    random.seed(seed)
    out = []
    parts = [(B.legN, (-0.2, 0.2), (-0.85, -0.1)), (B.legP, (-0.2, 0.2), (-0.85, -0.1)),
             (B.body, (-0.42, 0.42), (1.0, 1.75)), (B.armN, (-0.2, 0.2), (-0.6, -0.1)), (B.armP, (-0.2, 0.2), (-0.6, -0.1)),
             (B.head, (-0.28, 0.28), (0.45, 0.68))]
    for k in range(n):
        par, xr, zr = parts[k % len(parts)]
        g = empty(B.p + 'cb%d' % k, (random.uniform(*xr), random.choice([-0.25, 0.25]) if par is not B.head else 0.22,
                                       random.uniform(*zr)), par)
        if par is B.head and g.location.y < 0:
            g.location.y = 0.22
        for j in range(3):
            a = random.uniform(0, 2 * PI)
            cyl(B.p + 'cbr%d_%d' % (k, j), 0.025, 0.16, (0.04 * math.cos(a), 0.04 * math.sin(a) * 0 + 0.0, 0.07), CORAL, g,
                rot=(random.uniform(-0.7, 0.7), random.uniform(-0.7, 0.7), 0), verts=8, rough=0.8)
            sphere(B.p + 'cbt%d_%d' % (k, j), 0.035, (0.04 * math.cos(a) + random.uniform(-0.05, 0.05), 0, 0.15),
                   (1, 0.6, 0.65), g, rough=0.8, seg=8)
        out.append(g)
        B.extra.append(g)
    return out


# ---------------------------------------------------------------- El Buzo (3 m)
def oxidized_copper(name):
    """old copper: noisy mix of bright copper, dark tarnish and green verdigris, with dents and pitting in the bump"""
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 4.0; n1.inputs['Detail'].default_value = 10
    n1.inputs['Roughness'].default_value = 0.65
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    r = nt.nodes.new('ShaderNodeValToRGB')
    e = r.color_ramp.elements
    e[0].position = 0.38; e[0].color = lrgb((0.9, 0.5, 0.26))
    e[1].position = 0.62; e[1].color = lrgb((0.24, 0.6, 0.5))
    mid = e.new(0.5); mid.color = lrgb((0.42, 0.24, 0.13))
    nt.links.new(n1.outputs['Fac'], r.inputs['Fac'])
    nt.links.new(r.outputs['Color'], b.inputs['Base Color'])
    met = nt.nodes.new('ShaderNodeMapRange'); met.inputs['From Min'].default_value = 0.45; met.inputs['From Max'].default_value = 0.6
    met.inputs['To Min'].default_value = 0.9; met.inputs['To Max'].default_value = 0.05
    nt.links.new(n1.outputs['Fac'], met.inputs['Value']); nt.links.new(met.outputs['Result'], b.inputs['Metallic'])
    ro = nt.nodes.new('ShaderNodeMapRange'); ro.inputs['From Min'].default_value = 0.4; ro.inputs['From Max'].default_value = 0.62
    ro.inputs['To Min'].default_value = 0.28; ro.inputs['To Max'].default_value = 0.75
    nt.links.new(n1.outputs['Fac'], ro.inputs['Value']); nt.links.new(ro.outputs['Result'], b.inputs['Roughness'])
    # dents: large voronoi cells; pitting: fine noise
    vo = nt.nodes.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 3.5
    nt.links.new(tc.outputs['Object'], vo.inputs['Vector'])
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 60.0
    nt.links.new(tc.outputs['Object'], n2.inputs['Vector'])
    bm1 = nt.nodes.new('ShaderNodeBump'); bm1.inputs['Strength'].default_value = 0.35; bm1.inputs['Distance'].default_value = 0.05
    nt.links.new(vo.outputs['Distance'], bm1.inputs['Height'])
    bm2 = nt.nodes.new('ShaderNodeBump'); bm2.inputs['Strength'].default_value = 0.15
    nt.links.new(n2.outputs['Fac'], bm2.inputs['Height']); nt.links.new(bm1.outputs['Normal'], bm2.inputs['Normal'])
    nt.links.new(bm2.outputs['Normal'], b.inputs['Normal'])
    return m


class Buzo:
    COPPER = (0.85, 0.45, 0.22)
    CANVAS = (0.36, 0.38, 0.33)

    def __init__(self, p='buzo_'):
        Cu = oxidized_copper(p + 'cu_ox')
        Cu_dark = mat((0.45, 0.3, 0.18), 0.45, metal=0.7)
        patina = mat((0.25, 0.62, 0.52), 0.6, metal=0.2)
        canvas = mat(self.CANVAS, 0.85)
        lead = mat((0.22, 0.23, 0.25), 0.5, metal=0.6)
        algae = mat((0.12, 0.42, 0.18), 0.5)
        self.p = p
        self.root = empty(p + 'root')
        R = self.root
        self.hips = empty(p + 'hips', (0, 0, 1.25), R)
        # legs with knees
        self.legs = []
        for sx in (-1, 1):
            hip = empty(p + 'hip%d' % sx, (sx * 0.26, 0, 0), self.hips)
            box(p + 'thigh%d' % sx, (0.42, 0.46, 0.66), (0, 0, -0.31), (0, 0, 0), hip, 0.08, material=canvas)
            knee = empty(p + 'knee%d' % sx, (0, 0, -0.62), hip)
            box(p + 'shin%d' % sx, (0.4, 0.44, 0.5), (0, 0, -0.24), (0, 0, 0), knee, 0.08, material=canvas)
            box(p + 'boot%d' % sx, (0.5, 0.72, 0.2), (0, -0.08, -0.53), (0, 0, 0), knee, 0.06, material=lead)
            box(p + 'bootT%d' % sx, (0.46, 0.4, 0.14), (0, 0.02, -0.4), (0, 0, 0), knee, 0.05, material=lead)
            self.legs.append((hip, knee))
        # torso pivot (bends forward)
        self.chest = empty(p + 'chest', (0, 0, 0.05), self.hips)
        C = self.chest
        box(p + 'belly', (0.92, 0.6, 0.6), (0, 0, 0.3), (0, 0, 0), C, 0.14, material=canvas)
        box(p + 'chestm', (1.05, 0.66, 0.62), (0, 0, 0.85), (0, 0, 0), C, 0.16, material=canvas)
        box(p + 'belt', (0.98, 0.64, 0.1), (0, 0, 0.06), (0, 0, 0), C, 0.03, material=mat((0.25, 0.18, 0.12), 0.6))
        # copper breastplate (corselet) + bolts
        box(p + 'plate', (1.2, 0.8, 0.22), (0, 0, 1.2), (0, 0, 0), C, 0.1, material=Cu)
        box(p + 'plateF', (0.7, 0.1, 0.35), (0, -0.4, 1.05), (0, 0, 0), C, 0.05, material=Cu)
        for k in range(8):
            a = k * 2 * PI / 8
            sphere(p + 'bolt%d' % k, 0.035, (0.52 * math.cos(a), 0.36 * math.sin(a), 1.32), (0, 0, 0), C, material=Cu_dark)
        box(p + 'patch1', (0.3, 0.05, 0.2), (-0.32, -0.42, 1.14), (0, 0, 0), C, 0.02, material=patina)
        # weights on chest/back
        box(p + 'weightF', (0.5, 0.1, 0.32), (0, -0.36, 0.55), (0, 0, 0), C, 0.04, material=lead)
        box(p + 'weightB', (0.5, 0.1, 0.32), (0, 0.36, 0.6), (0, 0, 0), C, 0.04, material=lead)
        # helmet pivot
        self.helmet = empty(p + 'helmet', (0, 0, 1.32), C)
        Hm = self.helmet
        dome = sphere(p + 'dome', 0.44, (0, 0, 0.36), (0, 0, 0), Hm, (1, 1, 1.05), material=Cu, seg=40)
        import bmesh as _bm
        bm = _bm.new(); bm.from_mesh(dome.data)
        kill = [f for f in bm.faces if f.calc_center_median().y < -0.2 and
                (f.calc_center_median().x ** 2 + f.calc_center_median().z ** 2) ** 0.5 < 0.25]
        _bm.ops.delete(bm, geom=kill, context='FACES'); bm.to_mesh(dome.data); bm.free()
        # dark interior shell so the window shows darkness + the green light only
        sphere(p + 'inner', 0.36, (0, 0.04, 0.36), (0.01, 0.015, 0.015), Hm, rough=0.9, seg=24)
        cyl(p + 'neckring', 0.4, 0.12, (0, 0, 0.04), (0, 0, 0), Hm, material=Cu_dark)
        # front glass: dark, glossy (reflections!) with a ring and grille bars
        glass_m = bpy.data.materials.new(p + 'glass')
        gb = glass_m.node_tree.nodes['Principled BSDF'] if glass_m.node_tree else None
        if gb is None:
            glass_m.use_nodes = True; gb = glass_m.node_tree.nodes['Principled BSDF']
        gb.inputs['Base Color'].default_value = lrgb((0.25, 0.5, 0.42))
        gb.inputs['Roughness'].default_value = 0.03
        gb.inputs['Transmission Weight'].default_value = 1.0
        gb.inputs['IOR'].default_value = 1.2
        gb.inputs['Specular IOR Level'].default_value = 1.0
        gb.inputs['Coat Weight'].default_value = 1.0
        gb.inputs['Coat Roughness'].default_value = 0.02
        self.glass = cyl(p + 'glass', 0.25, 0.03, (0, -0.445, 0.36), (0, 0, 0), Hm, rot=(PI / 2, 0, 0), material=glass_m, verts=48)
        cyl(p + 'glassring', 0.29, 0.07, (0, -0.4, 0.36), (0, 0, 0), Hm, rot=(PI / 2, 0, 0), material=Cu_dark, verts=48)
        for k in range(8):
            a = k * 2 * PI / 8
            sphere(p + 'gbolt%d' % k, 0.03, (0.265 * math.cos(a), -0.45, 0.36 + 0.265 * math.sin(a)), (0, 0, 0), Hm, material=Cu)
        for sx in (-1, 1):
            cyl(p + 'sideport%d' % sx, 0.12, 0.05, (sx * 0.42, -0.08, 0.38), (0, 0, 0), Hm, rot=(0, PI / 2, 0),
                material=Cu_dark, verts=24)
            cyl(p + 'sideglass%d' % sx, 0.08, 0.06, (sx * 0.43, -0.08, 0.38), (0, 0, 0), Hm, rot=(0, PI / 2, 0),
                material=glass_m, verts=24)
        # green light inside (no face)
        self.glow = sphere(p + 'glow', 0.07, (0, -0.3, 0.36), (0.3, 1.0, 0.5), Hm, emit=25.0, rough=0.5)
        self.light = point_light(p + 'light', (0, -0.55, 0.36), (0.35, 1.0, 0.45), 40.0, 0.08, Hm)
        # air hose from the back of the helmet
        hose = [(0, 0.4, 0.45), (0.02, 0.58, 0.3), (0.08, 0.64, -0.1), (0.12, 0.62, -0.6), (0.1, 0.56, -1.05)]
        hose = [(0, 0.4, 0.45), (0.04, 0.6, 0.32), (0.12, 0.7, 0.05), (0.2, 0.74, -0.25)]
        rubber = mat((0.16, 0.14, 0.12), 0.7)
        curve_obj(p + 'hose', hose, 0.06, (0, 0, 0), Hm, material=rubber)
        # broken, frayed end of the hose (dripping)
        cyl(p + 'hose_end', 0.075, 0.08, (0.2, 0.74, -0.27), (0, 0, 0), Hm, material=Cu_dark, verts=16)
        for k in range(6):
            a = k * PI / 3
            curve_obj(p + 'fray%d' % k, [(0.2 + 0.05 * math.cos(a), 0.74 + 0.05 * math.sin(a), -0.3),
                                         (0.2 + 0.08 * math.cos(a + 0.4), 0.74 + 0.08 * math.sin(a + 0.4), -0.4)],
                      0.012, (0, 0, 0), Hm, material=rubber)
        self.hose_tip = (0.2, 0.74, -0.42)
        # barnacles (small cones) clustered on helmet and breastplate, plus dents (handled in the copper bump)
        barn = mat((0.82, 0.8, 0.72), 0.85)
        barn_in = mat((0.1, 0.09, 0.08), 0.9)
        random.seed(21)
        for k in range(34):
            if k < 18:
                th = random.uniform(0, 2 * PI); ph = random.uniform(0.15, 1.2)
                if math.sin(th) < -0.4 and ph > 0.5:      # keep the face window clear
                    th += PI
                n = Vector((math.cos(th) * math.sin(ph), math.sin(th) * math.sin(ph), math.cos(ph)))
                pos = Vector((0, 0, 0.36)) + n * 0.45
                host = Hm
            else:
                a = random.uniform(0, 2 * PI)
                n = Vector((math.cos(a), math.sin(a) * 0.8, 0.35)).normalized()
                pos = Vector((0.6 * math.cos(a), 0.4 * math.sin(a), 1.25))
                host = C
            r = random.uniform(0.025, 0.055)
            q = n.to_track_quat('Z', 'Y').to_euler()
            cyl(p + 'barn%d' % k, r, r * 1.1, tuple(pos), (0, 0, 0), host, rot=tuple(q), material=barn, verts=10, r2=r * 0.45)
            cyl(p + 'barnh%d' % k, r * 0.35, r * 0.2, tuple(pos + n * r * 0.55), (0, 0, 0), host, rot=tuple(q),
                material=barn_in, verts=8)
        # arms (shoulder -> elbow) with copper cuffs and big gloves
        self.arms = []
        for sx in (-1, 1):
            sh = empty(p + 'sh%d' % sx, (sx * 0.68, 0, 1.05), C)
            box(p + 'uarm%d' % sx, (0.36, 0.38, 0.62), (0, 0, -0.28), (0, 0, 0), sh, 0.09, material=canvas)
            el = empty(p + 'el%d' % sx, (0, 0, -0.58), sh)
            box(p + 'farm%d' % sx, (0.34, 0.36, 0.5), (0, 0, -0.22), (0, 0, 0), el, 0.09, material=canvas)
            cyl(p + 'cuff%d' % sx, 0.2, 0.08, (0, 0, -0.47), (0, 0, 0), el, material=Cu)
            box(p + 'glove%d' % sx, (0.32, 0.26, 0.3), (0, 0, -0.64), (0, 0, 0), el, 0.08, material=mat((0.3, 0.27, 0.24), 0.8))
            self.arms.append((sh, el))
        # algae strands hanging from shoulders, helmet and arms
        random.seed(9)
        for k in range(16):
            host = [C, C, Hm, self.arms[0][0], self.arms[1][0], self.arms[0][1], self.arms[1][1]][k % 7]
            base = Vector({0: (random.uniform(-0.5, 0.5), -0.33, 1.25), 1: (random.uniform(-0.5, 0.5), 0.33, 1.2),
                           2: (random.uniform(-0.3, 0.3), random.choice([-0.1, 0.25]), 0.68)}.get(k % 7, (random.uniform(-0.15, 0.15), -0.2, -0.3)))
            L = random.uniform(0.35, 0.8)
            pts = [tuple(base + Vector((0.04 * math.sin(i * 1.7 + k), -0.02 * i * (1 if base.y < 0 else -1), -L * i / 5))) for i in range(6)]
            curve_obj(p + 'alga%d' % k, pts, 0.025, (0, 0, 0), host, material=algae,
                      taper=[1.0, 0.9, 0.8, 0.7, 0.5, 0.3])
        # dripping drops (animated by the shot code): a pool of small spheres
        water = bpy.data.materials.new(p + 'dropm')
        wb = water.node_tree.nodes['Principled BSDF'] if water.node_tree else None
        if wb is None:
            water.use_nodes = True; wb = water.node_tree.nodes['Principled BSDF']
        wb.inputs['Base Color'].default_value = lrgb((0.6, 0.85, 0.9))
        wb.inputs['Roughness'].default_value = 0.05
        wb.inputs['Emission Color'].default_value = lrgb((0.5, 0.9, 1.0))
        wb.inputs['Emission Strength'].default_value = 0.6
        self.drops = []
        random.seed(3)
        for k in range(18):
            d = sphere(p + 'drop%d' % k, 0.025, (0, 0, -100), (0, 0, 0), None, (1, 1, 1.6), material=water, seg=10)
            self.drops.append((d, random.uniform(-0.55, 0.55), random.uniform(-0.3, 0.3), random.uniform(0.9, 2.4),
                               random.uniform(0, 1)))

    def pose(self, loc=(0, 0, 0), rotz=0.0, bend=0.0, crouch=0.0, helmet=(0, 0, 0), armN=(0, 0), armP=(0, 0),
             walk=None, glow=1.0, t=0.0):
        """bend: torso forward (rad). crouch 0..1 bends knees and lowers the hips. arms: (shoulder_fwd, elbow) rad."""
        self.root.location = loc
        self.root.rotation_euler = (0, 0, rotz)
        k = crouch
        self.hips.location = (0, 0, 1.25 - 0.42 * k)
        for i, (hip, knee) in enumerate(self.legs):
            ph = 0.0
            if walk is not None:
                ph = 0.3 * math.sin(walk + (0 if i == 0 else PI))
            hip.rotation_euler = (rad(-55) * k + ph, 0, 0)
            knee.rotation_euler = (rad(95) * k + max(0, -ph) * 0.8, 0, 0)
        self.chest.rotation_euler = (bend, 0, 0)
        self.helmet.rotation_euler = helmet
        for (sh, el), a in zip(self.arms, (armN, armP)):
            sh.rotation_euler = (-a[0], 0, 0)
            el.rotation_euler = (-a[1], 0, 0)
        self.glow.scale = (glow, glow, glow) if glow > 0.01 else (0.001, 0.001, 0.001)
        self.light.data.energy = 40.0 * glow

    def update_drops(self, t, ground_z=0.0):
        """water dripping from the suit (positions in world space, call after the root is placed)"""
        m = self.root.matrix_world
        for d, x, y, h, ph in self.drops:
            period = 0.9
            u = ((t / period) + ph) % 1.0
            z0 = h
            z = z0 - 9.8 * 0.5 * (u * period) ** 2 * 1.2
            w = m @ Vector((x, y - 0.1, max(z, -0.2)))
            if z < 0.02:
                d.location = (0, 0, -100)
            else:
                d.location = w

    def hide(self):
        self.root.location = (0, 0, -400)
        for d, *_ in self.drops:
            d.location = (0, 0, -100)

    def nodes(self):
        out = [self.root, self.hips, self.chest, self.helmet, self.glow]
        for hip, knee in self.legs:
            out += [hip, knee]
        for sh, el in self.arms:
            out += [sh, el]
        out += [d for d, *_ in self.drops]
        return out
