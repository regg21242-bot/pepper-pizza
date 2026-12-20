"""El eco del cerro: sets. Painterly brush-stroke sky, mosaic plaza, colourful houses, the hill with the cave,
the cave mouth and Nico's bedroom. All original, procedural."""
import bpy, bmesh, math, random
from mathutils import Vector, noise
from .common import box, sphere, cyl, curve_obj, mesh_obj, empty, mat, lrgb, point_light, link, rad, PI

SC = bpy.context.scene

# ------------------------------------------------------------------ painterly sky
SKIES = {
    #        horizon            mid                 zenith              stroke-light         stroke-dark
    'day':    ((0.98, 0.93, 0.80), (0.42, 0.68, 0.95), (0.12, 0.33, 0.78), (1.0, 1.0, 1.0), (0.2, 0.45, 0.85)),
    'sunset': ((1.0, 0.78, 0.35), (0.95, 0.32, 0.18), (0.55, 0.1, 0.22), (1.0, 0.85, 0.55), (0.6, 0.08, 0.12)),
    'night':  ((0.12, 0.18, 0.42), (0.05, 0.09, 0.3), (0.02, 0.03, 0.14), (0.2, 0.32, 0.7), (0.02, 0.04, 0.16)),
    'dawn':   ((1.0, 0.85, 0.6), (0.98, 0.6, 0.6), (0.4, 0.45, 0.8), (1.0, 0.95, 0.85), (0.75, 0.45, 0.6)),
}
CLOUD = {  # painted clouds: shadow colour, light colour, amount
    'day': ((0.78, 0.86, 0.98), (1.0, 1.0, 1.0), 1.0),
    'sunset': ((0.85, 0.3, 0.35), (1.0, 0.85, 0.5), 0.9),
    'night': ((0.08, 0.14, 0.38), (0.25, 0.38, 0.78), 0.5),
    'dawn': ((0.95, 0.6, 0.65), (1.0, 0.92, 0.8), 0.9),
}
LIGHT = {  # world light colour/strength seen by objects (not the camera), sun energy, sun colour, sun elevation
    'day':    ((0.62, 0.75, 1.0), 0.55, 4.2, (1.0, 0.93, 0.8), 52),
    'sunset': ((1.0, 0.55, 0.45), 0.45, 3.6, (1.0, 0.55, 0.3), 10),
    'night':  ((0.25, 0.38, 0.9), 0.30, 0.9, (0.55, 0.7, 1.0), 38),
    'dawn':   ((1.0, 0.75, 0.75), 0.45, 3.0, (1.0, 0.7, 0.5), 8),
}


def _n(nt, kind, loc=(0, 0), **inp):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in inp.items():
        n.inputs[k].default_value = v
    return n


