"""Background town for the pier: a fishing port of Baja California Sur in block style.

Adds (without touching the original 10 houses, palms, pangas, pier or lights):
  hillside terrain, a concrete malecon with railing, benches and stairs, gap-filling buildings
  (fish warehouse, shop with awning, seafood palapa), two rows climbing the hill (instanced prototypes),
  church tower, little houses up the hill, poles with cables and hanging bulbs, the far arm of the bay
  with a lit town and a small lighthouse, and one small fishing boat.
Everything that could collide is registered in SOLIDS for validate()."""
import bpy, bmesh, math, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from .common import box, sphere, cyl, curve_obj, mesh_obj, empty, mat, lrgb, point_light, link, descendants, PI, rad

WARM = (1.0, 0.62, 0.28)
SOLIDS = {}          # group name -> list of objects (used by validate)
FOOT = []            # (name, x0, x1, y0, y1) building footprints


def reg(group, objs):
    SOLIDS.setdefault(group, []).extend(objs if isinstance(objs, (list, tuple)) else [objs])


# ---------------------------------------------------------------- terrain
def H(x, y):
    """ground height of the town side (y > 8)"""
    if y <= 10:
        return 0.55 + 0.075 * max(0.0, y - 8)
    h = 0.7
    if y > 22:
        u = min(y, 62) - 22
        h += 0.11 * u + 0.03 * max(0, y - 62)
        h += 0.35 * math.sin(x / 17.0) * min(1, (y - 22) / 15)
    return h


def ground_mat():
    m = bpy.data.materials.new('ground')
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.95
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.15
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'MULTIPLY_ADD'
    nt.links.new(tc.outputs['Object'], sep.inputs[0]); nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    nt.links.new(nz.outputs['Fac'], add.inputs[0]); add.inputs[1].default_value = 3.0
    nt.links.new(sep.outputs['Z'], add.inputs[2])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 2.5; mr.inputs['From Max'].default_value = 9.0
    nt.links.new(add.outputs[0], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], ramp.inputs['Fac'])
    ramp.color_ramp.elements[0].color = lrgb((0.42, 0.36, 0.29))      # packed dirt / sand in town
    ramp.color_ramp.elements[1].color = lrgb((0.11, 0.17, 0.3))       # dark blue hill
    nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    return m


def grid_mesh(name, x0, x1, y0, y1, step, fz, material):
    nx = int((x1 - x0) / step) + 1
    ny = int((y1 - y0) / step) + 1
    verts = [(x0 + i * step, y0 + j * step, fz(x0 + i * step, y0 + j * step)) for j in range(ny) for i in range(nx)]
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
    o = mesh_obj(name, verts, faces, (0, 0, 0), material=material, smooth=True)
    return o


# ---------------------------------------------------------------- baking a group of parts into one mesh (for instancing)
def bake_group(root, name):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    mats = []
    inv = root.matrix_world.inverted()
    parts = descendants(root, ('MESH', 'CURVE', 'FONT'))
    for o in parts:
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        me.transform(inv @ o.matrix_world)
        if o.matrix_world.determinant() < 0:
            me.flip_normals()
        idx = []
        for m in me.materials:
            if m not in mats:
                mats.append(m)
            idx.append(mats.index(m))
        for p in me.polygons:
            p.material_index = idx[p.material_index] if idx else 0
        tmp = bmesh.new(); tmp.from_mesh(me)
        off = len(bm.verts)
        vmap = [bm.verts.new(v.co) for v in tmp.verts]
        for f in tmp.faces:
            try:
                nf = bm.faces.new([vmap[v.index] for v in f.verts])
                nf.material_index = f.material_index
                nf.smooth = f.smooth
            except ValueError:
                pass
        tmp.free()
        bpy.data.meshes.remove(me)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out); bm.free()
    for m in mats:
        out.materials.append(m)
    for o in parts + [root]:
        bpy.data.objects.remove(o, do_unlink=True)
    return out


def inst(me, name, loc, rotz=0.0, sx=1.0, color=None, s=1.0):
    o = bpy.data.objects.new(name, me)
    link(o)
    o.location = loc
    o.rotation_euler = (0, 0, rotz)
    o.scale = (sx * s, s, s)
    if color:
        o.color = lrgb(color)
    return o


# ---------------------------------------------------------------- materials
M = {}


def materials():
    if M:
        return M
    wall = bpy.data.materials.new('wall_oc')
    if wall.node_tree is None:
        wall.use_nodes = True
    nt = wall.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.88
    oi = nt.nodes.new('ShaderNodeObjectInfo')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.3
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 0.82; mr.inputs['To Max'].default_value = 1.08
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1.0
    nt.links.new(oi.outputs['Color'], mul.inputs[6])
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    for i in range(3):
        nt.links.new(mr.outputs['Result'], comb.inputs[i])
    nt.links.new(comb.outputs[0], mul.inputs[7])
    nt.links.new(mul.outputs[2], b.inputs['Base Color'])
    M['wall'] = wall
    M['trim'] = mat((0.9, 0.88, 0.8), 0.7)
    M['lit'] = mat(WARM, 0.4, emit=3.2, name='win_lit')
    M['lit2'] = mat((1.0, 0.75, 0.45), 0.4, emit=2.6, name='win_lit2')
    M['dark'] = mat((0.05, 0.07, 0.1), 0.25, name='win_dark')
    M['door'] = mat((0.32, 0.2, 0.12), 0.8)
    M['door2'] = mat((0.15, 0.35, 0.45), 0.7)
    M['roof'] = mat((0.5, 0.5, 0.52), 0.9)
    M['lamina'] = mat((0.55, 0.58, 0.6), 0.45, metal=0.6)
    M['tinaco'] = mat((0.05, 0.05, 0.06), 0.5)
    M['stone'] = mat((0.42, 0.4, 0.38), 0.95)
    M['rail'] = mat((0.85, 0.88, 0.85), 0.5, metal=0.3)
    M['concrete'] = mat((0.62, 0.6, 0.56), 0.9)
    M['thatch'] = mat((0.62, 0.48, 0.26), 0.95)
    M['wood'] = mat((0.4, 0.28, 0.18), 0.85)
    M['black'] = mat((0.03, 0.03, 0.03), 0.6)
    M['bulb'] = mat((1.0, 0.75, 0.4), 0.3, emit=7.0, name='bulb')
    M['sign'] = mat((0.95, 0.93, 0.85), 0.6, emit=0.4, emit_rgb=(1, 0.9, 0.7), name='signboard')
    return M


