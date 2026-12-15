"""Night pier in a Baja California Sur fishing village. Pier runs from the shore (y=+2) out to sea (-Y)."""
import bpy, math, random
from mathutils import Vector
from .common import (box, sphere, cyl, curve_obj, mesh_obj, empty, mat, lrgb, point_light, link, rad, PI)

DECK_Z = 1.6           # top of the planks
PIER_Y0, PIER_Y1 = 2.0, -34.0
BELL_Y = -32.6
LANTERN_YS = (0.5, -8.0, -16.0)
WARM = (1.0, 0.62, 0.28)


def nodes_mat(name):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    return m, m.node_tree


def build_world(strength=1.0):
    w = bpy.data.worlds.new('night')
    bpy.context.scene.world = w
    if w.node_tree is None:
        w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    ramp.color_ramp.elements[0].position = 0.48
    ramp.color_ramp.elements[0].color = lrgb((0.05, 0.16, 0.25))
    ramp.color_ramp.elements[1].position = 0.9
    ramp.color_ramp.elements[1].color = lrgb((0.01, 0.03, 0.09))
    # stars
    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 180.0
    nt.links.new(tc.outputs['Generated'], vor.inputs['Vector'])
    lt = nt.nodes.new('ShaderNodeMath'); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.035
    nt.links.new(vor.outputs['Distance'], lt.inputs[0])
    up = nt.nodes.new('ShaderNodeMath'); up.operation = 'GREATER_THAN'; up.inputs[1].default_value = 0.56
    nt.links.new(sep.outputs['Z'], up.inputs[0])
    st = nt.nodes.new('ShaderNodeMath'); st.operation = 'MULTIPLY'
    nt.links.new(lt.outputs[0], st.inputs[0]); nt.links.new(up.outputs[0], st.inputs[1])
    st2 = nt.nodes.new('ShaderNodeMath'); st2.operation = 'MULTIPLY'; st2.inputs[1].default_value = 0.8
    nt.links.new(st.outputs[0], st2.inputs[0])
    add = nt.nodes.new('ShaderNodeMix'); add.data_type = 'RGBA'; add.blend_type = 'ADD'
    add.inputs[0].default_value = 1.0
    nt.links.new(ramp.outputs['Color'], add.inputs[6])
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    for i in range(3):
        nt.links.new(st2.outputs[0], comb.inputs[i])
    nt.links.new(comb.outputs[0], add.inputs[7])
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = strength
    nt.links.new(add.outputs[2], bg.inputs['Color'])
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    return w


