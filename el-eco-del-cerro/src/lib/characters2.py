"""Characters v2 for "Nunca hables en el muelle" (original designs, reusable for part 2).

Blocky toy-like bodies with soft edges, fabric textures, seams, pockets, zips, soled shoes, hair in locks,
big eyes with pupils and highlights, expressive brows and mouths (smile, closed, open, o, laugh, fear, cry) and tears.
Every character is built at the origin facing -Y.  Call .pose(...) once per frame and key .nodes().
"""
import bpy, math, random
from mathutils import Vector
from .common import (box, sphere, cyl, curve_obj, mesh_obj, empty, mat, lrgb, point_light, descendants, link,
                     rad, PI, clamp)

BLACK = (0.02, 0.02, 0.03)
WHITE = (1, 1, 1)
CORAL = (1.0, 0.45, 0.55)
_fab = {}


# ---------------------------------------------------------------- materials
def fabric(rgb, kind='cotton', rough=0.85, name=None):
    """procedural cloth: fine weave bump + soft colour variation.  kind: cotton | denim | rain (wet vinyl) | knit | leather"""
    key = (tuple(rgb), kind, rough)
    if key in _fab:
        return _fab[key]
    m = bpy.data.materials.new(name or 'fab_%s_%d' % (kind, len(_fab)))
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 6.0
    nz.inputs['Detail'].default_value = 4.0
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value = 0.88
    mr.inputs['To Max'].default_value = 1.08
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1.0
    mix.inputs[6].default_value = lrgb(rgb)
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    for i in range(3):
        nt.links.new(mr.outputs['Result'], comb.inputs[i])
    nt.links.new(comb.outputs[0], mix.inputs[7])
    base_out = mix.outputs[2]
    # weave / twill pattern for the bump
    w1 = nt.nodes.new('ShaderNodeTexWave'); w1.inputs['Scale'].default_value = 70.0
    w2 = nt.nodes.new('ShaderNodeTexWave'); w2.inputs['Scale'].default_value = 70.0
    w2.bands_direction = 'Y'
    if kind == 'denim':
        w1.bands_direction = 'DIAGONAL'; w1.inputs['Scale'].default_value = 110.0
    nt.links.new(tc.outputs['Object'], w1.inputs['Vector']); nt.links.new(tc.outputs['Object'], w2.inputs['Vector'])
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'ADD'
    nt.links.new(w1.outputs['Fac'], add.inputs[0]); nt.links.new(w2.outputs['Fac'], add.inputs[1])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.18
    bump.inputs['Distance'].default_value = 0.004
    nt.links.new(add.outputs[0], bump.inputs['Height'])
    if kind == 'denim':
        # faded threads
        n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 140.0
        nt.links.new(tc.outputs['Object'], n2.inputs['Vector'])
        fade = nt.nodes.new('ShaderNodeMix'); fade.data_type = 'RGBA'; fade.blend_type = 'SCREEN'
        fade.inputs[0].default_value = 0.25
        nt.links.new(base_out, fade.inputs[6])
        nt.links.new(n2.outputs['Color'], fade.inputs[7])
        base_out = fade.outputs[2]
    if kind == 'rain':
        # wet vinyl: glossy, with water droplets (voronoi dots) in the bump
        rough = 0.22
        b.inputs['Coat Weight'].default_value = 0.6
        b.inputs['Coat Roughness'].default_value = 0.08
        vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 26.0
        nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
        dots = nt.nodes.new('ShaderNodeMath'); dots.operation = 'LESS_THAN'; dots.inputs[1].default_value = 0.16
        nt.links.new(vor.outputs['Distance'], dots.inputs[0])
        nt.links.new(dots.outputs[0], bump.inputs['Height'])
        bump.inputs['Strength'].default_value = 0.35
        bump.inputs['Distance'].default_value = 0.01
    if kind == 'worn':
        # faded, rubbed fabric with darker grime
        n3 = nt.nodes.new('ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = 3.0; n3.inputs['Detail'].default_value = 8
        nt.links.new(tc.outputs['Object'], n3.inputs['Vector'])
        dirt = nt.nodes.new('ShaderNodeMix'); dirt.data_type = 'RGBA'; dirt.blend_type = 'MULTIPLY'
        dirt.inputs[0].default_value = 0.55
        nt.links.new(base_out, dirt.inputs[6])
        nt.links.new(n3.outputs['Color'], dirt.inputs[7])
        base_out = dirt.outputs[2]
    if kind == 'leather':
        rough = 0.5
        bump.inputs['Strength'].default_value = 0.08
    nt.links.new(base_out, b.inputs['Base Color'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = 0.3
    _fab[key] = m
    return m


def skin_mat(rgb):
    m = mat(rgb, 0.42)
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Subsurface Weight'].default_value = 0.12
    b.inputs['Subsurface Radius'].default_value = (0.6, 0.3, 0.2)
    return m


def embroidery(rgb_base):
    """white dress with a coloured embroidered band (flowers) driven by Object Z"""
    m = bpy.data.materials.new('embroidery')
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 13.0
    vor.feature = 'F1'
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    el = ramp.color_ramp.elements
    el[0].position = 0.0; el[0].color = lrgb((0.95, 0.25, 0.35))
    el[1].position = 1.0; el[1].color = lrgb((0.2, 0.6, 0.95))
    e2 = el.new(0.5); e2.color = lrgb((1.0, 0.8, 0.15))
    e3 = el.new(0.75); e3.color = lrgb((0.25, 0.75, 0.35))
    nt.links.new(vor.outputs['Color'], ramp.inputs['Fac'])
    flower = nt.nodes.new('ShaderNodeMath'); flower.operation = 'LESS_THAN'; flower.inputs[1].default_value = 0.3
    nt.links.new(vor.outputs['Distance'], flower.inputs[0])
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    # bands: lower 28% (hem / cuffs) and upper 22% (yoke) of every part
    band1 = nt.nodes.new('ShaderNodeMapRange'); band1.inputs['From Min'].default_value = 0.22
    band1.inputs['From Max'].default_value = 0.3; band1.inputs['To Min'].default_value = 1.0; band1.inputs['To Max'].default_value = 0.0
    nt.links.new(sep.outputs['Z'], band1.inputs['Value'])
    band2 = nt.nodes.new('ShaderNodeMapRange'); band2.inputs['From Min'].default_value = 0.74
    band2.inputs['From Max'].default_value = 0.8; band2.inputs['To Min'].default_value = 0.0; band2.inputs['To Max'].default_value = 1.0
    nt.links.new(sep.outputs['Z'], band2.inputs['Value'])
    bands = nt.nodes.new('ShaderNodeMath'); bands.operation = 'MAXIMUM'
    nt.links.new(band1.outputs['Result'], bands.inputs[0]); nt.links.new(band2.outputs['Result'], bands.inputs[1])
    msk = nt.nodes.new('ShaderNodeMath'); msk.operation = 'MULTIPLY'
    nt.links.new(bands.outputs[0], msk.inputs[0]); nt.links.new(flower.outputs[0], msk.inputs[1])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    mix.inputs[6].default_value = lrgb(rgb_base)
    nt.links.new(msk.outputs[0], mix.inputs[0])
    nt.links.new(ramp.outputs['Color'], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.4; bump.inputs['Distance'].default_value = 0.006
    nt.links.new(msk.outputs[0], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.85
    return m


def seam(name, size, loc, color, parent):
    """thin stitched seam strip (slightly darker)"""
    c = tuple(max(0, v * 0.72) for v in color)
    return box(name, size, loc, c, parent, 0.003, rough=0.9)


def stitch_line(name, p0, p1, parent, n=8, color=(0.95, 0.9, 0.75)):
    """dashed stitches between two points (tiny flat boxes)"""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    for k in range(n):
        q = p0 + d * ((k + 0.5) / n)
        ang = math.atan2(d.z, d.x)
        box('%s%d' % (name, k), (d.length / n * 0.55, 0.006, 0.012), tuple(q), color, parent, 0.002, rot=(0, -ang, 0))


# ---------------------------------------------------------------- the body
DEFAULT = dict(leg_h=0.92, leg_w=0.43, torso_w=0.9, torso_h=0.9, torso_d=0.45, arm_w=0.42, arm_h=0.9,
               head_w=0.62, head_h=0.58, head_d=0.56, eye=1.0)


class Biped:
    def __init__(self, p, skin, top, bottom, sleeve=None, shoes=(0.2, 0.15, 0.12), scale=1.0, dims=None,
                 top_kind='cotton', bottom_kind='denim', sole=(0.12, 0.1, 0.09), shoe_h=0.24):
        D = dict(DEFAULT); D.update(dims or {})
        self.D = D
        self.p = p
        self.scale = scale
        sleeve = sleeve or top
        self.skin_rgb = skin
        self.root = empty(p + 'root')
        R = self.root
        self.body = empty(p + 'body', (0, 0, 0), R)
        Bd = self.body
        LH, LW, TW, TH, TD = D['leg_h'], D['leg_w'], D['torso_w'], D['torso_h'], D['torso_d']
        AW, AH = D['arm_w'], D['arm_h']
        skin_m = skin_mat(skin)
        top_m = fabric(top, top_kind)
        bot_m = fabric(bottom, bottom_kind)
        sleeve_m = fabric(sleeve, top_kind)
        shoe_m = fabric(shoes, 'leather')
        sole_m = mat(sole, 0.7)
        # legs: trousers + shoes with soles and a toe cap
        self.legN = empty(p + 'legN', (-TW / 4, 0, LH), Bd)
        self.legP = empty(p + 'legP', (TW / 4, 0, LH), Bd)
        for lg in (self.legN, self.legP):
            box(lg.name + 'm', (LW, LW, LH - shoe_h + 0.04), (0, 0, -(LH - shoe_h + 0.04) / 2), (0, 0, 0), lg, 0.05,
                material=bot_m)
            seam(lg.name + 'sm', (0.012, LW + 0.004, LH - shoe_h - 0.02), (LW / 2, 0, -(LH - shoe_h) / 2), bottom, lg)
            box(lg.name + 'cuff', (LW + 0.02, LW + 0.02, 0.06), (0, 0, -(LH - shoe_h) + 0.02), (0, 0, 0), lg, 0.02,
                material=bot_m)
            box(lg.name + 'b', (LW + 0.02, LW + 0.1, shoe_h - 0.06), (0, -0.05, -LH + shoe_h / 2 + 0.03), (0, 0, 0), lg, 0.06,
                material=shoe_m)
            box(lg.name + 'toe', (LW, 0.14, 0.1), (0, -LW / 2 - 0.06, -LH + 0.1), (0, 0, 0), lg, 0.04, material=shoe_m)
            box(lg.name + 'sole', (LW + 0.06, LW + 0.2, 0.06), (0, -0.06, -LH + 0.03), (0, 0, 0), lg, 0.02, material=sole_m)
        # torso with side seams and hem
        tz = LH + TH / 2
        self.torso = box(p + 'torso', (TW, TD, TH), (0, 0, tz), (0, 0, 0), Bd, 0.07, material=top_m)
        for sx in (-1, 1):
            seam(p + 'tseam%d' % sx, (0.012, TD + 0.004, TH - 0.08), (sx * (TW / 2), 0, tz), top, Bd)
        box(p + 'hem', (TW + 0.02, TD + 0.02, 0.07), (0, 0, LH + 0.035), (0, 0, 0), Bd, 0.025, material=top_m)
        # arms
        az = LH + TH - AW * 0.3
        self.armN = empty(p + 'armN', (-(TW / 2 + AW / 2 + 0.005), 0, az), Bd)
        self.armP = empty(p + 'armP', (TW / 2 + AW / 2 + 0.005, 0, az), Bd)
        self.hand_local = (0, 0, -(AH - 0.16))
        for a in (self.armN, self.armP):
            sl = AH - 0.24
            box(a.name + 'm', (AW, AW, sl + 0.1), (0, 0, 0.1 - (sl + 0.1) / 2), (0, 0, 0), a, 0.06, material=sleeve_m)
            box(a.name + 'cuff', (AW + 0.02, AW + 0.02, 0.07), (0, 0, -sl + 0.03), (0, 0, 0), a, 0.025, material=sleeve_m)
            seam(a.name + 'sseam', (AW + 0.004, AW + 0.004, 0.014), (0, 0, 0.02), sleeve, a)
            box(a.name + 'h', (AW * 0.86, AW * 0.86, 0.26), (0, 0, -AH + 0.15), (0, 0, 0), a, 0.08, material=skin_m)
            # thumb
            box(a.name + 'th', (0.09, 0.1, 0.14), (0, -AW * 0.42, -AH + 0.2), (0, 0, 0), a, 0.035, material=skin_m)
        # head: soft rounded block with a flat-ish face
        self.head = empty(p + 'head', (0, 0, LH + TH), Bd)
        H = self.head
        HW, HH, HD = D['head_w'], D['head_h'], D['head_d']
        self.headm = box(p + 'headm', (HW, HD, HH), (0, 0, HH / 2 + 0.01), (0, 0, 0), H, min(HW, HH) * 0.24, material=skin_m)
        box(p + 'neck', (HW * 0.4, HD * 0.4, 0.08), (0, 0, 0.0), (0, 0, 0), H, 0.03, material=skin_m)
        fy = -HD / 2                      # face plane
        self.fy = fy
        e = D['eye']
        ez = HH * 0.5
        # eyes: white, big pupil with iris ring and two highlights (blink scales the group)
        self.eyes = empty(p + 'eyes', (0, fy - 0.004, ez), H)
        self.pupils = []
        ex = HW * 0.2
        for sx in (-ex, ex):
            sphere(p + 'eye%.2f' % sx, 1, (sx, 0, 0), WHITE, self.eyes, (0.075 * e, 0.016, 0.095 * e), rough=0.25)
            pu = empty(p + 'pupil%.2f' % sx, (sx, -0.008, -0.004 * e), self.eyes)
            sphere(p + 'iris%.2f' % sx, 1, (0, 0, 0), (0.28, 0.17, 0.08), pu, (0.055 * e, 0.012, 0.068 * e), rough=0.2)
            sphere(p + 'pup%.2f' % sx, 1, (0, -0.004, 0), BLACK, pu, (0.036 * e, 0.012, 0.045 * e), rough=0.15)
            sphere(p + 'hl%.2f' % sx, 1, (0.018 * e, -0.013, 0.026 * e), WHITE, pu, (0.016 * e, 0.006, 0.018 * e), emit=1.5)
            sphere(p + 'hm%.2f' % sx, 1, (-0.016 * e, -0.013, -0.02 * e), WHITE, pu, (0.007 * e, 0.004, 0.007 * e), emit=1.5)
            self.pupils.append(pu)
        self.brows = []
        for sx in (-ex, ex):
            b = empty(p + 'brow%.2f' % sx, (sx, fy - 0.006, ez + 0.13 * e), H)
            box(b.name + 'm', (0.12 * e, 0.025, 0.032), (0, 0, 0), (0.12, 0.08, 0.06), b, 0.012)
            self.brows.append(b)
        self.brow_z = ez + 0.13 * e
        # tears (scale 0 when not crying)
        self.tears = empty(p + 'tears', (0, fy - 0.01, ez - 0.1 * e), H)
        tm = mat((0.55, 0.8, 1.0), 0.05)
        tb = tm.node_tree.nodes['Principled BSDF']
        tb.inputs['Transmission Weight'].default_value = 0.85
        for sx in (-ex, ex):
            sphere(p + 'tear%.2f' % sx, 1, (sx + 0.03 * (1 if sx > 0 else -1), 0, -0.02), (0, 0, 0), self.tears,
                   (0.02, 0.012, 0.03), material=tm)
            box(p + 'trail%.2f' % sx, (0.018, 0.006, 0.1), (sx + 0.03 * (1 if sx > 0 else -1), 0.002, 0.03), (0, 0, 0),
                self.tears, 0.006, material=tm)
        # cheeks
        for sx in (-1, 1):
            sphere(p + 'cheek%d' % sx, 1, (sx * HW * 0.3, fy + 0.002, ez - 0.12 * e), (1.0, 0.55, 0.5), H, (0.05, 0.008, 0.03))
        # mouths
        mz = ez - 0.19 * e
        my = fy - 0.004
        self.mouths = {}
        pts = [(0.085 * math.cos(a), 0, 0.085 * math.sin(a)) for a in [rad(d) for d in range(205, 336, 10)]]
        self.mouths['smile'] = curve_obj(p + 'smile', pts, 0.014, BLACK, H, (0, my, mz + 0.04))
        self.mouths['closed'] = box(p + 'mclosed', (0.1, 0.012, 0.018), (0, my, mz), BLACK, H, 0.005)
        mouth_in = mat((0.3, 0.04, 0.07), 0.5)
        tongue = mat((1, 0.45, 0.55), 0.4)
        teeth = mat((1, 0.98, 0.94), 0.3)

        def opening(key, sx, sz, top_teeth=True, tooth_crooked=False, lower=0.0):
            g = empty(p + 'm_' + key, (0, my, mz), H)
            sphere(p + 'mi_' + key, 1, (0, 0, 0), (0, 0, 0), g, (sx, 0.012, sz), material=mouth_in)
            sphere(p + 'mt_' + key, 1, (0, -0.004, -sz * 0.45 + lower), (0, 0, 0), g, (sx * 0.6, 0.008, sz * 0.35),
                   material=tongue)
            if top_teeth:
                box(p + 'tt_' + key, (sx * 1.3, 0.008, sz * 0.32), (0, -0.006, sz * 0.62), (0, 0, 0), g, 0.004, material=teeth)
                if tooth_crooked:
                    box(p + 'ct_' + key, (sx * 0.35, 0.009, sz * 0.5), (sx * 0.35, -0.009, sz * 0.32), (0, 0, 0), g, 0.004,
                        material=teeth, rot=(0, rad(18), 0))
            return g
        self.crooked = False
        self._opening = opening
        self.mouths['open'] = opening('open', 0.07, 0.055)
        self.mouths['o'] = opening('o', 0.04, 0.048, top_teeth=False)
        self.mouths['laugh'] = opening('laugh', 0.095, 0.06)
        self.mouths['fear'] = opening('fear', 0.08, 0.03)
        cry = opening('cry', 0.075, 0.045)
        self.mouths['cry'] = cry
        self.extra = []
        R.scale = (scale, scale, scale)

    def add_crooked_tooth(self):
        """a single crooked front tooth, visible in every open mouth"""
        teeth = mat((1, 0.98, 0.94), 0.3)
        for k in ('open', 'laugh', 'fear', 'cry'):
            g = self.mouths[k]
            box(self.p + 'crook_' + k, (0.026, 0.01, 0.034), (0.02, -0.01, 0.018), (0, 0, 0), g, 0.004, material=teeth,
                rot=(0, rad(16), 0))

    # ------------------------------------------------------------------ pose
    def pose(self, loc=(0, 0, 0), rotz=0.0, armN=(0, 0, 0), armP=(0, 0, 0), legN=(0, 0, 0), legP=(0, 0, 0),
             head=(0, 0, 0), mouth='closed', blink=0.0, brows=0.0, body=(0, 0, 0), body_loc=(0, 0, 0),
             look=(0.0, 0.0), tears=0.0, squash=1.0):
        self.root.location = loc
        self.root.rotation_euler = (0, 0, rotz)
        s = self.scale
        self.root.scale = (s, s, s)
        self.body.rotation_euler = body
        self.body.location = body_loc
        self.body.scale = (1.0 / math.sqrt(squash), 1.0 / math.sqrt(squash), squash)
        self.armN.rotation_euler = armN
        self.armP.rotation_euler = armP
        self.legN.rotation_euler = legN
        self.legP.rotation_euler = legP
        self.head.rotation_euler = head
        for k, o in self.mouths.items():
            v = 1.0 if k == mouth else 0.0
            o.scale = (v, v, v) if v else (0.001, 0.001, 0.001)
        self.eyes.scale = (1, 1, max(0.08, 1 - blink))
        e = self.D['eye']
        for i, pu in enumerate(self.pupils):
            base = -self.D['head_w'] * 0.2 if i == 0 else self.D['head_w'] * 0.2
            pu.location = (base + look[0] * 0.025 * e, -0.008, -0.004 * e + look[1] * 0.025 * e)
        # brows: >0 worried (inner ends up), <0 angry; |brows| also raises them
        self.brows[0].rotation_euler = (0, rad(-20) * brows, 0)
        self.brows[1].rotation_euler = (0, rad(20) * brows, 0)
        for b in self.brows:
            b.location.z = self.brow_z + 0.03 * abs(brows)
        t = clamp(tears)
        self.tears.scale = (t, t, t) if t > 0.01 else (0.001, 0.001, 0.001)

    def hide(self):
        self.root.location = (0, 0, -300)

    def nodes(self):
        return [self.root, self.body, self.armN, self.armP, self.legN, self.legP, self.head, self.eyes, self.tears] + \
               self.pupils + self.brows + list(self.mouths.values()) + self.extra

    def hand(self, side, local=None):
        a = self.armP if side == 'P' else self.armN
        return a.matrix_world @ Vector(local or self.hand_local)

    def head_top(self):
        return self.D['head_h']

    def meshes(self):
        return descendants(self.root)


def arm(fwd_deg, side_deg=0.0, roll=0.0):
    return (rad(-fwd_deg), rad(side_deg), rad(roll))


def hair_locks(name, parent, D, color, n=16, seed=1, fringe=True, back=True, top_lift=0.0, length=1.0, messy=0.0):
    """hair: a soft cap over the top/back of the head, combed strands (locks) lying on it, optional fringe
    above the brows (never over the eyes) and optional messy tufts"""
    random.seed(seed)
    HW, HH, HD = D['head_w'], D['head_h'], D['head_d']
    m = fabric(color, 'cotton', 0.5, name=name + '_mat')
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Coat Weight'].default_value = 0.3
    dk = tuple(v * 0.6 for v in color)
    lk = tuple(min(1, v * 1.35 + 0.03) for v in color)
    out = []
    out.append(box(name + 'cap', (HW + 0.05, HD + 0.05, 0.16), (0, 0.015, HH + 0.02 + top_lift), (0, 0, 0), parent, 0.075,
                   material=m))
    if back:
        out.append(box(name + 'back', (HW + 0.05, 0.13, HH * 0.78 * length), (0, HD / 2 + 0.02, HH * 0.6 - 0.1 * (length - 1)),
                       (0, 0, 0), parent, 0.06, material=m))
    # combed strands: curves running from the front hairline over the crown to the back
    for k in range(n):
        x = (k / max(1, n - 1) - 0.5) * (HW - 0.02)
        z0 = HH + 0.1 + top_lift
        pts = [(x * 0.9, -HD / 2 + 0.03, z0 - 0.02), (x, -HD * 0.15, z0 + 0.012), (x * 1.02, HD * 0.25, z0 + 0.005),
               (x * 1.03, HD / 2 + 0.07, z0 - 0.08)]
        if back:
            pts.append((x * 1.03, HD / 2 + 0.09, HH * 0.3))
        col = lk if k % 3 == 0 else dk
        out.append(curve_obj('%sstr%d' % (name, k), pts, 0.016, col, parent, rough=0.45))
    if fringe:
        for k in range(6):
            x = (k - 2.5) * HW * 0.15
            out.append(box('%sfr%d' % (name, k), (0.12, 0.07, 0.11), (x, -HD / 2 + 0.035, HH - 0.005 + random.uniform(-0.008, 0.015)),
                           (0, 0, 0), parent, 0.035, rot=(rad(-25), random.uniform(-0.25, 0.25), random.uniform(-0.2, 0.2)),
                           material=m))
    for k in range(int(messy)):
        x = random.uniform(-HW * 0.4, HW * 0.4); y = random.uniform(-HD * 0.2, HD * 0.4)
        out.append(box('%stuft%d' % (name, k), (0.1, 0.18, 0.08), (x, y, HH + 0.13 + top_lift), (0, 0, 0), parent, 0.035,
                       rot=(random.uniform(-0.6, 0.2), random.uniform(-0.5, 0.5), random.uniform(0, 3)), material=m))
    return out


# ---------------------------------------------------------------- the cast
def build_nico(p='nico_'):
    """Nico (10): shorter and big-headed; yellow wet raincoat with patches and an axolotl hood, blue boots,
    messy black hair, net backpack, flashlight in the right hand, one crooked tooth, huge eyes."""
    D = dict(leg_h=0.6, leg_w=0.4, torso_w=0.84, torso_h=0.72, torso_d=0.44, arm_w=0.38, arm_h=0.7,
             head_w=0.84, head_h=0.76, head_d=0.74, eye=1.45)
    yel = (1.0, 0.78, 0.06)
    B = Biped(p, (0.86, 0.6, 0.4), yel, (0.16, 0.22, 0.42), shoes=(0.1, 0.36, 0.95), scale=0.62, dims=D,
              top_kind='rain', bottom_kind='denim', sole=(0.95, 0.95, 0.9), shoe_h=0.24)
    B.add_crooked_tooth()
    H, Bd = B.head, B.body
    HW, HH, HD = D['head_w'], D['head_h'], D['head_d']
    rain = fabric(yel, 'rain')
    # hood (up) framing the face, with axolotl gills (3 frilly pink branches per side) on top
    hood = empty(p + 'hood', (0, 0, 0), H)
    box(p + 'hood_shell', (HW + 0.22, HD + 0.04, HH + 0.22), (0, 0.09, HH / 2 + 0.08), (0, 0, 0), hood, 0.17, material=rain)
    rim = fabric((0.95, 0.62, 0.04), 'rain')
    box(p + 'hood_rimT', (HW + 0.26, 0.12, 0.17), (0, -HD / 2 + 0.08, HH + 0.1), (0, 0, 0), hood, 0.075, material=rim)
    for sx in (-1, 1):
        box(p + 'hood_rimS%d' % sx, (0.15, 0.12, HH * 0.95), (sx * (HW / 2 + 0.08), -HD / 2 + 0.08, HH * 0.52), (0, 0, 0), hood,
            0.07, material=rim)
        box(p + 'drawst%d' % sx, (0.025, 0.025, 0.2), (sx * (HW / 2 + 0.02), -HD / 2 + 0.02, -0.12), (0.95, 0.95, 0.9), hood, 0.01)
        sphere(p + 'drawtg%d' % sx, 0.028, (sx * (HW / 2 + 0.02), -HD / 2 + 0.02, -0.23), (0.95, 0.4, 0.1), hood, seg=10)
    pink = mat((1.0, 0.5, 0.62), 0.45)
    pink2 = mat((1.0, 0.36, 0.5), 0.45)
    for sx in (-1, 1):
        g = empty(p + 'gills%d' % sx, (sx * (HW / 2 + 0.1), 0.06, HH * 0.72), hood)
        for k in range(3):
            st = empty(p + 'gill%d_%d' % (sx, k), (0, 0, 0), g)
            st.rotation_euler = (0, sx * rad(25 + 33 * k), 0)
            cyl(p + 'gstem%d_%d' % (sx, k), 0.045, 0.4, (0, 0, 0.2), (0, 0, 0), st, verts=12, material=pink, r2=0.025)
            for j in range(5):
                for side in (-1, 1):
                    sphere(p + 'gfr%d_%d_%d_%d' % (sx, k, j, side), 0.05 - 0.006 * j,
                           (0.05 * side, 0, 0.07 + 0.075 * j), (0, 0, 0), st, (1.3, 0.45, 0.6), material=pink2, seg=10)
    # messy fringe peeking from the hood (above the brows, never over the eyes)
    hair = fabric((0.05, 0.05, 0.07), 'cotton', 0.5, name=p + 'hair')
    random.seed(4)
    for k in range(7):
        x = (k - 3) * HW * 0.12
        box(p + 'fr%d' % k, (0.12, 0.08, 0.13), (x, -HD / 2 + 0.04, HH - 0.01 + random.uniform(-0.01, 0.025)), (0, 0, 0), H, 0.035,
            rot=(rad(-30), random.uniform(-0.4, 0.4), random.uniform(-0.3, 0.3)), material=hair)
    # raincoat details: toggles, zip, pockets, patches, wet sheen
    T = D['leg_h'] + D['torso_h'] / 2
    fy = -D['torso_d'] / 2
    box(p + 'zip', (0.03, 0.012, D['torso_h'] - 0.06), (0, fy - 0.006, T), (0.7, 0.7, 0.72), Bd, 0.004, metal=0.9, rough=0.3)
    box(p + 'zippull', (0.035, 0.015, 0.07), (0, fy - 0.014, T + D['torso_h'] / 2 - 0.1), (0.7, 0.7, 0.72), Bd, 0.006,
        metal=0.9, rough=0.3)
    for sx in (-1, 1):
        box(p + 'pocket%d' % sx, (0.22, 0.03, 0.17), (sx * 0.24, fy - 0.012, T - 0.18), (0, 0, 0), Bd, 0.015, material=rain)
        box(p + 'pflap%d' % sx, (0.24, 0.04, 0.06), (sx * 0.24, fy - 0.018, T - 0.08), (0, 0, 0), Bd, 0.012,
            material=fabric((0.95, 0.68, 0.05), 'rain'))
    patch = fabric((1.0, 0.55, 0.12), 'cotton')
    box(p + 'patch1', (0.16, 0.02, 0.14), (-0.26, fy - 0.014, T + 0.16), (0, 0, 0), Bd, 0.01, material=patch, rot=(0, rad(8), 0))
    stitch_line(p + 'ps1a', (-0.34, fy - 0.026, T + 0.23), (-0.18, fy - 0.026, T + 0.24), Bd, 5)
    stitch_line(p + 'ps1b', (-0.34, fy - 0.026, T + 0.09), (-0.18, fy - 0.026, T + 0.1), Bd, 5)
    patch2 = fabric((0.35, 0.65, 0.9), 'denim')
    box(p + 'patch2', (0.12, 0.12, 0.02), (0, 0, 0), (0, 0, 0), B.armN, 0.008, material=patch2)
    B.armN.children[-1].location = (0, -D['arm_w'] / 2 - 0.006, -0.2)
    B.armN.children[-1].rotation_euler = (PI / 2, 0, rad(10))
    # net backpack on the back
    bp = empty(p + 'pack', (0, D['torso_d'] / 2 + 0.06, T + 0.05), Bd)
    box(p + 'packframe', (0.58, 0.07, 0.62), (0, 0.0, 0), (0.15, 0.45, 0.5), bp, 0.03)
    net = box(p + 'net', (0.52, 0.2, 0.52), (0, 0.12, -0.02), (1.0, 0.45, 0.1), bp, 0.0)
    w = net.modifiers.new('wire', 'WIREFRAME'); w.thickness = 0.016
    for k in range(2):
        sphere(p + 'float%d' % k, 0.07, (-0.1 + 0.2 * k, 0.13, -0.15), (0.95, 0.95, 0.9), bp, seg=12)
    for sx in (-1, 1):
        box(p + 'strap%d' % sx, (0.07, 0.03, D['torso_h'] * 0.9), (sx * 0.24, fy - 0.01, T + 0.02), (0.12, 0.38, 0.45), Bd, 0.01)
    # flashlight in the right hand (P side), pointing forward; the light is a spot parented to it
    fl = empty(p + 'flash', B.hand_local, B.armP)
    fl.location = (0, -0.06, -D['arm_h'] + 0.14)
    fl.rotation_euler = (PI / 2, 0, 0)          # its +Z points along the hand's -Y (forward)
    cyl(p + 'fl_body', 0.07, 0.36, (0, 0, 0.02), (0.2, 0.22, 0.25), fl, verts=16, material=mat((0.2, 0.22, 0.25), 0.4, metal=0.6))
    cyl(p + 'fl_head', 0.095, 0.12, (0, 0, 0.24), (0.85, 0.2, 0.15), fl, verts=20, r2=0.06)
    cyl(p + 'fl_lens', 0.08, 0.02, (0, 0, 0.3), (1, 0.95, 0.8), fl, verts=20, emit=6.0)
    sd = bpy.data.lights.new(p + 'flashlight', 'SPOT')
    sd.energy = 0.0; sd.spot_size = rad(38); sd.spot_blend = 0.5; sd.color = (1.0, 0.92, 0.75); sd.shadow_soft_size = 0.03
    so = bpy.data.objects.new(p + 'flashlight', sd)
    link(so, fl)
    so.location = (0, 0, 0.32)
    so.rotation_euler = (0, 0, 0)               # spot shines along local -Z...
    so.rotation_euler = (PI, 0, 0)              # ...so flip it to shine along the flashlight's +Z
    B.flash = fl
    B.flashlight = so
    return B


def build_chela():
    """Abuela Chela: grey braid, wrinkles, worn orange boatwoman's vest with patches, white shirt."""
    B = Biped('chela_', (0.7, 0.48, 0.33), (0.92, 0.9, 0.85), (0.22, 0.25, 0.32), shoes=(0.28, 0.2, 0.15), scale=0.7,
              top_kind='cotton', bottom_kind='cotton')
    D = B.D
    H, Bd = B.head, B.body
    HW, HH, HD = D['head_w'], D['head_h'], D['head_d']
    gray = (0.78, 0.78, 0.8)
    hair_locks('chela_hair', H, D, gray, n=11, seed=3, fringe=False)
    gm = fabric(gray, 'cotton', 0.55, name='chela_hair_mat')
    for sx in (-1, 1):
        box('chela_side%d' % sx, (0.06, HD * 0.6, HH * 0.55), (sx * (HW / 2 + 0.015), 0.08, HH * 0.6), (0, 0, 0), H, 0.03, material=gm)
    box('chela_part', (0.02, HD * 0.8, 0.02), (0, 0, HH + 0.1), (0.6, 0.6, 0.62), H, 0.005)
    br = empty('chela_braid', (0, HD / 2 + 0.06, HH * 0.6), H)
    for k in range(8):
        box('chela_br%d' % k, (0.15 - k * 0.008, 0.13, 0.13), (0.035 * (-1) ** k, 0.03, -0.11 * k), (0, 0, 0), br, 0.05,
            rot=(0, 0.4 * (-1) ** k, 0), material=gm)
    box('chela_tie', (0.12, 0.12, 0.05), (0, 0.03, -0.92), (0.9, 0.15, 0.15), br, 0.02)
    # wrinkles: forehead lines, crow's feet, smile lines
    wr = (0.5, 0.33, 0.22)
    fy = B.fy
    for k in range(2):
        pts = [(x, 0, 0.012 * math.cos(x * 9)) for x in [(-0.13 + 0.026 * i) for i in range(11)]]
        curve_obj('chela_fh%d' % k, pts, 0.005, wr, H, (0, fy - 0.003, HH * 0.84 + 0.035 * k))
    for sx in (-1, 1):
        for k in range(2):
            curve_obj('chela_cf%d_%d' % (sx, k), [(0, 0, 0), (sx * 0.04, 0, 0.01 - 0.02 * k)], 0.004, wr, H,
                      (sx * (HW * 0.2 + 0.09), fy - 0.003, HH * 0.5 + 0.01))
        curve_obj('chela_sl%d' % sx, [(0, 0, 0), (sx * 0.02, 0, -0.05), (sx * 0.01, 0, -0.09)], 0.005, wr, H,
                  (sx * 0.12, fy - 0.003, HH * 0.32))
    # worn boat vest: faded orange, darker grime, patches, reflective strips, buckles, frayed hem
    vest = fabric((0.95, 0.42, 0.06), 'worn')
    T = D['leg_h'] + D['torso_h'] / 2
    TD, TW, TH = D['torso_d'], D['torso_w'], D['torso_h']
    for sx in (-1, 1):
        box('chela_vestF%d' % sx, (0.34, 0.08, TH * 0.95), (sx * 0.27, -TD / 2 - 0.02, T), (0, 0, 0), Bd, 0.04, material=vest)
        box('chela_vestS%d' % sx, (0.08, TD + 0.08, TH * 0.95), (sx * (TW / 2 + 0.02), 0, T), (0, 0, 0), Bd, 0.03, material=vest)
        box('chela_strip%d' % sx, (0.3, 0.09, 0.05), (sx * 0.27, -TD / 2 - 0.065, T - 0.15), (0.85, 0.85, 0.8), Bd, 0.015, emit=0.2)
        box('chela_buckle%d' % sx, (0.08, 0.04, 0.05), (sx * 0.08, -TD / 2 - 0.07, T + 0.05), (0.1, 0.1, 0.1), Bd, 0.01)
    box('chela_vestB', (TW + 0.06, 0.08, TH * 0.95), (0, TD / 2 + 0.02, T), (0, 0, 0), Bd, 0.04, material=vest)
    box('chela_vpatch', (0.14, 0.02, 0.12), (0.3, -TD / 2 - 0.066, T + 0.18), (0, 0, 0), Bd, 0.008,
        material=fabric((0.55, 0.32, 0.15), 'cotton'), rot=(0, rad(-10), 0))
    stitch_line('chela_vps', (0.23, -TD / 2 - 0.078, T + 0.25), (0.37, -TD / 2 - 0.078, T + 0.24), Bd, 5)
    # shirt collar
    for sx in (-1, 1):
        box('chela_collar%d' % sx, (0.18, 0.06, 0.05), (sx * 0.1, -TD / 2 + 0.02, D['leg_h'] + TH - 0.02), (0.95, 0.94, 0.9),
            Bd, 0.015, rot=(0, sx * rad(20), 0))
    return B


def build_beto():
    """Beto: red cap, denim jacket with pockets and buttons, backpack, grey trousers, sneakers."""
    B = Biped('beto_', (0.9, 0.66, 0.46), (0.25, 0.42, 0.7), (0.38, 0.36, 0.34), shoes=(0.92, 0.92, 0.9), scale=0.6,
              top_kind='denim', bottom_kind='cotton', sole=(0.85, 0.2, 0.2))
    D = B.D
    H, Bd = B.head, B.body
    HW, HH, HD = D['head_w'], D['head_h'], D['head_d']
    hair_locks('beto_hair', H, D, (0.22, 0.13, 0.06), n=7, seed=7, fringe=False, messy=3)
    red = fabric((0.88, 0.08, 0.08), 'cotton')
    box('beto_cap', (HW + 0.06, HD + 0.04, 0.2), (0, 0.01, HH + 0.06), (0, 0, 0), H, 0.08, material=red)
    box('beto_brim', (HW * 0.82, 0.3, 0.05), (0, -HD / 2 - 0.12, HH + 0.02), (0, 0, 0), H, 0.015, material=red)
    sphere('beto_capbtn', 0.03, (0, 0.01, HH + 0.17), (0.88, 0.08, 0.08), H)
    box('beto_capseam', (0.014, HD + 0.05, 0.012), (0, 0.01, HH + 0.16), (0.6, 0.05, 0.05), H, 0.004)
    T = D['leg_h'] + D['torso_h'] / 2
    TD = D['torso_d']
    fy = -TD / 2
    jean = (0.25, 0.42, 0.7)
    for sx in (-1, 1):
        box('beto_pocket%d' % sx, (0.2, 0.02, 0.17), (sx * 0.22, fy - 0.01, T + 0.12), (0, 0, 0), Bd, 0.01, material=fabric(jean, 'denim'))
        box('beto_pflap%d' % sx, (0.22, 0.03, 0.06), (sx * 0.22, fy - 0.016, T + 0.2), (0, 0, 0), Bd, 0.01,
            material=fabric((0.2, 0.35, 0.6), 'denim'))
        sphere('beto_pbtn%d' % sx, 0.018, (sx * 0.22, fy - 0.035, T + 0.19), (0.8, 0.6, 0.25), Bd, metal=0.8)
        box('beto_collar%d' % sx, (0.22, 0.06, 0.06), (sx * 0.12, fy + 0.03, D['leg_h'] + D['torso_h'] - 0.02),
            (0, 0, 0), Bd, 0.02, material=fabric((0.2, 0.35, 0.6), 'denim'), rot=(0, sx * rad(18), 0))
        stitch_line('beto_st%d' % sx, (sx * 0.12, fy - 0.012, T - 0.38), (sx * 0.12, fy - 0.012, T + 0.38), Bd, 10,
                    color=(0.9, 0.6, 0.25))
    for k in range(4):
        sphere('beto_btn%d' % k, 0.022, (0.035, fy - 0.012, T - 0.3 + 0.19 * k), (0.8, 0.6, 0.25), Bd, metal=0.8)
    box('beto_placket', (0.06, 0.015, D['torso_h'] - 0.06), (0.0, fy - 0.006, T), (0, 0, 0), Bd, 0.006, material=fabric((0.2, 0.35, 0.6), 'denim'))
    # backpack
    bp = empty('beto_pack', (0, TD / 2 + 0.13, T + 0.02), Bd)
    box('beto_packb', (0.6, 0.24, 0.66), (0, 0, 0), (0, 0, 0), bp, 0.08, material=fabric((0.95, 0.6, 0.1), 'cotton'))
    box('beto_packp', (0.44, 0.08, 0.26), (0, 0.15, -0.14), (0, 0, 0), bp, 0.04, material=fabric((0.15, 0.55, 0.45), 'cotton'))
    box('beto_packz', (0.4, 0.012, 0.02), (0, 0.195, -0.02), (0.7, 0.7, 0.72), bp, 0.004, metal=0.9)
    for sx in (-1, 1):
        box('beto_strap%d' % sx, (0.07, 0.03, D['torso_h'] * 0.9), (sx * 0.28, fy - 0.012, T), (0.95, 0.6, 0.1), Bd, 0.01)
    return B


def build_maru():
    """Maru: two braids with ribbons, white embroidered dress, sandals."""
    B = Biped('maru_', (0.8, 0.56, 0.38), (0.97, 0.96, 0.94), (0.97, 0.96, 0.94), shoes=(0.6, 0.38, 0.22), scale=0.6,
              top_kind='cotton', bottom_kind='cotton', sole=(0.35, 0.2, 0.12), shoe_h=0.14)
    D = B.D
    H, Bd = B.head, B.body
    HW, HH, HD = D['head_w'], D['head_h'], D['head_d']
    hm = fabric((0.12, 0.07, 0.05), 'cotton', 0.5, name='maru_hair_mat')
    hair_locks('maru_hair', H, D, (0.12, 0.07, 0.05), n=10, seed=11, fringe=True)
    box('maru_part', (0.02, HD * 0.8, 0.02), (0, -0.02, HH + 0.1), (0.5, 0.35, 0.25), H, 0.005)
    for sx in (-1, 1):
        box('maru_side%d' % sx, (0.06, HD * 0.7, HH * 0.6), (sx * (HW / 2 + 0.015), 0.06, HH * 0.6), (0, 0, 0), H, 0.03, material=hm)
        br = empty('maru_braid%d' % sx, (sx * (HW / 2 + 0.03), 0.12, HH * 0.4), H)
        for k in range(7):
            box('maru_br%d_%d' % (sx, k), (0.12 - k * 0.006, 0.11, 0.11), (0.03 * (-1) ** k, 0, -0.095 * k), (0, 0, 0), br, 0.045,
                rot=(0, 0.4 * (-1) ** k, 0), material=hm)
        box('maru_ribbon%d' % sx, (0.16, 0.05, 0.08), (0, 0, -0.7), (0.15, 0.7, 0.85), br, 0.02)
        for j in (-1, 1):
            box('maru_rtail%d_%d' % (sx, j), (0.04, 0.03, 0.12), (0.04 * j, 0, -0.79), (0.15, 0.7, 0.85), br, 0.01, rot=(0, 0.4 * j, 0))
    # embroidered dress: skirt + rows of little stitched flowers on the yoke, hem and cuffs
    box('maru_skirt', (D['torso_w'] + 0.14, D['torso_d'] + 0.16, 0.46), (0, 0, D['leg_h'] - 0.08), (0.97, 0.96, 0.94), Bd, 0.08)
    cols = [(0.95, 0.2, 0.35), (1.0, 0.75, 0.1), (0.2, 0.55, 0.95), (0.95, 0.45, 0.1), (0.6, 0.25, 0.8)]
    leaf = (0.2, 0.65, 0.3)

    def flower(name, loc, parent, c, sz=0.028, axis='y'):
        g = empty(name, loc, parent)
        if axis == 'x':
            g.rotation_euler = (0, 0, PI / 2)
        for k in range(5):
            a_ = k * 2 * PI / 5
            sphere(name + 'p%d' % k, 1, (sz * math.cos(a_), 0, sz * math.sin(a_)), c, g, (sz * 0.75, 0.008, sz * 0.75), seg=8)
        sphere(name + 'c', 1, (0, -0.004, 0), (1.0, 0.9, 0.3), g, (sz * 0.5, 0.008, sz * 0.5), seg=8)
        for j in (-1, 1):
            sphere(name + 'l%d' % j, 1, (j * sz * 1.7, 0.002, -sz * 0.6), leaf, g, (sz * 0.7, 0.006, sz * 0.35), seg=8)
    sk_y = -(D['torso_d'] + 0.16) / 2 - 0.004
    for k in range(6):
        flower('maru_fh%d' % k, (-0.4 + 0.16 * k, sk_y, D['leg_h'] - 0.25), Bd, cols[k % 5])
    ty = -D['torso_d'] / 2 - 0.004
    for k in range(5):
        flower('maru_fy%d' % k, (-0.3 + 0.15 * k, ty, D['leg_h'] + D['torso_h'] - 0.12), Bd, cols[(k + 2) % 5], 0.024)
    curve_obj('maru_yokeline', [(-0.42, ty, D['leg_h'] + D['torso_h'] - 0.2), (0.42, ty, D['leg_h'] + D['torso_h'] - 0.2)],
              0.006, (0.95, 0.2, 0.35), Bd)
    curve_obj('maru_hemline', [(-0.52, sk_y, D['leg_h'] - 0.17), (0.52, sk_y, D['leg_h'] - 0.17)], 0.006, (0.2, 0.55, 0.95), Bd)
    for ai, a in enumerate((B.armN, B.armP)):
        for k in range(2):
            flower('maru_fc%d_%d' % (ai, k), (-0.08 + 0.16 * k, -D['arm_w'] / 2 - 0.016, -D['arm_h'] + 0.36), a, cols[(k + ai) % 5], 0.022)
    return B


# coral transformation and branches: same mechanism as v1, but keeps textured base colours
def add_coral(B, level_obj):
    from .characters import add_coral as _ac
    # make add_coral aware of linked base colours: temporarily store the link source
    return _ac(B, level_obj)


def coral_branches(B, n=14, seed=5):
    random.seed(seed)
    out = []
    D = B.D
    LH, TH = D['leg_h'], D['torso_h']
    parts = [(B.legN, (-0.18, 0.18), (-LH + 0.1, -0.1)), (B.legP, (-0.18, 0.18), (-LH + 0.1, -0.1)),
             (B.body, (-0.4, 0.4), (LH + 0.1, LH + TH - 0.1)), (B.armN, (-0.18, 0.18), (-D['arm_h'] + 0.3, -0.1)),
             (B.armP, (-0.18, 0.18), (-D['arm_h'] + 0.3, -0.1)), (B.head, (-0.25, 0.25), (D['head_h'] * 0.7, D['head_h'] + 0.1))]
    for k in range(n):
        par, xr, zr = parts[k % len(parts)]
        g = empty(B.p + 'cb%d' % k, (random.uniform(*xr), random.choice([-0.24, 0.24]) if par is not B.head else 0.22,
                                       random.uniform(*zr)), par)
        if par is B.head and g.location.y < 0:
            g.location.y = 0.22
        for j in range(3):
            a = random.uniform(0, 2 * PI)
            cyl(B.p + 'cbr%d_%d' % (k, j), 0.025, 0.16, (0.04 * math.cos(a), 0.0, 0.07), CORAL, g,
                rot=(random.uniform(-0.7, 0.7), random.uniform(-0.7, 0.7), 0), verts=8, rough=0.8)
            sphere(B.p + 'cbt%d_%d' % (k, j), 0.035, (0.04 * math.cos(a) + random.uniform(-0.05, 0.05), 0, 0.15),
                   (1, 0.6, 0.65), g, rough=0.8, seg=8)
        out.append(g)
        B.extra.append(g)
    return out
