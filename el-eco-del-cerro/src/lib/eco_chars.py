"""El eco del cerro: our blocky cast (same faces/bodies as before) in new clothes.
Nico: orange tee with a lightning bolt, backwards blue cap, jeans.  Abuela Chela: purple rebozo, long skirt,
optional red knitted scarf.  Don Beto (adult): straw hat, moustache, white apron (tamalero).  Maru: lilac dress.
Cartero: blue uniform, cap, satchel.  Plus simple villagers."""
import bpy, math, random
from .common import box, sphere, cyl, curve_obj, empty, mat, rad, PI
from . import characters2 as C2
from .characters2 import Biped, fabric, hair_locks, stitch_line


def _drop(prefixes):
    for o in list(bpy.data.objects):
        if any(o.name.startswith(p) for p in prefixes):
            bpy.data.objects.remove(o, do_unlink=True)


def bolt(name, parent, loc, s=1.0, col=(1.0, 0.88, 0.1)):
    pts = [(-0.05, 0.11), (0.05, 0.11), (0.0, 0.02), (0.06, 0.02), (-0.05, -0.13), (-0.01, -0.02), (-0.06, -0.02)]
    from .common import mesh_obj
    v = [(x * s, 0, z * s) for x, z in pts]
    o = mesh_obj(name, v, [tuple(range(len(v)))], col, parent, loc)
    sol = o.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 0.012
    return o


def build_nico(p='nico_'):
    D = dict(leg_h=0.6, leg_w=0.4, torso_w=0.84, torso_h=0.72, torso_d=0.44, arm_w=0.38, arm_h=0.7,
             head_w=0.84, head_h=0.76, head_d=0.74, eye=1.45)
    tee = (0.98, 0.45, 0.1)
    B = Biped(p, (0.86, 0.6, 0.4), tee, (0.18, 0.3, 0.6), sleeve=tee, shoes=(0.95, 0.2, 0.2), scale=0.62, dims=D,
              top_kind='cotton', bottom_kind='denim', sole=(0.95, 0.95, 0.92), shoe_h=0.24)
    B.add_crooked_tooth()
    H, Bd = B.head, B.body
    HW, HH, HD = D['head_w'], D['head_h'], D['head_d']
    hair_locks(p + 'hair', H, D, (0.06, 0.05, 0.06), n=12, seed=4, fringe=True, messy=5)
    # backwards cap
    cap = fabric((0.15, 0.4, 0.9), 'cotton')
    box(p + 'cap', (HW + 0.08, HD + 0.06, 0.22), (0, 0.02, HH + 0.1), (0, 0, 0), H, 0.09, material=cap)
    box(p + 'capbrim', (HW * 0.75, 0.32, 0.05), (0, HD / 2 + 0.16, HH + 0.05), (0, 0, 0), H, 0.015, material=cap,
        rot=(rad(-8), 0, 0))
    box(p + 'capstrap', (0.3, 0.04, 0.08), (0, -HD / 2 - 0.02, HH + 0.06), (0.95, 0.95, 0.9), H, 0.01)
    sphere(p + 'capbtn', 0.035, (0, 0.02, HH + 0.22), (0.95, 0.95, 0.9), H)
    T = D['leg_h'] + D['torso_h'] / 2
    fy = -D['torso_d'] / 2
    bolt(p + 'bolt', Bd, (0, fy - 0.012, T + 0.02), 1.3)
    box(p + 'collar', (0.36, D['torso_d'] + 0.02, 0.05), (0, 0, D['leg_h'] + D['torso_h'] - 0.01), (0.98, 0.85, 0.2), Bd, 0.02)
    # knee patch on the jeans
    box(p + 'kpatch', (0.2, 0.02, 0.16), (0, -D['leg_w'] / 2 - 0.006, -0.32), (0.95, 0.75, 0.2), B.legP, 0.01)
    B.legP.children[-1].location = (0, -D['leg_w'] / 2 - 0.006, -0.3)
    return B