def water_material():
    m, nt = nodes_mat('sea')
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = lrgb((0.0, 0.07, 0.09))
    b.inputs['Roughness'].default_value = 0.06
    b.inputs['Specular IOR Level'].default_value = 0.7
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.35, 0.6, 1)
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.noise_dimensions = '4D'
    nz.inputs['Scale'].default_value = 2.5; nz.inputs['Detail'].default_value = 4
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    # animate the waves with a driver on W
    fc = nz.inputs['W'].driver_add('default_value')
    fc.driver.expression = 'frame/45'
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value = 0.35; wv.inputs['Distortion'].default_value = 3.0
    wv.inputs['Detail'].default_value = 2
    fc2 = wv.inputs['Phase Offset'].driver_add('default_value'); fc2.driver.expression = 'frame/12'
    nt.links.new(mp.outputs['Vector'], wv.inputs['Vector'])
    bump0 = nt.nodes.new('ShaderNodeBump'); bump0.inputs['Strength'].default_value = 0.3; bump0.inputs['Distance'].default_value = 0.5
    nt.links.new(wv.outputs['Fac'], bump0.inputs['Height'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.45
    nt.links.new(nz.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump0.outputs['Normal'], bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m


def wood_mat(tone):
    """weathered plank wood: long grain along X, knots, grey weathering and grain bump (never reads black)"""
    m, nt = nodes_mat('wood%.2f' % tone)
    b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.8
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.25, 6.0, 6.0)
    mp.inputs['Location'].default_value = (tone * 3.1, tone * 1.7, 0)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.0; nz.inputs['Detail'].default_value = 6
    nz.inputs['Distortion'].default_value = 1.5
    nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    wave = nt.nodes.new('ShaderNodeTexWave'); wave.wave_type = 'BANDS'; wave.bands_direction = 'Y'
    wave.inputs['Scale'].default_value = 1.2; wave.inputs['Distortion'].default_value = 4.0
    wave.inputs['Detail'].default_value = 3
    nt.links.new(mp.outputs['Vector'], wave.inputs['Vector'])
    grime = nt.nodes.new('ShaderNodeTexNoise'); grime.inputs['Scale'].default_value = 1.3; grime.inputs['Detail'].default_value = 4
    nt.links.new(tc.outputs['Object'], grime.inputs['Vector'])
    c = (0.5 * tone, 0.36 * tone, 0.24 * tone)
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    mix.inputs[6].default_value = lrgb(c)
    mix.inputs[7].default_value = lrgb((c[0] * 0.6, c[1] * 0.55, c[2] * 0.55))
    nt.links.new(wave.outputs['Fac'], mix.inputs[0])
    gr = nt.nodes.new('ShaderNodeMix'); gr.data_type = 'RGBA'
    gr.inputs[7].default_value = lrgb((0.42 * tone, 0.4 * tone, 0.37 * tone))      # sun-bleached grey
    gm = nt.nodes.new('ShaderNodeMapRange'); gm.inputs['From Min'].default_value = 0.45; gm.inputs['From Max'].default_value = 0.7
    gm.inputs['To Max'].default_value = 0.6
    nt.links.new(grime.outputs['Fac'], gm.inputs['Value']); nt.links.new(gm.outputs['Result'], gr.inputs[0])
    nt.links.new(mix.outputs[2], gr.inputs[6])
    nt.links.new(gr.outputs[2], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.35
    bump.inputs['Distance'].default_value = 0.02
    nt.links.new(wave.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m


def puddle_mat():
    m, nt = nodes_mat('puddle')
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = lrgb((0.02, 0.03, 0.035))
    b.inputs['Roughness'].default_value = 0.02
    b.inputs['Specular IOR Level'].default_value = 1.0
    b.inputs['Coat Weight'].default_value = 1.0
    b.inputs['Coat Roughness'].default_value = 0.0
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 9.0; nz.noise_dimensions = '4D'
    fc = nz.inputs['W'].driver_add('default_value'); fc.driver.expression = 'frame/30'
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.05
    nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m


def blob(name, rx, ry, loc, material, parent=None, seed=0, n=18):
    """irregular flat puddle shape"""
    rnd = random.Random(seed)
    v = [(0, 0, 0)]
    for k in range(n):
        a = 2 * PI * k / n
        f = rnd.uniform(0.7, 1.15)
        v.append((rx * f * math.cos(a), ry * f * math.sin(a), 0))
    fa = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    return mesh_obj(name, v, fa, (0, 0, 0), parent, loc, material=material)


def build_pier(lanterns=True):
    P = {}
    root = empty('pier')
    woods = [wood_mat(t) for t in (0.8, 0.95, 1.1, 0.7)]
    random.seed(1)
    y = PIER_Y0
    k = 0
    P['planks'] = []
    while y > PIER_Y1:
        w = random.uniform(-0.05, 0.05)
        o = box('plank%d' % k, (3.2 + random.uniform(-0.15, 0.15), 0.27, 0.07), (w, y, DECK_Z - 0.035),
                (0, 0, 0), root, 0.012, rot=(random.uniform(-0.02, 0.02), random.uniform(-0.015, 0.015), random.uniform(-0.02, 0.02)),
                material=woods[k % 4])
        P['planks'].append(o)
        y -= 0.31
        k += 1
    # nails: one merged mesh (two per plank over each stringer)
    nv, nf = [], []
    for o in P['planks']:
        for sx in (-1.15, 1.15):
            for dy in (-0.07, 0.07):
                cx, cy, cz = sx + o.location.x * 0, o.location.y + dy, DECK_Z + 0.004
                base = len(nv)
                for a in range(6):
                    t = a * PI / 3
                    nv.append((cx + 0.016 * math.cos(t), cy + 0.016 * math.sin(t), cz))
                nv.append((cx, cy, cz + 0.006))
                nf += [(base + a, base + (a + 1) % 6, base + 6) for a in range(6)]
    mesh_obj('nails', nv, nf, (0, 0, 0), root, material=mat((0.18, 0.16, 0.15), 0.35, metal=0.9))
    # reflective rain puddles on the deck
    pm = puddle_mat()
    P['puddles'] = []
    rnd = random.Random(12)
    for k in range(16):
        py = rnd.uniform(PIER_Y1 + 3, PIER_Y0 - 1)
        P['puddles'].append(blob('puddle%d' % k, rnd.uniform(0.25, 0.6), rnd.uniform(0.15, 0.35),
                                 (rnd.uniform(-1.0, 1.0), py, DECK_Z + 0.003), pm, root, seed=k))
    dark = wood_mat(0.55)
    for sx in (-1.15, 1.15):
        box('stringer%.1f' % sx, (0.2, PIER_Y0 - PIER_Y1, 0.3), (sx, (PIER_Y0 + PIER_Y1) / 2, DECK_Z - 0.22), (0, 0, 0), root, 0.02, material=dark)
    barn = mat((0.85, 0.85, 0.8), 0.9)
    weed = mat((0.1, 0.35, 0.15), 0.6)
    yy = PIER_Y0 - 0.2
    i = 0
    while yy > PIER_Y1:
        for sx in (-1.55, 1.55):
            h_above = 0.85 if random.random() > 0.15 else 0.45
            cyl('post%d_%d' % (i, sx > 0), 0.13, 3.2 + h_above, (sx, yy, -1.6 + (3.2 + h_above) / 2), (0, 0, 0), root,
                verts=10, material=dark, rot=(random.uniform(-0.03, 0.03), random.uniform(-0.04, 0.04), 0))
            for b in range(4):
                a = random.uniform(0, 2 * PI)
                sphere('barn%d_%d_%d' % (i, sx > 0, b), 0.04, (sx + 0.13 * math.cos(a), yy + 0.13 * math.sin(a),
                       random.uniform(-0.2, 0.9)), (0, 0, 0), root, material=barn, seg=8)
            curve_obj('pweed%d_%d' % (i, sx > 0), [(sx + 0.14, yy - 0.05, 0.9 - j * 0.25) for j in range(5)], 0.02, (0, 0, 0),
                      root, material=weed, taper=[1, 0.8, 0.7, 0.5, 0.3])
        i += 1
        yy -= 3.0
    # railings (some broken / missing)
    random.seed(4)
    yy = PIER_Y0 - 0.2
    j = 0
    while yy - 3 > PIER_Y1:
        for sx in (-1.55, 1.55):
            r = random.random()
            if r < 0.15:
                continue
            tilt = 0.0 if r > 0.3 else random.choice([-0.25, 0.25])
            box('rail%d_%d' % (j, sx > 0), (0.09, 3.0, 0.1), (sx, yy - 1.5, DECK_Z + 0.75 - abs(tilt) * 0.6), (0, 0, 0), root,
                0.015, rot=(tilt, 0, 0), material=woods[j % 4])
        j += 1
        yy -= 3.0
    # ropes strung between the posts (sagging) + fishing nets draped on the railing
    rope_m = mat((0.72, 0.6, 0.42), 0.95)
    yy = PIER_Y0 - 0.2
    j = 0
    while yy - 3 > PIER_Y1:
        for sx in (-1.6, 1.6):
            for h, sag in ((0.82, 0.12), (0.45, 0.08)):
                pts = [(sx, yy - 3 * u, DECK_Z + h - sag * math.sin(PI * u)) for u in (0, 0.25, 0.5, 0.75, 1.0)]
                curve_obj('rope%d_%d_%d' % (j, sx > 0, int(h * 10)), pts, 0.022, (0, 0, 0), root, material=rope_m)
        j += 1
        yy -= 3.0
    net_m = mat((0.25, 0.45, 0.4), 0.85)
    for k, (sx, ny) in enumerate(((1.62, -4.0), (-1.62, -13.0), (1.62, -22.0), (-1.62, -28.5))):
        nx, nz = 12, 6
        verts = []
        for i in range(nx + 1):
            for jz in range(nz + 1):
                u = i / nx
                verts.append((sx + 0.04 * math.sin(i * 1.3 + jz), ny - 2.2 * u,
                              DECK_Z + 0.85 - 0.95 * (jz / nz) - 0.18 * math.sin(PI * u) * (jz / nz)))
        faces = [(i * (nz + 1) + jz, (i + 1) * (nz + 1) + jz, (i + 1) * (nz + 1) + jz + 1, i * (nz + 1) + jz + 1)
                 for i in range(nx) for jz in range(nz)]
        net = mesh_obj('net%d' % k, verts, faces, (0, 0, 0), root, material=net_m)
        w = net.modifiers.new('wire', 'WIREFRAME'); w.thickness = 0.012
        for c in range(3):
            sphere('netfloat%d_%d' % (k, c), 0.07, (sx + 0.05, ny - 0.4 - 0.7 * c, DECK_Z + 0.86), (0.95, 0.5, 0.15), root,
                   (1, 1, 0.8), seg=12)
    # lanterns (warm)
    P['lanterns'] = []
    if lanterns:
        lamp_glass = mat(WARM, 0.3, emit=14.0)
        metal = mat((0.08, 0.08, 0.09), 0.5, metal=0.6)
        for n, ly in enumerate(LANTERN_YS):
            lx = -1.55
            box('lpost%d' % n, (0.12, 0.12, 2.3), (lx, ly, DECK_Z + 1.15), (0, 0, 0), root, 0.02, material=metal)
            box('larm%d' % n, (0.5, 0.06, 0.06), (lx + 0.22, ly, DECK_Z + 2.25), (0, 0, 0), root, 0.01, material=metal)
            box('lcap%d' % n, (0.28, 0.28, 0.06), (lx + 0.45, ly, DECK_Z + 2.12), (0, 0, 0), root, 0.01, material=metal)
            box('lglass%d' % n, (0.2, 0.2, 0.26), (lx + 0.45, ly, DECK_Z + 1.95), (0, 0, 0), root, 0.01, material=lamp_glass)
            P['lanterns'].append(point_light('llight%d' % n, (lx + 0.45, ly, DECK_Z + 1.9), WARM, 90.0, 0.12))
    # bell frame at the end
    bell_root = empty('bellframe', (0, BELL_Y, DECK_Z))
    for sx in (-0.75, 0.75):
        box('bpost%.1f' % sx, (0.16, 0.16, 2.9), (sx, 0, 1.45), (0, 0, 0), bell_root, 0.02, material=dark)
    box('bbeam', (1.8, 0.2, 0.18), (0, 0, 2.85), (0, 0, 0), bell_root, 0.02, material=dark)
    box('broof', (2.1, 0.6, 0.08), (0, 0, 3.05), (0, 0, 0), bell_root, 0.02, material=dark, rot=(0, 0.08, 0))
    bronze = mat((1.0, 0.72, 0.3), 0.22, metal=1.0)
    P['bell'] = empty('bell', (0, 0, 2.72), bell_root)
    cyl('bellbody', 0.36, 0.55, (0, 0, -0.33), (0, 0, 0), P['bell'], r2=0.18, material=bronze, verts=40, bevel=0.03)
    sphere('belltop', 0.18, (0, 0, -0.05), (0, 0, 0), P['bell'], (1, 1, 0.6), material=bronze)
    cyl('belllip', 0.39, 0.06, (0, 0, -0.6), (0, 0, 0), P['bell'], material=bronze, verts=40)
    sphere('clapper', 0.07, (0, 0, -0.62), (0, 0, 0), P['bell'], material=mat((0.2, 0.2, 0.2), 0.4, metal=0.8))
    curve_obj('rope', [(0.0, 0, -0.62), (0.05, 0.0, -1.1), (0.02, 0.0, -1.6)], 0.025, (0.7, 0.6, 0.4), P['bell'], rough=0.9)
    P['bell_light'] = point_light('belllight', (0, BELL_Y - 0.6, DECK_Z + 2.9), (1.0, 0.75, 0.45), 12.0, 0.2)
    sp = bpy.data.lights.new('bellspot', 'SPOT')
    sp.energy = 160.0; sp.color = (1.0, 0.85, 0.6); sp.spot_size = rad(28); sp.spot_blend = 0.6; sp.shadow_soft_size = 0.3
    spo = bpy.data.objects.new('bellspot', sp); link(spo)
    spo.location = (1.6, BELL_Y - 2.6, DECK_Z + 4.2)
    spo.rotation_euler = (Vector((0, BELL_Y, DECK_Z + 2.4)) - spo.location).to_track_quat('-Z', 'Y').to_euler()
    P['bell_spot'] = spo
    # warm environment reflection card for the bell (only seen in reflections)
    card = box('bell_refl', (3.0, 0.05, 2.0), (0, BELL_Y - 3.0, DECK_Z + 3.0), (1.0, 0.8, 0.55), None, 0.0, emit=1.2)
    for a in ('visible_camera', 'visible_diffuse', 'visible_shadow', 'visible_transmission', 'visible_volume_scatter'):
        setattr(card, a, False)
    P['root'] = root
    return P


def panga(name, loc, rotz, hull=(0.95, 0.95, 0.95), stripe=(0.1, 0.45, 0.8)):
    r = empty(name, loc)
    r.rotation_euler = (0, 0, rotz)
    L, W, Hh = 6.5, 1.8, 0.75
    v = [(-W / 2, L / 2, Hh), (W / 2, L / 2, Hh), (W / 2 * 0.8, L / 2, 0), (-W / 2 * 0.8, L / 2, 0),
         (-W / 2, -L / 4, Hh), (W / 2, -L / 4, Hh), (W / 2 * 0.7, -L / 4, 0.05), (-W / 2 * 0.7, -L / 4, 0.05),
         (0, -L / 2, Hh + 0.15), (0, -L / 2 + 0.3, 0.2)]
    f = [(0, 1, 2, 3), (4, 0, 3, 7), (1, 5, 6, 2), (3, 2, 6, 7), (4, 8, 9, 7), (5, 6, 9, 8), (7, 6, 9)]
    hull_o = mesh_obj(name + 'hull', v, f, hull, r, rough=0.4)
    md = hull_o.modifiers.new('sol', 'SOLIDIFY'); md.thickness = 0.06
    box(name + 'stripe', (W * 1.01, L * 0.7, 0.12), (0, 0.4, Hh - 0.12), stripe, r, 0.02)
    box(name + 'seat1', (W * 0.9, 0.3, 0.06), (0, 0.8, Hh - 0.2), (0.5, 0.35, 0.2), r, 0.02)
    box(name + 'seat2', (W * 0.85, 0.3, 0.06), (0, -0.8, Hh - 0.2), (0.5, 0.35, 0.2), r, 0.02)
    box(name + 'motor', (0.35, 0.4, 0.7), (0, L / 2 + 0.15, Hh + 0.1), (0.15, 0.15, 0.17), r, 0.06)
    box(name + 'motorleg', (0.12, 0.15, 0.8), (0, L / 2 + 0.2, Hh - 0.45), (0.15, 0.15, 0.17), r, 0.02)
    return r


def build_village():
    V = {}
    # beach: slopes from under the water up to the village
    sand = mat((0.62, 0.55, 0.42), 0.95)
    mesh_obj('beach', [(-120, -4, -0.6), (120, -4, -0.6), (120, 8, 0.55), (-120, 8, 0.55),
                       (-120, 120, 1.2), (120, 120, 1.2)], [(0, 1, 2, 3), (3, 2, 5, 4)], (0, 0, 0), material=sand)
    random.seed(12)
    walls = [(0.85, 0.55, 0.65), (0.45, 0.7, 0.85), (0.95, 0.8, 0.45), (0.6, 0.8, 0.55), (0.9, 0.6, 0.4), (0.8, 0.8, 0.85)]
    win = mat(WARM, 0.4, emit=6.0)
    dark_win = mat((0.05, 0.07, 0.1), 0.3)
    for i, x in enumerate([-34, -25, -17, -9, 9, 17, 25, 33, -42, 41]):
        yb = 12 + random.uniform(-1, 3) + (8 if abs(x) > 38 else 0)
        w, d, h = random.uniform(5, 7), 5, random.uniform(3.2, 4.5)
        r = empty('house%d' % i, (x, yb, 0.7))
        box('hw%d' % i, (w, d, h), (0, 0, h / 2), walls[i % len(walls)], r, 0.05, rough=0.9)
        box('hr%d' % i, (w + 0.5, d + 0.5, 0.25), (0, 0, h + 0.1), (0.3, 0.25, 0.22), r, 0.04)
        for wx in (-w / 4, w / 4):
            lit = random.random() > 0.35
            box('hwin%d_%.1f' % (i, wx), (0.9, 0.08, 0.8), (wx, -d / 2 - 0.02, h * 0.55), (0, 0, 0), r, 0.01,
                material=win if lit else dark_win)
        box('hdoor%d' % i, (0.9, 0.08, 1.9), (0, -d / 2 - 0.02, 0.95), (0.25, 0.15, 0.1), r, 0.01)
    leaf = mat((0.08, 0.3, 0.15), 0.7)
    trunk = mat((0.35, 0.25, 0.18), 0.9)
    for i, (x, y) in enumerate([(-6, 6), (6.5, 7), (-20, 9), (21, 8.5), (-30, 7), (13, 6)]):
        r = empty('palm%d' % i, (x, y, 0.5))
        for s in range(6):
            cyl('pt%d_%d' % (i, s), 0.16 - s * 0.012, 0.9, (0.12 * s * s * 0.1, 0, 0.45 + s * 0.85), (0, 0, 0), r,
                rot=(0, 0.04 * s, 0), verts=10, material=trunk)
        top = Vector((0.12 * 25 * 0.1, 0, 5.3))
        for k in range(7):
            a = k * 2 * PI / 7
            pts = [tuple(top + Vector((math.cos(a) * j * 0.55, math.sin(a) * j * 0.55, 0.25 * j - 0.12 * j * j))) for j in range(6)]
            curve_obj('pf%d_%d' % (i, k), pts, 0.12, (0, 0, 0), r, material=leaf, taper=[0.6, 1, 1, 0.9, 0.6, 0.2])
    V['pangas'] = [panga('panga0', (-7, 3.5, 0.25), 0.3), panga('panga1', (-12, 4.5, 0.3), -0.2, stripe=(0.85, 0.2, 0.2)),
                   panga('panga2', (8.5, 4.2, 0.3), 0.15, stripe=(0.1, 0.6, 0.4))]
    # village street lamps (warm)
    for i, x in enumerate([-14, 4, 15]):
        box('slp%d' % i, (0.12, 0.12, 3.5), (x, 9, 2.45), (0.08, 0.08, 0.09), None, 0.02)
        box('slg%d' % i, (0.3, 0.3, 0.3), (x, 9, 4.3), (0, 0, 0), None, 0.02, material=mat(WARM, 0.3, emit=10.0))
        point_light('slight%d' % i, (x, 8.8, 4.1), WARM, 160.0, 0.2)
    # hills + cardones (silhouettes)
    hill = mat((0.06, 0.08, 0.1), 0.95)
    for i, (x, y, r, sz) in enumerate([(-60, 70, 45, 0.45), (0, 95, 60, 0.4), (70, 75, 50, 0.5), (130, 40, 60, 0.4), (-130, 50, 60, 0.4)]):
        sphere('hill%d' % i, r, (x, y, -r * 0.15), (0, 0, 0), None, (1, 1, sz), material=hill)
    cac = mat((0.07, 0.12, 0.1), 0.9)
    random.seed(30)
    for i in range(14):
        x = random.uniform(-60, 60); y = random.uniform(30, 45)
        h = random.uniform(3, 6)
        r = empty('cardon%d' % i, (x, y, 1.0))
        cyl('cdn%d' % i, 0.35, h, (0, 0, h / 2), (0, 0, 0), r, verts=10, material=cac)
        for s in (-1, 1):
            if random.random() > 0.3:
                hh = random.uniform(1.2, 2.5)
                cyl('cdna%d_%d' % (i, s), 0.25, 0.9, (s * 0.5, 0, h * 0.45), (0, 0, 0), r, rot=(0, s * PI / 2, 0), verts=8, material=cac)
                cyl('cdnb%d_%d' % (i, s), 0.25, hh, (s * 0.9, 0, h * 0.45 + hh / 2), (0, 0, 0), r, verts=8, material=cac)
    return V


def build_sea_and_sky(moon_loc=(-40, -260, 95)):
    S = {}
    sea = box('sea', (600, 600, 0.02), (0, -250, -0.01), (0, 0, 0), None, 0, material=water_material())
    sea.location = (0, -296, -0.01)
    S['sea'] = sea
    S['moon'] = empty('moon', moon_loc)                  # squash frame (radial lens correction)
    S['moon_face'] = sphere('moon_face', 14, (0, 0, 0), (0.9, 0.95, 1.0), S['moon'], emit=6.0, rough=1.0, seg=64)
    S['moon_face'].data.materials[0] = moon_material()
    S['moon_face'].visible_glossy = False
    # soft halo around the moon (camera-facing glow shell)
    hm = bpy.data.materials.new('moon_halo')
    if hm.node_tree is None:
        hm.use_nodes = True
    nt = hm.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    o_ = nt.nodes.new('ShaderNodeOutputMaterial'); lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
    pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 4.0
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs['Facing'], inv.inputs[1]); nt.links.new(inv.outputs[0], pw.inputs[0])
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 0.16
    nt.links.new(pw.outputs[0], mul.inputs[0])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = lrgb((0.7, 0.85, 1.0)); em.inputs['Strength'].default_value = 1.0
    mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(mul.outputs[0], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], o_.inputs['Surface'])
    halo = sphere('moon_halo', 14 * 1.5, (0, 0, 0), (0, 0, 0), S['moon'], material=hm, seg=48)
    halo.visible_shadow = False
    halo.visible_diffuse = False
    halo.visible_glossy = False
    d = bpy.data.lights.new('moonlight', 'SUN')
    d.energy = 0.55
    d.color = (0.62, 0.78, 1.0)
    d.angle = rad(2)
    sun = bpy.data.objects.new('moonlight', d)
    link(sun)
    v = Vector((0, 0, 0)) - Vector(moon_loc)
    sun.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler()
    S['sun'] = sun
    return S


def build_fog(region=((-40, 40), (-60, 12)), height=1.6, density=0.14):
    """low homogeneous fog over the water (volume box)"""
    m, nt = nodes_mat('fog')
    for n in list(nt.nodes):
        if n.type == 'BSDF_PRINCIPLED':
            nt.nodes.remove(n)
    out = nt.nodes['Material Output']
    vs = nt.nodes.new('ShaderNodeVolumePrincipled')
    vs.inputs['Color'].default_value = lrgb((0.7, 0.85, 0.95))
    vs.inputs['Density'].default_value = density
    vs.inputs['Emission Color'].default_value = lrgb((0.45, 0.62, 0.72))
    vs.inputs['Emission Strength'].default_value = 0.012
    # fade with height: density * (1 - z/height)
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.0; mr.inputs['From Max'].default_value = 1.0
    mr.inputs['To Min'].default_value = density; mr.inputs['To Max'].default_value = 0.0
    nt.links.new(tc.outputs['Generated'], sep.inputs[0]); nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], vs.inputs['Density'])
    nt.links.new(vs.outputs[0], out.inputs['Volume'])
    (x0, x1), (y0, y1) = region
    o = box('fogbox', (x1 - x0, y1 - y0, height), ((x0 + x1) / 2, (y0 + y1) / 2, height / 2 - 0.05), (0, 0, 0), None, 0,
            material=m)
    return o