def text_obj(name, s, loc, size, parent, color=(0.1, 0.1, 0.12), rotx=PI / 2, emit=0.0):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = s
    cu.size = size
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.extrude = 0.01
    o = bpy.data.objects.new(name, cu)
    link(o, parent)
    o.location = loc
    o.rotation_euler = (rotx, 0, 0)
    cu.materials.append(mat(color, 0.5, emit=emit))
    return o


# ---------------------------------------------------------------- building generator (front faces -Y)
FLOOR = 2.9


def building(name, w, d, floors, rng, balcony=True, tinaco=True, stairs=False, lit=0.5, door_slot=None):
    m = materials()
    r = empty(name)
    Hh = floors * FLOOR
    box(name + 'w', (w, d, Hh), (0, 0, Hh / 2), (0, 0, 0), r, 0.04, material=m['wall'])
    box(name + 'c', (w + 0.25, d + 0.25, 0.22), (0, 0, Hh + 0.08), (0, 0, 0), r, 0.03, material=m['trim'])
    box(name + 'p', (w + 0.1, d + 0.1, 0.35), (0, 0, Hh + 0.3), (0, 0, 0), r, 0.03, material=m['wall'])
    box(name + 'rf', (w - 0.3, d - 0.3, 0.1), (0, 0, Hh + 0.22), (0, 0, 0), r, 0.0, material=m['roof'])
    box(name + 'base', (w + 0.08, d + 0.08, 0.45), (0, 0, 0.22), (0, 0, 0), r, 0.02, material=m['trim'])
    n = max(1, int((w - 0.6) / 1.9))
    xs = [(-w / 2 + (k + 0.5) * w / n) for k in range(n)]
    ds = door_slot if door_slot is not None else rng.randrange(n)
    fy = -d / 2
    for f in range(floors):
        z0 = f * FLOOR
        bal = balcony and f >= 1 and rng.random() < 0.55
        for k, x in enumerate(xs):
            if f == 0 and k == ds:
                box(name + 'df%d' % k, (1.2, 0.1, 2.3), (x, fy - 0.03, z0 + 1.15), (0, 0, 0), r, 0.02, material=m['trim'])
                box(name + 'd%d' % k, (0.95, 0.12, 2.1), (x, fy - 0.05, z0 + 1.05), (0, 0, 0), r, 0.02,
                    material=m['door'] if rng.random() < 0.6 else m['door2'])
                continue
            gl = m['lit'] if rng.random() < lit else m['dark']
            if bal and k == ds % n:
                box(name + 'bd%d_%d' % (f, k), (0.95, 0.12, 2.0), (x, fy - 0.05, z0 + 1.0), (0, 0, 0), r, 0.02, material=gl)
                box(name + 'bs%d_%d' % (f, k), (1.9, 0.9, 0.12), (x, fy - 0.45, z0 + 0.06), (0, 0, 0), r, 0.02, material=m['trim'])
                for px in (-0.9, -0.45, 0.0, 0.45, 0.9):
                    box(name + 'bp%d_%d_%.2f' % (f, k, px), (0.05, 0.05, 0.9), (x + px, fy - 0.86, z0 + 0.55), (0, 0, 0), r, 0.0, material=m['rail'])
                box(name + 'br%d_%d' % (f, k), (1.9, 0.07, 0.07), (x, fy - 0.86, z0 + 1.0), (0, 0, 0), r, 0.0, material=m['rail'])
                for sx in (-1, 1):
                    box(name + 'brs%d_%d_%d' % (f, k, sx), (0.07, 0.85, 0.07), (x + sx * 0.92, fy - 0.45, z0 + 1.0), (0, 0, 0), r, 0.0, material=m['rail'])
                continue
            box(name + 'wf%d_%d' % (f, k), (1.1, 0.1, 1.2), (x, fy - 0.03, z0 + 1.6), (0, 0, 0), r, 0.02, material=m['trim'])
            box(name + 'wg%d_%d' % (f, k), (0.85, 0.12, 0.95), (x, fy - 0.05, z0 + 1.6), (0, 0, 0), r, 0.01, material=gl)
            box(name + 'ws%d_%d' % (f, k), (1.2, 0.22, 0.08), (x, fy - 0.1, z0 + 0.98), (0, 0, 0), r, 0.01, material=m['trim'])
        # side windows
        for sx in (-1, 1):
            if d > 3 and rng.random() < 0.7:
                gl = m['lit2'] if rng.random() < lit else m['dark']
                box(name + 'sw%d_%d' % (f, sx), (0.1, 0.9, 1.0), (sx * (w / 2 + 0.03), rng.uniform(-d / 4, d / 4), z0 + 1.6), (0, 0, 0), r, 0.01, material=gl)
    if tinaco:
        tx = rng.uniform(-w / 2 + 0.8, w / 2 - 0.8); ty = rng.uniform(-d / 2 + 0.8, d / 2 - 0.8) * 0.5 + d * 0.15
        cyl(name + 'tin', 0.45, 0.95, (tx, ty, Hh + 0.8), (0, 0, 0), r, verts=16, material=m['tinaco'])
        box(name + 'tinb', (1.0, 1.0, 0.3), (tx, ty, Hh + 0.32), (0, 0, 0), r, 0.02, material=m['concrete'])
    if stairs and floors >= 2:
        sx = 1 if rng.random() < 0.5 else -1
        steps = 12
        for k in range(steps):
            z = (k + 1) * FLOOR / steps
            box(name + 'st%d' % k, (0.9, 0.3, 0.12), (sx * (w / 2 + 0.47), -d / 2 + 0.6 + k * 0.28, z - 0.06), (0, 0, 0), r, 0.01,
                material=m['concrete'])
        box(name + 'stl', (0.9, 1.0, 0.15), (sx * (w / 2 + 0.47), -d / 2 + 0.6 + steps * 0.28 + 0.35, FLOOR - 0.07), (0, 0, 0), r, 0.01,
            material=m['concrete'])
        box(name + 'stw', (0.12, steps * 0.28 + 0.8, 0.07), (sx * (w / 2 + 0.9), -d / 2 + 0.6 + steps * 0.14, FLOOR * 0.55 + 0.9),
            (0, 0, 0), r, 0.0, rot=(math.atan2(FLOOR, steps * 0.28), 0, 0), material=m['rail'])
        # supports under the landing so it doesn't float
        box(name + 'stcol', (0.2, 0.2, FLOOR), (sx * (w / 2 + 0.47), -d / 2 + 0.6 + steps * 0.28 + 0.35, FLOOR / 2 - 0.07), (0, 0, 0), r, 0.0,
            material=m['concrete'])
    return r