def lamina(name='lamina'):
    """the thunder sheet: a wobbly corrugated tin sheet with a wooden handle"""
    root = empty(name)
    tin = mat((0.72, 0.74, 0.78), 0.35, metal=0.9)
    for k in range(9):
        box('%s_c%d' % (name, k), (0.1, 0.015, 0.95), (-0.4 + 0.1 * k, 0.012 * (k % 2), 0), (0, 0, 0), root, 0.005, material=tin)
    cyl(name + '_h', 0.035, 0.6, (0, 0, 0.62), (0.55, 0.35, 0.18), root, verts=10)
    return root


def build_chela(scarf=False):
    B = C2.build_chela()
    _drop(['chela_vest', 'chela_strip', 'chela_buckle', 'chela_vpatch', 'chela_vps'])
    D = B.D
    Bd = B.body
    T = D['leg_h'] + D['torso_h'] / 2
    TD, TW, TH = D['torso_d'], D['torso_w'], D['torso_h']
    reb = fabric((0.52, 0.2, 0.62), 'knit')
    reb2 = fabric((0.95, 0.75, 0.2), 'cotton')
    # rebozo over the shoulders: a draped block around the upper torso + front tails with fringe
    box('chela_reb', (TW + 0.16, TD + 0.16, TH * 0.45), (0, 0, D['leg_h'] + TH * 0.78), (0, 0, 0), Bd, 0.08, material=reb)
    for sx in (-1, 1):
        box('chela_rebt%d' % sx, (0.22, 0.08, TH * 0.9), (sx * 0.22, -TD / 2 - 0.07, T - 0.05), (0, 0, 0), Bd, 0.04, material=reb,
            rot=(0, sx * rad(6), 0))
        for k in range(3):
            box('chela_rebs%d%d' % (sx, k), (0.23, 0.085, 0.03), (sx * 0.22, -TD / 2 - 0.075, T - 0.2 + 0.18 * k), (0, 0, 0), Bd,
                0.01, material=reb2, rot=(0, sx * rad(6), 0))
        for k in range(5):
            box('chela_rebf%d%d' % (sx, k), (0.025, 0.02, 0.12), (sx * 0.22 - 0.08 + 0.04 * k, -TD / 2 - 0.08, T - 0.56), (0, 0, 0),
                Bd, 0.005, material=reb2)
    # long skirt over the legs
    sk = fabric((0.18, 0.32, 0.55), 'cotton')
    box('chela_skirt', (TW + 0.18, TD + 0.2, D['leg_h'] * 0.95), (0, 0, D['leg_h'] * 0.52), (0, 0, 0), Bd, 0.1, material=sk)
    for k in range(3):
        box('chela_skb%d' % k, (TW + 0.2, TD + 0.22, 0.05), (0, 0, 0.2 + 0.12 * k), [(0.95, 0.75, 0.2), (0.9, 0.25, 0.3)][k % 2],
            Bd, 0.02)
    sc = empty('chela_scarf', (0, 0, 0), Bd)
    red = fabric((0.9, 0.12, 0.15), 'knit')
    box('chela_scarfw', (TW * 0.7, TD + 0.12, 0.22), (0, 0, D['leg_h'] + TH + 0.02), (0, 0, 0), sc, 0.08, material=red)
    box('chela_scarft', (0.18, 0.09, 0.5), (0.18, -TD / 2 - 0.1, D['leg_h'] + TH - 0.22), (0, 0, 0), sc, 0.04, material=red,
        rot=(0, rad(-8), 0))
    for k in range(3):
        box('chela_scs%d' % k, (0.19, 0.1, 0.03), (0.18, -TD / 2 - 0.1, D['leg_h'] + TH - 0.1 - 0.12 * k), (1, 1, 1), sc, 0.01)
    B.scarf = sc
    B.extra.append(sc)
    sc.scale = (1, 1, 1) if scarf else (0.001, 0.001, 0.001)
    return B


def notebook(name='libreta'):
    root = empty(name)
    box(name + '_c', (0.3, 0.04, 0.4), (0, 0, 0), (0.85, 0.3, 0.2), root, 0.01)
    box(name + '_p', (0.28, 0.045, 0.38), (0.008, 0, 0), (0.98, 0.96, 0.88), root, 0.005)
    return root