def build_sky():
    w = bpy.data.worlds.new('eco_world')
    SC.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = _n(nt, 'ShaderNodeOutputWorld', (1600, 0))
    tc = _n(nt, 'ShaderNodeTexCoord', (-1600, 0))
    sep = _n(nt, 'ShaderNodeSeparateXYZ', (-1400, 0))
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    # elevation 0..1
    el = _n(nt, 'ShaderNodeMath', (-1200, 200)); el.operation = 'MAXIMUM'; el.inputs[1].default_value = 0.0
    nt.links.new(sep.outputs['Z'], el.inputs[0])
    # sky-dome projection (dir.xy / (dir.z + 0.25)) for the strokes
    dz = _n(nt, 'ShaderNodeMath', (-1200, -100)); dz.operation = 'ADD'; dz.inputs[1].default_value = 0.28
    nt.links.new(sep.outputs['Z'], dz.inputs[0])
    px = _n(nt, 'ShaderNodeMath', (-1000, -50)); px.operation = 'DIVIDE'
    py = _n(nt, 'ShaderNodeMath', (-1000, -200)); py.operation = 'DIVIDE'
    nt.links.new(sep.outputs['X'], px.inputs[0]); nt.links.new(dz.outputs[0], px.inputs[1])
    nt.links.new(sep.outputs['Y'], py.inputs[0]); nt.links.new(dz.outputs[0], py.inputs[1])
    comb = _n(nt, 'ShaderNodeCombineXYZ', (-800, -100))
    nt.links.new(px.outputs[0], comb.inputs['X']); nt.links.new(py.outputs[0], comb.inputs['Y'])
    # brush strokes: swirl the dome coordinate (rotate by a slow noise angle), then streak it with a stretched noise
    nz = _n(nt, 'ShaderNodeTexNoise', (-600, 200), Scale=0.45, Detail=1.0, Roughness=0.4)
    nt.links.new(comb.outputs[0], nz.inputs['Vector'])
    ang = _n(nt, 'ShaderNodeMath', (-450, 200)); ang.operation = 'MULTIPLY'; ang.inputs[1].default_value = 7.0
    nt.links.new(nz.outputs['Fac'], ang.inputs[0])
    rot = _n(nt, 'ShaderNodeVectorRotate', (-250, 100)); rot.rotation_type = 'Z_AXIS'
    nt.links.new(comb.outputs[0], rot.inputs['Vector']); nt.links.new(ang.outputs[0], rot.inputs['Angle'])
    mp = _n(nt, 'ShaderNodeMapping', (-50, 100))
    mp.inputs['Scale'].default_value = (2.0, 30.0, 1.0)
    nt.links.new(rot.outputs[0], mp.inputs['Vector'])
    wave = _n(nt, 'ShaderNodeTexNoise', (150, 100), Scale=1.6, Detail=6.0, Roughness=0.62)
    nt.links.new(mp.outputs[0], wave.inputs['Vector'])
    # painted clouds: low-frequency blobs (also swirled) that switch the stroke palette to the light colour
    cl = _n(nt, 'ShaderNodeTexNoise', (150, 400), Scale=0.9, Detail=3.0, Roughness=0.55)
    nt.links.new(rot.outputs[0], cl.inputs['Vector'])
    clr = _n(nt, 'ShaderNodeMapRange', (350, 400))
    clr.inputs['From Min'].default_value = 0.52; clr.inputs['From Max'].default_value = 0.62
    nt.links.new(cl.outputs['Fac'], clr.inputs['Value'])
    cla = _n(nt, 'ShaderNodeMath', (500, 400)); cla.operation = 'MULTIPLY'; cla.inputs[1].default_value = 1.0
    nt.links.new(clr.outputs[0], cla.inputs[0])
    # base gradient by elevation
    grad = _n(nt, 'ShaderNodeValToRGB', (-800, 400))
    nt.links.new(el.outputs[0], grad.inputs['Fac'])
    # stroke colour ramp (dark stroke / mid / light stroke) multiplied over the gradient
    strk = _n(nt, 'ShaderNodeValToRGB', (300, 100))
    nt.links.new(wave.outputs['Fac'], strk.inputs['Fac'])
    m1 = _n(nt, 'ShaderNodeMixRGB', (550, 250)); m1.blend_type = 'MIX'; m1.inputs['Fac'].default_value = 0.55
    nt.links.new(grad.outputs['Color'], m1.inputs['Color1']); nt.links.new(strk.outputs['Color'], m1.inputs['Color2'])
    cloudc = _n(nt, 'ShaderNodeValToRGB', (500, 600))
    nt.links.new(wave.outputs['Fac'], cloudc.inputs['Fac'])
    m2 = _n(nt, 'ShaderNodeMixRGB', (750, 200)); m2.blend_type = 'MIX'
    nt.links.new(cla.outputs[0], m2.inputs['Fac'])
    nt.links.new(m1.outputs[0], m2.inputs['Color1']); nt.links.new(cloudc.outputs['Color'], m2.inputs['Color2'])
    # stars (night): sharp voronoi points, only above the horizon
    vor = _n(nt, 'ShaderNodeTexVoronoi', (300, -450), Scale=90.0)
    vor.feature = 'F1'
    nt.links.new(tc.outputs['Generated'], vor.inputs['Vector'])
    st = _n(nt, 'ShaderNodeMapRange', (500, -450))
    st.inputs['From Min'].default_value = 0.0; st.inputs['From Max'].default_value = 0.035
    st.inputs['To Min'].default_value = 1.0; st.inputs['To Max'].default_value = 0.0
    nt.links.new(vor.outputs['Distance'], st.inputs['Value'])
    stk = _n(nt, 'ShaderNodeMath', (700, -450)); stk.operation = 'MULTIPLY'
    nt.links.new(st.outputs[0], stk.inputs[0]); nt.links.new(el.outputs[0], stk.inputs[1])
    stamt = _n(nt, 'ShaderNodeMath', (850, -450)); stamt.operation = 'MULTIPLY'; stamt.inputs[1].default_value = 0.0
    nt.links.new(stk.outputs[0], stamt.inputs[0])
    starc = _n(nt, 'ShaderNodeMixRGB', (1000, 100)); starc.blend_type = 'ADD'
    starc.inputs['Color2'].default_value = (1.0, 0.95, 0.75, 1)
    nt.links.new(stamt.outputs[0], starc.inputs['Fac']); nt.links.new(m2.outputs[0], starc.inputs['Color1'])
    bg_cam = _n(nt, 'ShaderNodeBackground', (1200, 150), Strength=1.0)
    nt.links.new(starc.outputs[0], bg_cam.inputs['Color'])
    bg_light = _n(nt, 'ShaderNodeBackground', (1200, -100))
    lp = _n(nt, 'ShaderNodeLightPath', (1200, 400))
    mix = _n(nt, 'ShaderNodeMixShader', (1400, 0))
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs['Fac'])
    nt.links.new(bg_light.outputs[0], mix.inputs[1]); nt.links.new(bg_cam.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    sun_d = bpy.data.lights.new('sun', 'SUN'); sun_d.angle = rad(3)
    sun = bpy.data.objects.new('sun', sun_d); link(sun)
    S = dict(grad=grad, strk=strk, cloud=cloudc, cloud_amt=cla, bg_light=bg_light, bg_cam=bg_cam, star=stamt, sun=sun)
    return S


def _ramp(r, cols):
    els = r.color_ramp.elements
    while len(els) < len(cols):
        els.new(0.5)
    for e, (p, c) in zip(els, cols):
        e.position = p
        e.color = lrgb(c)


def set_sky(S, name, sun_yaw=-40.0):
    h, m, z, sl, sd = SKIES[name]
    _ramp(S['grad'], [(0.0, h), (0.3, m), (1.0, z)])
    _ramp(S['strk'], [(0.25, sd), (0.5, m), (0.75, sl)])
    cl = CLOUD[name]
    _ramp(S['cloud'], [(0.3, cl[0]), (0.7, cl[1])])
    S['cloud_amt'].inputs[1].default_value = cl[2]
    lc, ls, se, scol, elev = LIGHT[name]
    S['bg_light'].inputs['Color'].default_value = lrgb(lc)
    S['bg_light'].inputs['Strength'].default_value = ls
    S['bg_cam'].inputs['Strength'].default_value = 1.0 if name != 'night' else 1.3
    S['star'].inputs[1].default_value = 3.0 if name == 'night' else 0.0
    S['sun'].data.energy = se
    S['sun'].data.color = scol
    S['sun'].rotation_euler = (rad(90 - elev), 0, rad(sun_yaw))
    SC.view_settings.exposure = {'day': 0.0, 'sunset': 0.1, 'night': 0.9, 'dawn': 0.15}[name]


def moon(loc=(60, 160, 70), r=7.0):
    m = mat((1.0, 0.96, 0.82), 0.6, emit=3.0)
    o = sphere('moon', r, loc, (0, 0, 0), None, material=m, seg=40)
    halo = sphere('moon_halo', r * 1.6, loc, (0, 0, 0), None, material=_halo_mat(), seg=32)
    o.visible_shadow = False; halo.visible_shadow = False
    return o, halo


def _halo_mat():
    m = bpy.data.materials.new('halo')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = lrgb((0.8, 0.85, 1.0))
    em.inputs['Strength'].default_value = 0.6
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.2
    pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 3.0
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lw.outputs['Facing'], inv.inputs[1]); nt.links.new(inv.outputs[0], pw.inputs[0])
    nt.links.new(pw.outputs[0], mix.inputs['Fac'])
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    m.blend_method = 'BLEND' if hasattr(m, 'blend_method') else None
    return m