def place_building(group, me, name, x, y, w, d, color, sx=1.0, rotz=0.0, plinth=True):
    """put an instance so it sits on the terrain; adds a stone plinth down to the lowest ground point"""
    cs = [(x + ax * w / 2, y + ay * d / 2) for ax in (-1, 1) for ay in (-1, 1)]
    hs = [H(cx, cy) for cx, cy in cs] + [H(x, y)]
    top, low = max(hs), min(hs)
    o = inst(me, name, (x, y, top), rotz, sx, color)
    objs = [o]
    if plinth and top - low > 0.02:
        p = box(name + '_plinth', (w + 0.3, d + 0.3, top - low + 0.5), (x, y, (top + low) / 2 - 0.25), (0, 0, 0), None, 0.03,
                material=materials()['stone'])
        objs.append(p)
    reg(group, objs)
    FOOT.append((name, x - w / 2, x + w / 2, y - d / 2, y + d / 2))
    return o


# ---------------------------------------------------------------- special buildings
def bodega(x, y):
    """fish warehouse: big roll-up door, corrugated pitched roof, sign"""
    m = materials()
    w, d, h = 6.6, 7.0, 4.4
    r = empty('bodega', (x, y, H(x, y)))
    box('bod_w', (w, d, h), (0, 0, h / 2), (0.62, 0.72, 0.78), r, 0.04, rough=0.85)
    box('bod_base', (w + 0.08, d + 0.08, 0.5), (0, 0, 0.25), (0, 0, 0), r, 0.02, material=m['concrete'])
    # pitched lamina roof: two slanted slabs + ridge, ribs for the corrugation
    ang = math.atan2(1.2, w / 2)
    L = (w / 2) / math.cos(ang) + 0.35
    for sx in (-1, 1):
        box('bod_roof%d' % sx, (L, d + 0.6, 0.08), (sx * w / 4, 0, h + 0.6), (0, 0, 0), r, 0.0, rot=(0, sx * ang, 0), material=m['lamina'])
        for k in range(12):
            yy = -d / 2 - 0.2 + k * (d + 0.4) / 11
            box('bod_rib%d_%d' % (sx, k), (L, 0.05, 0.05), (sx * w / 4, yy, h + 0.66), (0, 0, 0), r, 0.0, rot=(0, sx * ang, 0),
                material=m['lamina'])
    # gable front wall triangle
    mesh_obj('bod_gable', [(-w / 2, -d / 2 + 0.0, h), (w / 2, -d / 2 + 0.0, h), (0, -d / 2 + 0.0, h + 1.2)], [(0, 1, 2)],
             (0.62, 0.72, 0.78), r)
    mesh_obj('bod_gableB', [(-w / 2, d / 2, h), (0, d / 2, h + 1.2), (w / 2, d / 2, h)], [(0, 1, 2)], (0.62, 0.72, 0.78), r)
    # roll-up door with slats
    box('bod_door', (3.4, 0.1, 3.0), (-0.9, -d / 2 - 0.04, 1.5), (0.45, 0.48, 0.5), r, 0.02, metal=0.5, rough=0.5)
    for k in range(10):
        box('bod_slat%d' % k, (3.4, 0.04, 0.03), (-0.9, -d / 2 - 0.1, 0.2 + k * 0.29), (0.3, 0.32, 0.34), r, 0.0)
    box('bod_doorf', (3.7, 0.12, 0.2), (-0.9, -d / 2 - 0.05, 3.1), (0.2, 0.3, 0.4), r, 0.02)
    # small lit office window + side door
    box('bod_win', (0.9, 0.12, 0.9), (2.2, -d / 2 - 0.05, 1.8), (0, 0, 0), r, 0.01, material=m['lit'])
    box('bod_winf', (1.1, 0.1, 1.1), (2.2, -d / 2 - 0.03, 1.8), (0, 0, 0), r, 0.01, material=m['trim'])
    # sign board (unlit, readable but not brighter than characters)
    sb = box('bod_sign', (4.8, 0.12, 0.75), (0, -d / 2 - 0.12, h - 0.25), (0, 0, 0), r, 0.02, material=m['sign'])
    text_obj('bod_txt', 'BODEGA EL PELÍCANO', (0, -d / 2 - 0.2, h - 0.2), 0.42, r, color=(0.08, 0.25, 0.45))
    text_obj('bod_txt2', 'COOPERATIVA BAHÍA AZUL', (0, -d / 2 - 0.2, h - 0.5), 0.17, r, color=(0.08, 0.25, 0.45))
    # lamp over the door
    box('bod_lamp', (0.3, 0.25, 0.15), (-0.9, -d / 2 - 0.2, 3.45), (0, 0, 0), r, 0.02, material=m['bulb'])
    # fish crates + ice chests stacked by the wall
    for k, (cx, cz, col) in enumerate([(1.6, 0.18, (0.2, 0.45, 0.8)), (2.25, 0.18, (0.2, 0.45, 0.8)), (1.9, 0.53, (0.85, 0.25, 0.2))]):
        box('bod_crate%d' % k, (0.6, 0.45, 0.35), (cx, -d / 2 - 0.4, cz), col, r, 0.03)
    box('bod_ice', (0.9, 0.5, 0.55), (3.0 - 0.1, -d / 2 - 0.42, 0.28), (0.95, 0.95, 0.95), r, 0.06)
    reg('bodega', descendants(r))
    FOOT.append(('bodega', x - w / 2, x + w / 2, y - d / 2, y + d / 2))
    return r