def build_don_beto(p='dbeto_'):
    D = dict(leg_h=0.95, leg_w=0.46, torso_w=1.05, torso_h=1.0, torso_d=0.62, arm_w=0.44, arm_h=0.95,
             head_w=0.86, head_h=0.8, head_d=0.76, eye=1.15)
    B = Biped(p, (0.78, 0.52, 0.34), (0.35, 0.65, 0.45), (0.3, 0.26, 0.22), shoes=(0.35, 0.22, 0.12), scale=0.72, dims=D,
              top_kind='cotton', bottom_kind='cotton', sole=(0.2, 0.14, 0.1))
    H, Bd = B.head, B.body
    HW, HH, HD = D['head_w'], D['head_h'], D['head_d']
    hair_locks(p + 'hair', H, D, (0.15, 0.1, 0.08), n=6, seed=21, fringe=False)
    m = fabric((0.12, 0.08, 0.06), 'cotton', 0.6)
    # big moustache
    for sx in (-1, 1):
        box(p + 'mus%d' % sx, (0.2, 0.05, 0.08), (sx * 0.1, -HD / 2 - 0.02, HH * 0.5 - 0.14), (0, 0, 0), H, 0.03, material=m,
            rot=(0, sx * rad(-14), 0))
    # straw sombrero
    straw = fabric((0.92, 0.78, 0.45), 'knit')
    cyl(p + 'brim', HW * 0.95, 0.05, (0, 0.0, HH + 0.1), (0, 0, 0), H, verts=32, material=straw)
    cyl(p + 'crown', HW * 0.48, 0.3, (0, 0.0, HH + 0.26), (0, 0, 0), H, verts=24, material=straw, r2=HW * 0.42)
    cyl(p + 'band', HW * 0.49, 0.07, (0, 0.0, HH + 0.16), (0.85, 0.2, 0.2), H, verts=24)
    # white apron
    T = D['leg_h'] + D['torso_h'] / 2
    fy = -D['torso_d'] / 2
    ap = fabric((0.97, 0.96, 0.93), 'cotton')
    box(p + 'apron', (0.8, 0.04, D['torso_h'] * 0.9 + 0.5), (0, fy - 0.03, T - 0.3), (0, 0, 0), Bd, 0.02, material=ap)
    box(p + 'apock', (0.4, 0.05, 0.2), (0, fy - 0.05, T - 0.45), (0, 0, 0), Bd, 0.01, material=ap)
    stitch_line(p + 'aps', (-0.2, fy - 0.08, T - 0.36), (0.2, fy - 0.08, T - 0.36), Bd, 7, color=(0.85, 0.2, 0.2))
    for sx in (-1, 1):
        box(p + 'apstr%d' % sx, (0.05, 0.03, 0.45), (sx * 0.28, fy - 0.035, T + 0.3), (0, 0, 0), Bd, 0.01, material=ap,
            rot=(0, sx * rad(-20), 0))
    return B


def olla(name='olla', steam=True):
    """big tamal pot (clay-coloured enamel) with a lid; steam puffs are returned so they can be animated"""
    root = empty(name)
    pot = mat((0.75, 0.32, 0.15), 0.3)
    cyl(name + '_b', 0.55, 0.85, (0, 0, 0.43), (0, 0, 0), root, verts=32, material=pot, r2=0.6)
    cyl(name + '_r', 0.62, 0.06, (0, 0, 0.86), (0.95, 0.85, 0.6), root, verts=32)
    for sx in (-1, 1):
        box(name + '_ha%d' % sx, (0.12, 0.1, 0.12), (sx * 0.64, 0, 0.7), (0.2, 0.15, 0.12), root, 0.03)
    cyl(name + '_lid', 0.58, 0.05, (0, 0, 0.92), (0.65, 0.65, 0.68), root, verts=32, metal=0.6, rough=0.4)
    puffs = []
    if steam:
        sm = steam_mat()
        for k in range(7):
            puffs.append(sphere('%s_st%d' % (name, k), 0.35, (0, 0, 1.2 + 0.35 * k), (0, 0, 0), root, seg=14, material=sm))
    return root, puffs