# ------------------------------------------------------------------ materials
def vcol_mat(name, rough=0.45, bump=0.0):
    """material that reads per-face colour attribute 'col'"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'col'
    nt.links.new(at.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = 0.45
    return m


def grass_mat():
    m = bpy.data.materials.new('grass')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.35; nz.inputs['Detail'].default_value = 3
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    r = nt.nodes.new('ShaderNodeValToRGB')
    _ramp(r, [(0.3, (0.22, 0.55, 0.12)), (0.55, (0.38, 0.72, 0.18)), (0.75, (0.62, 0.72, 0.25))])
    nt.links.new(nz.outputs['Fac'], r.inputs['Fac'])
    nt.links.new(r.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.85
    bn = nt.nodes.new('ShaderNodeBump'); bn.inputs['Strength'].default_value = 0.25
    nz2 = nt.nodes.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 25
    nt.links.new(tc.outputs['Object'], nz2.inputs['Vector'])
    nt.links.new(nz2.outputs['Fac'], bn.inputs['Height']); nt.links.new(bn.outputs['Normal'], b.inputs['Normal'])
    return m


def rock_mat(base=(0.58, 0.48, 0.38)):
    m = bpy.data.materials.new('rock')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    vo = nt.nodes.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 1.4
    nt.links.new(tc.outputs['Object'], vo.inputs['Vector'])
    r = nt.nodes.new('ShaderNodeValToRGB')
    _ramp(r, [(0.0, tuple(c * 0.7 for c in base)), (0.6, base), (1.0, tuple(min(1, c * 1.2) for c in base))])
    nt.links.new(vo.outputs['Distance'], r.inputs['Fac'])
    nt.links.new(r.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.9
    bn = nt.nodes.new('ShaderNodeBump'); bn.inputs['Strength'].default_value = 0.5
    nt.links.new(vo.outputs['Distance'], bn.inputs['Height']); nt.links.new(bn.outputs['Normal'], b.inputs['Normal'])
    return m


# ------------------------------------------------------------------ mosaic plaza
MOSAIC = [(0.12, 0.45, 0.85), (0.1, 0.65, 0.8), (1.0, 0.8, 0.12), (0.98, 0.52, 0.12), (0.2, 0.75, 0.65),
          (0.95, 0.95, 0.9)]


def plaza(R=11.0, tile=0.42, gap=0.03):
    """round plaza of glazed tiles: concentric ripple rings (the echo) around a spiral centre"""
    bm = bmesh.new()
    random.seed(3)
    cols = []
    n = int(R / tile)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x, y = i * tile, j * tile
            r = math.hypot(x, y)
            if r > R:
                continue
            ring = int((r + 0.6 * math.sin(math.atan2(y, x) * 3 + r * 0.8)) / 1.15)
            if r < 1.6:
                c = MOSAIC[2] if (math.atan2(y, x) * 3 + r * 4) % (2 * PI) < PI else MOSAIC[3]
            else:
                c = [MOSAIC[0], MOSAIC[2], MOSAIC[1], MOSAIC[3], MOSAIC[4], MOSAIC[2]][ring % 6]
            if random.random() < 0.1:
                c = random.choice(MOSAIC)
            k = random.uniform(0.88, 1.08)
            c = tuple(min(1, v * k) for v in c)
            h = 0.06 + random.uniform(0, 0.025)
            s = (tile - gap) / 2
            vs = [bm.verts.new((x + dx * s, y + dy * s, z)) for z in (0, h) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for f in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
                face = bm.faces.new([vs[q] for q in f])
                cols.append(c)
    me = bpy.data.meshes.new('plaza')
    bm.to_mesh(me)
    bm.free()
    at = me.color_attributes.new('col', 'FLOAT_COLOR', 'FACE')
    for k, c in enumerate(cols):
        at.data[k].color = lrgb(c)
    o = bpy.data.objects.new('plaza', me)
    link(o)
    me.materials.append(vcol_mat('tile', 0.25))
    bv = o.modifiers.new('bv', 'BEVEL'); bv.width = 0.012; bv.segments = 1
    # grout base
    cyl('plaza_grout', R + 0.25, 0.1, (0, 0, -0.03), (0.88, 0.84, 0.76), None, verts=96, rough=0.9)
    for k in range(48):
        a = 2 * PI * k / 48
        box('kerb%d' % k, (0.5, (R + 0.55) * 2 * PI / 48 + 0.02, 0.22), ((R + 0.55) * math.cos(a), (R + 0.55) * math.sin(a), 0.06),
            (0.92, 0.88, 0.8), None, 0.03, rot=(0, 0, a), rough=0.8)
    return o


def ground(size=140):
    g = box('ground', (size, size, 0.4), (0, 0, -0.25), (0.83, 0.72, 0.55), None, 0.0, rough=0.95)
    return g


# ------------------------------------------------------------------ houses
HOUSE_COLS = [(0.98, 0.82, 0.2), (0.95, 0.35, 0.3), (0.2, 0.6, 0.85), (0.95, 0.55, 0.65), (0.3, 0.75, 0.55),
              (0.98, 0.6, 0.2), (0.55, 0.45, 0.85)]


def house(name, loc, rotz, w=4.0, d=3.6, h=3.2, col=(0.98, 0.82, 0.2), seed=0, floors=1):
    random.seed(seed)
    root = empty(name, loc)
    root.rotation_euler = (0, 0, rotz)
    H = h * floors
    box(name + '_w', (w, d, H), (0, 0, H / 2), col, root, 0.06, rough=0.85)
    trim = (0.97, 0.95, 0.9)
    box(name + '_cor', (w + 0.2, d + 0.2, 0.25), (0, 0, H + 0.08), trim, root, 0.04)
    box(name + '_base', (w + 0.08, d + 0.08, 0.35), (0, 0, 0.17), tuple(c * 0.75 for c in col), root, 0.03)
    door_c = random.choice([(0.15, 0.35, 0.75), (0.55, 0.25, 0.12), (0.1, 0.55, 0.45), (0.85, 0.2, 0.2)])
    fy = -d / 2 - 0.03
    box(name + '_dfr', (1.15, 0.12, 2.15), (-w * 0.18, fy, 1.07), trim, root, 0.03)
    box(name + '_door', (0.95, 0.1, 2.0), (-w * 0.18, fy - 0.03, 1.0), door_c, root, 0.03)
    sphere(name + '_knob', 0.05, (-w * 0.18 + 0.3, fy - 0.1, 1.0), (0.95, 0.75, 0.3), root, metal=0.9)
    for f in range(floors):
        for k, x in enumerate([w * 0.25] if f == 0 else [-w * 0.22, w * 0.22]):
            z = 1.55 + f * h
            box(name + '_wf%d%d' % (f, k), (1.0, 0.12, 1.0), (x, fy, z), trim, root, 0.03)
            box(name + '_wg%d%d' % (f, k), (0.8, 0.1, 0.8), (x, fy - 0.02, z), (1.0, 0.8, 0.45), root, 0.01,
                emit=0.0, rough=0.2)
            for sx in (-1, 1):
                box(name + '_sh%d%d%d' % (f, k, sx), (0.32, 0.08, 0.95), (x + sx * 0.68, fy - 0.03, z), door_c, root, 0.02)
            box(name + '_pot%d%d' % (f, k), (0.9, 0.3, 0.18), (x, fy - 0.2, z - 0.55), (0.8, 0.4, 0.2), root, 0.03)
            for j in range(4):
                sphere(name + '_fl%d%d%d' % (f, k, j), 0.1, (x - 0.33 + 0.22 * j, fy - 0.22, z - 0.4),
                       random.choice([(1, 0.3, 0.4), (1, 0.85, 0.2), (0.9, 0.4, 0.9), (1, 1, 1)]), root, seg=10)
    return root


def bunting(name, p0, p1, sag=0.8, n=14, seed=0):
    """papel-picado style string of square flags"""
    random.seed(seed)
    p0, p1 = Vector(p0), Vector(p1)
    pts = []
    for k in range(17):
        u = k / 16
        q = p0.lerp(p1, u)
        q.z -= sag * 4 * u * (1 - u)
        pts.append(tuple(q))
    curve_obj(name + '_rope', pts, 0.012, (0.95, 0.95, 0.9))
    cols = [(0.95, 0.2, 0.35), (1, 0.8, 0.1), (0.2, 0.6, 0.95), (0.3, 0.8, 0.45), (0.95, 0.5, 0.1), (0.75, 0.35, 0.9)]
    out = []
    for k in range(n):
        u = (k + 0.5) / n
        q = p0.lerp(p1, u)
        q.z -= sag * 4 * u * (1 - u)
        d = (p1 - p0).normalized()
        f = box('%s_f%d' % (name, k), (0.42, 0.015, 0.5), (q.x, q.y, q.z - 0.27), cols[k % len(cols)], None, 0.0, rough=0.7)
        f.rotation_euler = (0, 0, math.atan2(d.y, d.x))
        out.append(f)
    return out


# ------------------------------------------------------------------ the hill (cerro) and the cave
def hill(center=(0, 60, 0), rx=34, ry=26, h=26, seed=2):
    """big rounded hill made of a displaced grid, with stepped blocky terraces"""
    cx, cy, _ = center
    n = 70
    verts, faces = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            u, v = i / n * 2 - 1, j / n * 2 - 1
            x, y = cx + u * rx * 1.4, cy + v * ry * 1.4
            r = math.hypot(u, v)
            z = h * max(0.0, 1 - r * r) ** 1.3
            z += 1.6 * noise.noise(Vector((x * 0.08, y * 0.08, seed)))
            z = round(z / 0.8) * 0.8 * 0.6 + z * 0.4          # soft terraces (blocky world)
            verts.append((x, y, max(-0.3, z - 0.3)))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    o = mesh_obj('hill', verts, faces, (0, 0, 0), None, smooth=True, material=grass_mat())
    return o


def cave_mouth(name, loc, rotz, w=3.4, h=3.6):
    """stone arch built from blocks + a dark interior with a warm lantern glow"""
    root = empty(name, loc)
    root.rotation_euler = (0, 0, rotz)
    rm = rock_mat()
    random.seed(9)
    n = 15
    for k in range(n):
        a = PI * k / (n - 1)
        x, z = math.cos(a) * (w / 2 + 0.5), math.sin(a) * (h - 1.2) + 1.2
        box(name + '_st%d' % k, (0.9 + random.uniform(0, 0.3), 1.2, 0.75 + random.uniform(0, 0.2)), (x, 0, z), (0, 0, 0), root,
            0.12, material=rm, rot=(0, -a + PI / 2, random.uniform(-0.1, 0.1)))
    for sx in (-1, 1):
        for k in range(2):
            box(name + '_leg%d%d' % (sx, k), (1.0, 1.25, 0.65), (sx * (w / 2 + 0.5), 0, 0.3 + 0.62 * k), (0, 0, 0), root, 0.12,
                material=rm)
    # interior: dark tunnel
    dark = mat((0.06, 0.045, 0.035), 0.95)
    box(name + '_back', (w + 0.6, 0.2, h + 0.4), (0, 4.0, h / 2), (0, 0, 0), root, 0.0, material=dark)
    for sx in (-1, 1):
        box(name + '_wall%d' % sx, (0.3, 4.2, h + 0.4), (sx * (w / 2 + 0.2), 2.0, h / 2), (0, 0, 0), root, 0.0, material=rm)
    box(name + '_roof', (w + 0.8, 4.2, 0.4), (0, 2.0, h + 0.2), (0, 0, 0), root, 0.0, material=rm)
    box(name + '_floor', (w + 0.6, 4.2, 0.1), (0, 2.0, 0.02), (0.45, 0.36, 0.28), root, 0.0, rough=0.95)
    # rock mound around the arch so it sits in the hill
    for k in range(9):
        a = PI * k / 8
        sphere(name + '_m%d' % k, 1.4 + random.uniform(0, 0.6),
               (math.cos(a) * (w / 2 + 1.6), 0.9, math.sin(a) * (h - 0.6) + 0.2), (0, 0, 0), root,
               (1, 1.1, 0.8), material=rm, seg=10)
    lamp = point_light(name + '_glow', (0.6, 2.6, 1.8), (1.0, 0.62, 0.28), 120, 0.15, root)
    return root, lamp


def cardon(name, loc, h=5.0, arms=2, seed=0):
    random.seed(seed)
    g = mat((0.32, 0.55, 0.3), 0.7)
    root = empty(name, loc)
    cyl(name + '_t', 0.35, h, (0, 0, h / 2), (0, 0, 0), root, verts=12, material=g)
    sphere(name + '_tt', 0.35, (0, 0, h), (0, 0, 0), root, seg=12, material=g)
    for k in range(arms):
        a = random.uniform(0, 2 * PI)
        z = h * random.uniform(0.35, 0.55)
        ah = h * random.uniform(0.3, 0.45)
        x, y = math.cos(a) * 0.8, math.sin(a) * 0.8
        cyl(name + '_ab%d' % k, 0.22, 0.8, (x / 2, y / 2, z), (0, 0, 0), root, rot=(0, PI / 2, a), verts=10, material=g)
        cyl(name + '_au%d' % k, 0.24, ah, (x, y, z + ah / 2), (0, 0, 0), root, verts=10, material=g)
        sphere(name + '_aa%d' % k, 0.24, (x, y, z + ah), (0, 0, 0), root, seg=10, material=g)
    return root


def path_stones(name, pts, seed=0):
    random.seed(seed)
    m = mat((0.85, 0.78, 0.66), 0.9)
    out = []
    for k, (x, y, z) in enumerate(pts):
        out.append(box('%s%d' % (name, k), (0.8, 0.55, 0.14), (x + random.uniform(-0.15, 0.15), y, z), (0, 0, 0), None, 0.05,
                       material=m, rot=(0, 0, random.uniform(-0.4, 0.4))))
    return out


# ------------------------------------------------------------------ Nico's bedroom (abuela in bed)
def bedroom(origin=(60, -40, 0)):
    ox, oy, oz = origin
    root = empty('bedroom', origin)
    wall = (0.96, 0.78, 0.55)
    box('br_floor', (6, 6, 0.1), (0, 0, 0), (0.55, 0.35, 0.2), root, 0.0, rough=0.7)
    box('br_back', (6, 0.2, 3.4), (0, 3, 1.7), wall, root, 0.0, rough=0.9)
    box('br_left', (0.2, 6, 3.4), (-3, 0, 1.7), (0.93, 0.6, 0.45), root, 0.0, rough=0.9)
    box('br_right', (0.2, 6, 3.4), (3, 0, 1.7), wall, root, 0.0, rough=0.9)
    box('br_ceil', (6, 6, 0.1), (0, 0, 3.4), (0.9, 0.85, 0.75), root, 0.0)
    # window with the hill outside
    box('br_win', (1.4, 0.25, 1.2), (1.4, 2.95, 1.9), (0.97, 0.95, 0.9), root, 0.03)
    box('br_wing', (1.2, 0.27, 1.0), (1.4, 2.95, 1.9), (0.2, 0.3, 0.6), root, 0.0, emit=0.6, rough=0.2)
    # bed with quilt
    box('br_bed', (2.0, 3.0, 0.5), (-1.2, 0.6, 0.35), (0.45, 0.25, 0.12), root, 0.05)
    box('br_head', (2.1, 0.2, 1.3), (-1.2, 2.1, 0.75), (0.45, 0.25, 0.12), root, 0.05)
    box('br_mat', (1.9, 2.9, 0.25), (-1.2, 0.6, 0.7), (0.97, 0.96, 0.92), root, 0.08)
    q = box('br_quilt', (2.05, 2.1, 0.16), (-1.2, 0.2, 0.86), (0.85, 0.25, 0.3), root, 0.07, rough=0.85)
    for k in range(5):
        box('br_qs%d' % k, (2.07, 0.18, 0.17), (-1.2, -0.65 + 0.4 * k, 0.86), [(1, 0.8, 0.2), (0.2, 0.6, 0.85)][k % 2], root, 0.06)
    box('br_pillow', (1.3, 0.55, 0.25), (-1.2, 1.75, 0.92), (1, 1, 1), root, 0.1)
    # nightstand + warm lamp + medicine cups (honey jar, tea mug)
    box('br_ns', (0.7, 0.6, 0.75), (0.4, 1.8, 0.38), (0.5, 0.3, 0.15), root, 0.04)
    cyl('br_lampb', 0.12, 0.3, (0.4, 1.8, 0.9), (0.9, 0.85, 0.7), root, verts=16)
    cyl('br_lamps', 0.24, 0.3, (0.4, 1.8, 1.2), (1, 0.85, 0.55), root, verts=16, r2=0.14, emit=2.0)
    lamp = point_light('br_lamp', (0.4 + ox, 1.8 + oy, 1.3 + oz), (1.0, 0.7, 0.4), 60, 0.12)
    cyl('br_honey', 0.09, 0.16, (0.25, 1.65, 0.84), (1.0, 0.65, 0.1), root, verts=14, rough=0.1)
    cyl('br_mug', 0.08, 0.15, (0.58, 1.68, 0.83), (0.2, 0.55, 0.8), root, verts=14)
    # drawings on the wall
    for k, c in enumerate([(1, 0.85, 0.2), (0.3, 0.7, 0.95), (0.95, 0.4, 0.5)]):
        box('br_pic%d' % k, (0.6, 0.03, 0.45), (-2.0 + 0.75 * k, 2.88, 2.3 + 0.1 * (k % 2)), c, root, 0.0)
    return root, lamp