def tienda(x, y):
    """corner shop, 2 floors, striped awning and sign"""
    m = materials()
    rng = random.Random(77)
    w, d = 3.9, 5.0
    r = building('tienda', w, d, 2, rng, balcony=False, tinaco=True, lit=0.9, door_slot=0)
    # awning (striped) over the ground floor
    for k in range(6):
        col = (0.85, 0.15, 0.15) if k % 2 == 0 else (0.95, 0.95, 0.92)
        box('tie_aw%d' % k, (w / 6, 1.3, 0.06), (-w / 2 + (k + 0.5) * w / 6, -d / 2 - 0.62, 2.55), col, r, 0.0, rot=(-0.3, 0, 0))
    box('tie_awf', (w, 0.06, 0.22), (0, -d / 2 - 1.24, 2.3), (0.85, 0.15, 0.15), r, 0.0)
    box('tie_sign', (w - 0.2, 0.1, 0.55), (0, -d / 2 - 0.08, 3.05), (0, 0, 0), r, 0.02, material=m['sign'])
    text_obj('tie_txt', 'ABARROTES LUPITA', (0, -d / 2 - 0.15, 3.05), 0.3, r, color=(0.7, 0.1, 0.1))
    # drinks cooler + crate outside
    box('tie_cool', (0.7, 0.6, 1.3), (1.3, -d / 2 - 0.45, 0.65), (0.15, 0.4, 0.8), r, 0.05)
    box('tie_coolg', (0.5, 0.05, 0.9), (1.3, -d / 2 - 0.76, 0.75), (0, 0, 0), r, 0.01, material=m['lit2'])
    me = bake_group(r, 'tienda_me')
    o = inst(me, 'tienda', (x, y, H(x, y)), color=(0.98, 0.85, 0.35))
    reg('tienda', o)
    FOOT.append(('tienda', x - w / 2, x + w / 2, y - d / 2, y + d / 2))
    return o


def palapa(x, y, z):
    """seafood stand with a palm-thatch roof (on the malecon)"""
    m = materials()
    r = empty('palapa', (x, y, z))
    for px in (-1.4, 1.4):
        for py in (-1.1, 1.1):
            box('pal_post%.1f%.1f' % (px, py), (0.16, 0.16, 2.6), (px, py, 1.3), (0, 0, 0), r, 0.02, material=m['wood'])
    # thatch: stacked pyramids
    for k, (s, zz) in enumerate([(1.0, 2.6), (0.7, 3.05), (0.4, 3.4)]):
        v = [(-1.9 * s, -1.6 * s, 0), (1.9 * s, -1.6 * s, 0), (1.9 * s, 1.6 * s, 0), (-1.9 * s, 1.6 * s, 0), (0, 0, 0.75)]
        f = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)]
        o = mesh_obj('pal_roof%d' % k, v, f, (0, 0, 0), r, (0, 0, zz), material=m['thatch'])
        sd = o.modifiers.new('sol', 'SOLIDIFY'); sd.thickness = 0.12
    # fringe
    for k in range(22):
        a = k / 22.0
        px = -1.9 + 3.8 * a
        box('pal_fr%d' % k, (0.18, 0.04, 0.35), (px, -1.62, 2.45), (0, 0, 0), r, 0.0, material=m['thatch'], rot=(0.15, 0, 0))
    # counter, stools, sign, hanging bulb
    box('pal_counter', (2.6, 0.6, 1.0), (0, -0.7, 0.5), (0.2, 0.55, 0.6), r, 0.04)
    box('pal_top', (2.8, 0.75, 0.08), (0, -0.72, 1.04), (0.85, 0.8, 0.7), r, 0.02)
    for sx in (-0.9, 0.0, 0.9):
        cyl('pal_stool%.1f' % sx, 0.18, 0.7, (sx, -1.35, 0.35), (0.85, 0.3, 0.2), r, verts=12)
    box('pal_sign', (2.2, 0.1, 0.45), (0, -1.66, 2.15), (0, 0, 0), r, 0.02, material=m['sign'])
    text_obj('pal_txt', 'MARISCOS LA OLA', (0, -1.73, 2.15), 0.24, r, color=(0.05, 0.35, 0.5))
    box('pal_bulb', (0.12, 0.12, 0.16), (0, 0, 2.35), (0, 0, 0), r, 0.02, material=m['bulb'])
    for k, col in enumerate([(0.9, 0.9, 0.95), (0.2, 0.45, 0.8)]):
        box('pal_cooler%d' % k, (0.7, 0.45, 0.5), (0.9 - k * 1.7, 0.75, 0.25), col, r, 0.05)
    reg('palapa', descendants(r))
    FOOT.append(('palapa', x - 1.9, x + 1.9, y - 1.62, y + 1.6))
    return r