def steam_mat():
    m = bpy.data.materials.get('steam')
    if m:
        return m
    m = bpy.data.materials.new('steam')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Density'].default_value = 0.7
    vol.inputs['Color'].default_value = (1, 1, 1, 1)
    vol.inputs['Anisotropy'].default_value = 0.3
    vol.inputs['Emission Strength'].default_value = 0.25
    vol.inputs['Emission Color'].default_value = (1, 0.98, 0.95, 1)
    nt.links.new(vol.outputs[0], out.inputs['Volume'])
    return m


def build_cartero(p='cartero_'):
    D = dict(leg_h=0.92, leg_w=0.43, torso_w=0.92, torso_h=0.92, torso_d=0.46, arm_w=0.42, arm_h=0.9, head_w=0.8, head_h=0.76,
             head_d=0.74, eye=1.15)
    B = Biped(p, (0.92, 0.7, 0.52), (0.25, 0.4, 0.75), (0.2, 0.28, 0.5), shoes=(0.1, 0.1, 0.1), scale=0.7, dims=D)
    H, Bd = B.head, B.body
    HW, HH, HD = D['head_w'], D['head_h'], D['head_d']
    hair_locks(p + 'hair', H, D, (0.5, 0.3, 0.12), n=8, seed=31, fringe=False)
    capm = fabric((0.2, 0.3, 0.6), 'cotton')
    box(p + 'cap', (HW + 0.06, HD + 0.06, 0.2), (0, 0.02, HH + 0.08), (0, 0, 0), H, 0.07, material=capm)
    box(p + 'brim', (HW * 0.8, 0.28, 0.04), (0, -HD / 2 - 0.12, HH + 0.02), (0.1, 0.1, 0.12), H, 0.01)
    box(p + 'badge', (0.14, 0.02, 0.1), (0, -HD / 2 - 0.035, HH + 0.1), (1, 0.8, 0.2), H, 0.01, metal=0.8)
    T = D['leg_h'] + D['torso_h'] / 2
    bag = fabric((0.55, 0.32, 0.15), 'leather')
    box(p + 'bag', (0.5, 0.2, 0.4), (D['torso_w'] / 2 + 0.05, -0.05, T - 0.35), (0, 0, 0), Bd, 0.05, material=bag)
    box(p + 'strap', (0.07, 0.03, 1.2), (0, -D['torso_d'] / 2 - 0.02, T + 0.05), (0, 0, 0), Bd, 0.01, material=bag,
        rot=(0, rad(40), 0))
    return B


def build_maru():
    B = C2.build_maru()
    return B


def build_villager(p, seed):
    random.seed(seed)
    skins = [(0.86, 0.62, 0.42), (0.7, 0.48, 0.32), (0.93, 0.74, 0.56), (0.6, 0.4, 0.27)]
    tops = [(0.9, 0.3, 0.35), (0.3, 0.7, 0.85), (0.95, 0.8, 0.25), (0.55, 0.4, 0.8), (0.3, 0.75, 0.45), (0.98, 0.55, 0.2)]
    bots = [(0.2, 0.25, 0.4), (0.4, 0.3, 0.2), (0.25, 0.25, 0.28), (0.85, 0.82, 0.75)]
    D = dict(head_w=0.8, head_h=0.76, head_d=0.74, eye=1.15)
    B = Biped(p, random.choice(skins), random.choice(tops), random.choice(bots), scale=random.uniform(0.62, 0.72), dims=D)
    hair = random.choice([(0.08, 0.06, 0.05), (0.35, 0.2, 0.1), (0.75, 0.75, 0.78), (0.15, 0.1, 0.08)])
    hair_locks(p + 'hair', B.head, B.D, hair, n=8, seed=seed, fringe=random.random() < 0.5, messy=random.randint(0, 2))
    return B