# ---------------------------------------------------------------- realistic moon surface (emissive, procedural)
def moon_material(strength=1.35):
    """Grey lunar surface: dark 'maria' patches, three hero craters (big, medium, small) on the face
    that looks at the camera (local -Y), and a field of smaller craters of mixed sizes. Each crater
    has a darker floor, a bright rim and a soft outer ejecta ring."""
    m = bpy.data.materials.new('moon_surface')
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    N, L = nt.nodes, nt.links
    out = N.new('ShaderNodeOutputMaterial')
    em = N.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = strength
    L.new(em.outputs[0], out.inputs['Surface'])
    tc = N.new('ShaderNodeTexCoord')
    nrm = N.new('ShaderNodeVectorMath'); nrm.operation = 'NORMALIZE'
    L.new(tc.outputs['Object'], nrm.inputs[0])
    P = nrm.outputs[0]

    def math(op, a, b=None, c=None):
        n = N.new('ShaderNodeMath'); n.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def crater(dist, r, depth=0.3, rim=0.22, mask=None):
        """brightness multiplier (1 = no change) for a crater of radius r given a distance socket"""
        floor = math('SUBTRACT', 1.0, math('SMOOTH_MIN', 1.0, math('DIVIDE', dist, r * 0.85), 0.25))
        floor = math('MAXIMUM', math('MULTIPLY', math('SUBTRACT', 1.0, math('DIVIDE', dist, r)), 4.0), 0.0)
        floor = math('MINIMUM', floor, 1.0)
        band = math('MAXIMUM', math('SUBTRACT', 1.0, math('DIVIDE', math('ABSOLUTE', math('SUBTRACT', dist, r)), r * 0.16)), 0.0)
        eject = math('MAXIMUM', math('SUBTRACT', 1.0, math('DIVIDE', math('ABSOLUTE', math('SUBTRACT', dist, r * 1.45)), r * 0.45)), 0.0)
        v = math('ADD', math('SUBTRACT', 1.0, math('MULTIPLY', floor, depth)),
                 math('ADD', math('MULTIPLY', band, rim), math('MULTIPLY', eject, rim * 0.25)))
        if mask is not None:   # v' = 1 + (v - 1) * mask
            v = math('ADD', 1.0, math('MULTIPLY', math('SUBTRACT', v, 1.0), mask))
        return v

    factors = []
    # maria (dark seas)
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.25; nz.inputs['Detail'].default_value = 5
    nz.inputs['Roughness'].default_value = 0.55
    L.new(P, nz.inputs['Vector'])
    mr = N.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.4; mr.inputs['From Max'].default_value = 0.54
    mr.inputs['To Min'].default_value = 1.0; mr.inputs['To Max'].default_value = 0.42
    L.new(nz.outputs['Fac'], mr.inputs['Value'])
    factors.append(mr.outputs['Result'])
    # fine regolith speckle
    nz2 = N.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 40.0; nz2.inputs['Detail'].default_value = 2
    L.new(P, nz2.inputs['Vector'])
    factors.append(math('ADD', 0.9, math('MULTIPLY', nz2.outputs['Fac'], 0.2)))
    # hero craters on the camera-facing side (-Y): big, medium, small
    for cx, cz, r, dep in [(-0.28, 0.35, 0.30, 0.42), (0.38, -0.25, 0.17, 0.45), (0.05, -0.55, 0.09, 0.5),
                           (0.55, 0.42, 0.07, 0.45)]:
        cy = -math_sqrt(max(0.0, 1 - cx * cx - cz * cz))
        d = N.new('ShaderNodeVectorMath'); d.operation = 'DISTANCE'
        L.new(P, d.inputs[0]); d.inputs[1].default_value = (cx, cy, cz)
        factors.append(crater(d.outputs['Value'], r, dep))
    # crater fields of several sizes (only some voronoi cells get a crater)
    for scale, r, thr, dep in [(5.0, 0.32, 0.55, 0.35), (11.0, 0.3, 0.5, 0.32), (24.0, 0.28, 0.45, 0.3)]:
        vo = N.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = scale
        vo.inputs['Randomness'].default_value = 0.9
        L.new(P, vo.inputs['Vector'])
        sep = N.new('ShaderNodeSeparateColor'); L.new(vo.outputs['Color'], sep.inputs[0])
        mask = math('GREATER_THAN', sep.outputs[0], thr)
        # random radius per cell (0.6..1.0 of r)
        rr = math('MULTIPLY_ADD', sep.outputs[1], r * 0.4, r * 0.6)
        dist = vo.outputs['Distance']
        floor = math('MINIMUM', math('MAXIMUM', math('MULTIPLY', math('SUBTRACT', 1.0, math('DIVIDE', dist, rr)), 4.0), 0.0), 1.0)
        band = math('MAXIMUM', math('SUBTRACT', 1.0, math('DIVIDE', math('ABSOLUTE', math('SUBTRACT', dist, rr)), math('MULTIPLY', rr, 0.18))), 0.0)
        v = math('ADD', math('SUBTRACT', 1.0, math('MULTIPLY', floor, dep)), math('MULTIPLY', band, 0.18))
        factors.append(math('ADD', 1.0, math('MULTIPLY', math('SUBTRACT', v, 1.0), mask)))
    # multiply everything
    tot = factors[0]
    for f in factors[1:]:
        tot = math('MULTIPLY', tot, f)
    # gentle limb darkening
    lw = N.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
    tot = math('MULTIPLY', tot, math('SUBTRACT', 1.0, math('MULTIPLY', lw.outputs['Facing'], 0.35)))
    rgb = N.new('ShaderNodeMix'); rgb.data_type = 'RGBA'; rgb.blend_type = 'MULTIPLY'; rgb.inputs[0].default_value = 1.0
    rgb.inputs[6].default_value = lrgb((0.93, 0.93, 0.9))
    comb = N.new('ShaderNodeCombineXYZ')
    for i in range(3):
        L.new(tot, comb.inputs[i])
    L.new(comb.outputs[0], rgb.inputs[7])
    L.new(rgb.outputs[2], em.inputs['Color'])
    return m


def math_sqrt(x):
    return math.sqrt(x)