def church(x, y):
    m = materials()
    z = H(x, y)
    r = empty('church', (x, y, z))
    white = (0.92, 0.9, 0.85)
    box('ch_body', (6.0, 9.0, 5.5), (0, 2.0, 2.75), white, r, 0.05, rough=0.9)
    box('ch_roof', (6.3, 9.3, 0.25), (0, 2.0, 5.6), (0.55, 0.3, 0.25), r, 0.03)
    box('ch_tower', (3.0, 3.0, 9.0), (0, -2.0, 4.5), white, r, 0.05, rough=0.9)
    box('ch_bel', (3.3, 3.3, 0.3), (0, -2.0, 9.1), (0.8, 0.78, 0.72), r, 0.03)
    for sx in (-1, 1):  # belfry openings (dark) on front and sides
        box('ch_open%d' % sx, (0.9, 3.05, 1.6), (sx * 0.0, -2.0, 9.6), (0.05, 0.05, 0.08), r, 0.0) if sx == 1 else \
            box('ch_openS', (3.05, 0.9, 1.6), (0, -2.0, 7.7), (0.05, 0.05, 0.08), r, 0.0)
    box('ch_cap', (2.4, 2.4, 1.4), (0, -2.0, 10.0), white, r, 0.4)
    sphere('ch_dome', 0.9, (0, -2.0, 10.8), white, r, (1, 1, 0.9))
    box('ch_cross1', (0.12, 0.12, 1.1), (0, -2.0, 12.1), (0.85, 0.75, 0.4), r, 0.0)
    box('ch_cross2', (0.6, 0.12, 0.12), (0, -2.0, 12.35), (0.85, 0.75, 0.4), r, 0.0)
    box('ch_door', (1.4, 0.12, 2.5), (0, -3.55, 1.25), (0.35, 0.2, 0.12), r, 0.02)
    box('ch_rose', (0.8, 0.12, 0.8), (0, -3.55, 4.0), (0, 0, 0), r, 0.02, material=m['lit'])
    box('ch_clock', (0.9, 0.08, 0.9), (0, -3.56, 6.3), (0.95, 0.95, 0.9), r, 0.02, emit=0.3)
    # plinth down the slope
    low = min(H(x + ax * 3.2, y + ay) for ax in (-1, 1) for ay in (-3.6, 6.6))
    box('ch_plinth', (6.6, 10.4, z - low + 0.6), (0, 1.5, (low - z) / 2 - 0.3 + 0.0), (0, 0, 0), r, 0.02, material=m['stone'])
    reg('church', descendants(r))
    FOOT.append(('church', x - 3.3, x + 3.3, y - 3.6, y + 6.6))
    return r


def lighthouse(x, y, z):
    m = materials()
    r = empty('faro', (x, y, z))
    for k in range(5):
        col = (0.95, 0.95, 0.92) if k % 2 == 0 else (0.85, 0.18, 0.15)
        cyl('faro_s%d' % k, 1.0 - k * 0.1, 1.6, (0, 0, 0.8 + k * 1.6), col, r, r2=0.9 - k * 0.1, verts=20)
    cyl('faro_deck', 0.9, 0.2, (0, 0, 8.1), (0.2, 0.2, 0.22), r, verts=20)
    cyl('faro_lamp', 0.45, 0.9, (0, 0, 8.65), (1, 0.9, 0.6), r, verts=16, emit=12.0)
    cyl('faro_cap', 0.6, 0.5, (0, 0, 9.3), (0.85, 0.18, 0.15), r, r2=0.1, verts=16)
    box('faro_rock', (4.5, 4.5, 2.0), (0, 0, -0.6), (0.25, 0.27, 0.3), r, 0.5)
    point_light('faro_light', (x, y, z + 8.65), (1.0, 0.85, 0.6), 300.0, 0.3)
    return r


# ---------------------------------------------------------------- malecon, benches, poles + bulbs
def malecon():
    m = materials()
    x0, x1, yf, yb = -62.0, 62.0, 7.6, 10.8
    box('mal_slab', (x1 - x0, yb - yf, 0.75), ((x0 + x1) / 2, (yf + yb) / 2, 0.8 - 0.375), (0, 0, 0), None, 0.02, material=m['concrete'])
    box('mal_curb', (x1 - x0, 0.25, 0.12), ((x0 + x1) / 2, yf + 0.12, 0.86), (0, 0, 0), None, 0.02, material=m['trim'])
    gap = (-2.7, 2.7)
    # railing posts + two rails, with an opening for the stairs to the pier
    for seg in ((x0 + 0.3, gap[0]), (gap[1], x1 - 0.3)):
        a, b = seg
        n = int((b - a) / 1.6)
        for k in range(n + 1):
            px = a + (b - a) * k / n
            reg('malrail', box('mal_post%.1f' % px, (0.08, 0.08, 1.0), (px, yf + 0.12, 1.3), (0, 0, 0), None, 0.0, material=m['rail']))
        for zz in (1.75, 1.3):
            reg('malrail', box('mal_rail%.1f_%.1f' % (a, zz), (b - a, 0.07, 0.07), ((a + b) / 2, yf + 0.12, zz), (0, 0, 0), None, 0.0, material=m['rail']))
    # stairs down to the beach/pier
    for k in range(5):
        z = 0.8 - (k + 1) * 0.14
        box('mal_step%d' % k, (5.2, 0.4, 0.14 + 0.5), (0, yf - 0.2 - k * 0.4, z - 0.25), (0, 0, 0), None, 0.01, material=m['concrete'])
    # benches facing the sea
    for k, bx in enumerate([-28.5, -16.5, 10.0, 16.6, -45.0, 40.0]):
        r = empty('bench%d' % k, (bx, 8.6, 0.8))
        box('bn_seat%d' % k, (1.8, 0.45, 0.08), (0, 0, 0.45), (0, 0, 0), r, 0.01, material=m['wood'])
        box('bn_back%d' % k, (1.8, 0.08, 0.4), (0, 0.24, 0.75), (0, 0, 0), r, 0.01, material=m['wood'])
        for sx in (-0.75, 0.75):
            box('bn_leg%d%.1f' % (k, sx), (0.08, 0.45, 0.45), (sx, 0, 0.22), (0, 0, 0), r, 0.0, material=m['rail'])
        reg('bench%d' % k, descendants(r))
    # planters around the palms that stand on the walkway
    for k, (px, py) in enumerate([(-20.0, 9.0), (19.4, 8.15)]):
        cyl('planter%d' % k, 0.7, 0.35, (px, py, 0.97), (0.6, 0.58, 0.52), None, verts=20)


def poles_and_bulbs():
    m = materials()
    pts = [(-17.2, 10.2), (-10.4, 11.4), (-6.0, 11.0), (5.9, 9.2), (12.8, 11.4), (19.0, 11.3)]
    poles = []
    for k, (px, py) in enumerate(pts):
        r = empty('pole%d' % k, (px, py, H(px, py)))
        box('pole_m%d' % k, (0.2, 0.2, 7.0), (0, 0, 3.5), (0.33, 0.26, 0.2), r, 0.02, rough=0.9)
        box('pole_x%d' % k, (1.2, 0.12, 0.12), (0, 0, 6.6), (0.33, 0.26, 0.2), r, 0.01)
        reg('pole%d' % k, descendants(r))
        poles.append(Vector((px, py, H(px, py) + 6.55)))
    # cables between consecutive poles (sagging), with bulbs on the lower string
    for k in range(len(poles) - 1):
        a, b = poles[k], poles[k + 1]
        for dz, bulbs in ((0.0, False), (-0.45, True)):
            pts_c = []
            for i in range(13):
                u = i / 12
                p = a.lerp(b, u) + Vector((0, 0, dz - 0.9 * math.sin(PI * u)))
                pts_c.append(tuple(p))
            curve_obj('cable%d_%d' % (k, bulbs), pts_c, 0.012, (0.02, 0.02, 0.02), None, rough=0.8)
            if bulbs:
                for i in range(1, 12, 2):
                    u = i / 12
                    p = a.lerp(b, u) + Vector((0, 0, dz - 0.9 * math.sin(PI * u)))
                    curve_obj('bw%d_%d' % (k, i), [tuple(p), tuple(p + Vector((0, 0, -0.22)))], 0.006, (0.02, 0.02, 0.02), None)
                    sphere('bulb%d_%d' % (k, i), 0.07, tuple(p + Vector((0, 0, -0.3))), (0, 0, 0), None, seg=10, material=m['bulb'])
    return poles


# ---------------------------------------------------------------- far arm of the bay (west), low detail
def shore_x(y):
    """x of the west shoreline for y < 5 (the bay curves toward the south)"""
    return -50.0 - 50.0 * (1 - math.exp(-max(0.0, 5 - y) / 25.0))


def G(x, y):
    """height of the west arm land"""
    xs = shore_x(y)
    d = xs - x                     # metres inland (west of the shore)
    d = min(d, (y + 96.0) * 1.5)      # the arm ends in a point near y = -96
    if d < 0:
        return -1.5 + 0.08 * d
    return -0.4 + min(d, 10) * 0.15 + max(0, d - 10) * 0.42 + 3.0 * math.sin(y / 13.0) * min(1, d / 30)


# ---------------------------------------------------------------- boat
def boat():
    m = materials()
    r = empty('barquito')
    L, W = 5.2, 1.9
    v = [(-W / 2, -L / 2 + 1.0, 0.9), (W / 2, -L / 2 + 1.0, 0.9), (0, -L / 2, 1.05), (0, -L / 2 + 0.3, 0.1),
         (-W / 2 * 0.8, -L / 2 + 1.2, 0.0), (W / 2 * 0.8, -L / 2 + 1.2, 0.0),
         (-W / 2, L / 2, 0.85), (W / 2, L / 2, 0.85), (-W / 2 * 0.8, L / 2, 0.15), (W / 2 * 0.8, L / 2, 0.15)]
    f = [(2, 1, 0), (0, 1, 5, 4), (2, 0, 4, 3), (1, 2, 3, 5), (4, 5, 9, 8), (0, 4, 8, 6), (5, 1, 7, 9), (6, 8, 9, 7)]
    hull = mesh_obj('bq_hull', v, f, (0.95, 0.95, 0.93), r, rough=0.45)
    box('bq_stripe1', (W * 1.02, L - 1.2, 0.16), (0, 0.6, 0.62), (0.1, 0.35, 0.8), r, 0.02)
    box('bq_deck', (W * 0.86, L - 1.3, 0.06), (0, 0.6, 0.8), (0.55, 0.42, 0.3), r, 0.01)
    box('bq_cabin', (1.2, 1.3, 1.1), (0, 0.9, 1.35), (0.95, 0.95, 0.93), r, 0.04)
    box('bq_cabroof', (1.35, 1.45, 0.1), (0, 0.9, 1.95), (0.1, 0.35, 0.8), r, 0.02)
    box('bq_cabwin', (1.0, 0.08, 0.4), (0, 0.23, 1.55), (0, 0, 0), r, 0.01, material=m['lit'])
    box('bq_mast', (0.08, 0.08, 2.4), (0, -0.4, 2.0), (0.85, 0.85, 0.82), r, 0.0)
    box('bq_boom', (0.05, 1.2, 0.05), (0, -0.0, 2.6), (0.85, 0.85, 0.82), r, 0.0, rot=(0.3, 0, 0))
    sphere('bq_lamp', 0.1, (0, -0.4, 3.25), (1, 0.8, 0.5), r, emit=14.0, seg=10)
    curve_obj('bq_rope', [(0, -0.4, 3.1), (0, -2.55, 1.05)], 0.008, (0.15, 0.15, 0.15), r)
    point_light('bq_light', (0, -0.4, 3.15), (1.0, 0.72, 0.42), 35.0, 0.05, r)
    box('bq_net', (0.9, 0.7, 0.25), (0, 2.0, 0.95), (1.0, 0.45, 0.1), r, 0.08)
    return r


def boat_pose(b, T, path):
    """slow drift along the path (list of (T, (x, y, heading))) with a gentle rocking"""
    for (t0, p0), (t1, p1) in zip(path, path[1:]):
        if t0 <= T <= t1 or (T > t1 and (t1, p1) == path[-1]):
            u = min(1.0, max(0.0, (T - t0) / (t1 - t0)))
            x = p0[0] + (p1[0] - p0[0]) * u
            y = p0[1] + (p1[1] - p0[1]) * u
            hd = p0[2] + (p1[2] - p0[2]) * u
            break
    else:
        x, y, hd = path[0][1]
    b.location = (x, y, -0.07 + 0.03 * math.sin(T * 1.3))
    b.scale = (0.55, 0.55, 0.55)
    b.rotation_euler = (0.035 * math.sin(T * 1.1 + 0.5), 0.05 * math.sin(T * 0.9), hd + 0.03 * math.sin(T * 0.4))


# ---------------------------------------------------------------- build all
def build_town(V=None):
    m = materials()
    rng = random.Random(2024)
    # recolour the existing hills (dark blue, not black)
    for mt in bpy.data.materials:
        pass
    for o in bpy.data.objects:
        if o.name.startswith('hill'):
            o.data.materials[0] = mat((0.1, 0.15, 0.27), 0.95, name='hill_blue')
            break
    hb = bpy.data.materials['hill_blue']
    for o in bpy.data.objects:
        if o.name.startswith('hill'):
            o.data.materials[0] = hb
    # terrain (town side) + west arm
    gm = ground_mat()
    terr = grid_mesh('terrain', -160, 160, 8, 140, 2.0, H, gm)
    arm = grid_mesh('bayarm', -230, -46, -130, 8, 3.0, G, gm)
    # register the existing houses and palms for the checks
    for o in bpy.data.objects:
        if o.type == 'EMPTY' and (o.name.startswith('house') or o.name.startswith('palm')):
            reg(o.name, descendants(o))
            if o.name.startswith('house'):
                hw = [c for c in o.children if c.name.startswith('hw')][0]
                FOOT.append((o.name, o.location.x - hw.dimensions.x / 2 - 0.25, o.location.x + hw.dimensions.x / 2 + 0.25,
                             o.location.y - 2.75, o.location.y + 2.75))
    p3 = bpy.data.objects.get('palm3')
    if p3:
        p3.location.x, p3.location.y = 19.4, 8.15    # a bit away from the pink house so its fronds clear the wall
    malecon()
    # --- front row gap fillers (between the green and the orange house)
    bodega(-2.3, 15.0)
    tienda(3.65, 13.6)
    palapa(-9.4, 9.45, 0.8)
    # extra front-row houses at both ends
    protos = []
    specs = [(5.6, 5.0, 2, True), (7.2, 5.5, 1, False), (4.6, 5.0, 3, False), (6.4, 5.0, 2, False), (5.0, 4.8, 1, False),
             (8.0, 6.0, 2, True), (4.2, 4.6, 2, False), (6.8, 5.2, 3, True), (5.4, 5.0, 1, False), (6.0, 5.2, 2, True)]
    for k, (w, d, fl, st) in enumerate(specs):
        root = building('proto%d' % k, w, d, fl, random.Random(100 + k), stairs=st, lit=0.5)
        protos.append((bake_group(root, 'proto%d_me' % k), w, d, fl))
    colors = [(0.95, 0.55, 0.45), (0.45, 0.75, 0.9), (0.98, 0.85, 0.45), (0.6, 0.85, 0.6), (0.95, 0.65, 0.35),
              (0.85, 0.6, 0.85), (0.98, 0.95, 0.88), (0.4, 0.8, 0.75), (0.9, 0.4, 0.4), (0.7, 0.75, 0.95),
              (1.0, 0.75, 0.6), (0.55, 0.65, 0.9), (0.85, 0.9, 0.5), (0.95, 0.8, 0.9)]
    ci = [0]

    def col():
        c = colors[ci[0] % len(colors)]
        ci[0] += 1
        return c

    def put(name, pk, x, y, mirror=False):
        me, w, d, fl = protos[pk]
        return place_building(name, me, name, x, y, w, d, col(), -1.0 if mirror else 1.0)

    # front row, ends (outside the 4 hero houses)
    put('f1', 4, -51.5, 13.0); put('f2', 0, 49.5, 12.5, True); put('f3', 6, -57.5, 13.5, True); put('f4', 3, 57.0, 13.0)
    # row 2 (y ~ 26-29) and row 3 (y ~ 35-39), climbing the hill
    row2 = [(-36.0, 27.0, 1), (-27.5, 26.0, 2), (-19.5, 27.5, 5), (-10.5, 26.5, 3), (-2.0, 27.0, 7), (6.5, 26.0, 0),
            (14.5, 27.5, 9), (22.5, 26.5, 6), (30.5, 27.0, 8), (39.0, 26.5, 4)]
    row3 = [(-31.0, 36.5, 7), (-22.0, 37.5, 0), (-14.0, 36.0, 4), (3.5, 37.0, 9), (11.5, 36.0, 2), (19.5, 37.5, 5),
            (28.0, 36.5, 3), (36.5, 37.0, 1)]
    for k, (x, y, pk) in enumerate(row2):
        put('r2_%d' % k, pk, x, y, mirror=(k % 3 == 1))
    for k, (x, y, pk) in enumerate(row3):
        put('r3_%d' % k, pk, x, y, mirror=(k % 2 == 0))
    church(-5.0, 37.5)
    # little houses up the hill (lights climbing)
    small = []
    for k in range(4):
        root = building('sm%d' % k, 3.2 + 0.4 * k, 3.2, 1, random.Random(300 + k), balcony=False, lit=0.7)
        small.append((bake_group(root, 'sm%d_me' % k), 3.2 + 0.4 * k, 3.2, 1))
    srng = random.Random(55)
    hill_houses = []
    for k in range(26):
        for _ in range(40):
            x = srng.uniform(-55, 55); y = srng.uniform(44, 60)
            if all(abs(x - hx) > 5.0 or abs(y - hy) > 4.5 for hx, hy in hill_houses):
                break
        hill_houses.append((x, y))
        me, w, d, fl = small[k % 4]
        place_building('hh%d' % k, me, 'hh%d' % k, x, y, w, d, colors[(k * 5) % len(colors)], -1.0 if k % 2 else 1.0)
    # cardones: back on the hill, on the ground, away from houses
    for o in bpy.data.objects:
        if o.type == 'EMPTY' and o.name.startswith('cardon'):
            for _ in range(60):
                x = srng.uniform(-70, 70); y = srng.uniform(42, 66)
                if all(not (fx0 - 1.5 < x < fx1 + 1.5 and fy0 - 1.5 < y < fy1 + 1.5) for _, fx0, fx1, fy0, fy1 in FOOT):
                    break
            o.location = (x, y, H(x, y) - 0.2)
            reg(o.name, descendants(o))
    poles_and_bulbs()
    # --- west arm: low-detail lit houses along the curve + street lights + lighthouse at the tip
    far = []
    for k in range(3):
        root = building('far%d' % k, 4.5 + k, 4.0, 1 + k % 2, random.Random(500 + k), balcony=False, tinaco=False, lit=0.65)
        far.append(bake_group(root, 'far%d_me' % k))
    frng = random.Random(9)
    yy = 2.0
    k = 0
    while yy > -84:
        for row in range(4):
            d_in = 8 + row * 7 + frng.uniform(-1.5, 1.5)
            x = shore_x(yy) - d_in
            y = yy + frng.uniform(-1.5, 1.5)
            if frng.random() < 0.85:
                z = G(x, y)
                o = inst(far[k % 3], 'far_h%d' % k, (x, y, z), rotz=-PI / 2 + math.atan2(1, 0) * 0 + frng.uniform(-0.2, 0.2) + PI / 2 * 0,
                         color=colors[k % len(colors)])
                # face the bay (east-ish): houses' fronts look -Y in local; rotate so -Y points to +X
                o.rotation_euler = (0, 0, -PI / 2 + frng.uniform(-0.2, 0.2))
                k += 1
        if int(-yy) % 12 < 6:
            sphere('far_lamp%d' % k, 0.25, (shore_x(yy) - 4.5, yy, G(shore_x(yy) - 4.5, yy) + 4.0), (0, 0, 0), None,
                   seg=8, material=m['bulb'])
        yy -= 6.5
    tip_y = -88.0
    lighthouse(shore_x(tip_y) - 5.0, tip_y, G(shore_x(tip_y) - 5.0, tip_y) + 0.3)
    fix_palms()
    return dict(terrain=terr, arm=arm)


def fix_palms():
    """turn (and if needed slightly narrow) palms whose fronds touch anything else"""
    others = [o for g, objs in SOLIDS.items() if not g.startswith('palm') for o in objs]
    for p in [o for o in bpy.data.objects if o.type == 'EMPTY' and o.name.startswith('palm')]:
        px, py = p.location.x, p.location.y
        near = [o for o in others if (o.matrix_world.translation.xy - p.location.xy).length < 12 or o.type != 'EMPTY']
        def hits():
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            mine = _bvh(descendants(p), dg)
            for o in near:
                bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
                if min(v.x for v in bb) > px + 4 or max(v.x for v in bb) < px - 4 or min(v.y for v in bb) > py + 4 \
                        or max(v.y for v in bb) < py - 4:
                    continue
                for _, tb in _bvh([o], dg):
                    for _, ta in mine:
                        if ta.overlap(tb):
                            return True
            return False
        if not hits():
            continue
        done = False
        for sxy in (1.0, 0.9, 0.8, 0.7):
            for k in range(14):
                p.rotation_euler.z = k * 2 * PI / 14
                p.scale = (sxy, sxy, 1.0)
                if not hits():
                    done = True; break
            if done:
                break
        print('palm fixed', p.name, done, round(p.rotation_euler.z, 2), p.scale.x)


# ---------------------------------------------------------------- validation
def _bvh(objs, dg):
    trees = []
    for o in objs:
        if o.type not in ('MESH', 'CURVE', 'FONT'):
            continue
        try:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            bm = bmesh.new(); bm.from_mesh(me)
            bm.transform(o.matrix_world)
            trees.append((o.name, BVHTree.FromBMesh(bm)))
            bm.free(); ev.to_mesh_clear()
        except Exception as e:
            print('bvh fail', o.name, e)
    return trees


def validate(ignore_pairs=()):
    """report overlaps between solid groups and floating buildings"""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    groups = {g: _bvh(objs, dg) for g, objs in SOLIDS.items()}
    bbs = {}
    for g, objs in SOLIDS.items():
        mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
        for o in objs:
            for c in o.bound_box:
                w = o.matrix_world @ Vector(c)
                mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
        bbs[g] = (mn, mx)
    names = sorted(groups)
    issues = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            (amn, amx), (bmn, bmx) = bbs[a], bbs[b]
            if any(amx[k] < bmn[k] or bmx[k] < amn[k] for k in range(3)):
                continue
            if any(a.startswith(p) and b.startswith(q) or b.startswith(p) and a.startswith(q) for p, q in ignore_pairs):
                continue
            hit = None
            for na, ta in groups[a]:
                for nb, tb in groups[b]:
                    if ta.overlap(tb):
                        hit = (na, nb); break
                if hit:
                    break
            if hit:
                issues.append('OVERLAP %s <-> %s  (%s / %s)' % (a, b, hit[0], hit[1]))
    # floating: lowest point of each building group vs the ground under its footprint
    for name, x0, x1, y0, y1 in FOOT:
        g = SOLIDS.get(name)
        if not g:
            continue
        zmin = bbs[name][0].z
        ground = min(max(H(x, y), 0.8 if (7.6 <= y <= 10.8 and -62 <= x <= 62) else -9) for x in (x0 + 0.3, x1 - 0.3)
                     for y in (y0 + 0.3, y1 - 0.3))
        if zmin > ground + 0.05:
            issues.append('FLOAT %s by %.2f' % (name, zmin - ground))
    return issues
