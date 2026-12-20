"""Shared Blender helpers: materials, primitive builders, math/easing. Reusable for part 2."""
import bpy, bmesh, math
from mathutils import Vector

PI = math.pi
rad = math.radians


def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lrgb(rgb, a=1.0):
    return (lin(rgb[0]), lin(rgb[1]), lin(rgb[2]), a)


_mats = {}


def mat(rgb, rough=0.5, emit=0.0, spec=0.35, metal=0.0, emit_rgb=None, name=None):
    key = (tuple(rgb), rough, emit, spec, metal, tuple(emit_rgb) if emit_rgb else None)
    if key in _mats and name is None:
        return _mats[key]
    m = bpy.data.materials.new(name or 'm%d' % len(_mats))
    b = m.node_tree.nodes['Principled BSDF'] if m.node_tree else None
    if b is None:
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = lrgb(rgb)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = spec
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = lrgb(emit_rgb or rgb)
        b.inputs['Emission Strength'].default_value = emit
    if name is None:
        _mats[key] = m
    return m


def link(o, parent=None, col=None):
    col = col or bpy.context.scene.collection
    if o.name not in col.objects:
        col.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.2
    link(o, parent)
    o.location = loc
    return o


def _finish(o, me, m, bevel, size_min, smooth=True):
    me.materials.append(m)
    if bevel > 0:
        md = o.modifiers.new('bev', 'BEVEL')
        md.width = min(bevel, 0.45 * size_min)
        md.segments = 3
        md.limit_method = 'NONE'
        md.harden_normals = True
        for p in me.polygons:
            p.use_smooth = smooth
    return o


def box(name, size, loc, color, parent=None, bevel=0.03, rough=0.5, emit=0.0, rot=(0, 0, 0), material=None, metal=0.0):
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
    return _finish(o, me, material or mat(color, rough, emit, metal=metal), bevel, min(size))


def sphere(name, r, loc, color, parent=None, scale=(1, 1, 1), rough=0.45, emit=0.0, seg=24, material=None, metal=0.0):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2), radius=r)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    link(o, parent)
    o.location = loc
    o.scale = scale
    me.materials.append(material or mat(color, rough, emit, metal=metal))
    return o


def cyl(name, r, depth, loc, color, parent=None, rot=(0, 0, 0), verts=32, rough=0.5, emit=0.0, bevel=0.0, r2=None,
        material=None, metal=0.0):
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
    m = material or mat(color, rough, emit, metal=metal)
    if bevel > 0:
        _finish(o, me, m, bevel, min(r, depth))
    else:
        me.materials.append(m)
        for p in me.polygons:
            if len(p.vertices) == 4:
                p.use_smooth = True
    return o


def curve_obj(name, pts, depth, color, parent=None, loc=(0, 0, 0), taper=None, material=None, rough=0.4, emit=0.0):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = depth
    cu.bevel_resolution = 3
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
    cu.materials.append(material or mat(color, rough, emit))
    return o


def mesh_obj(name, verts, faces, color, parent=None, loc=(0, 0, 0), smooth=False, rough=0.5, emit=0.0, material=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    link(o, parent)
    o.location = loc
    me.materials.append(material or mat(color, rough, emit))
    return o


def point_light(name, loc, color, energy, radius=0.1, parent=None):
    d = bpy.data.lights.new(name, 'POINT')
    d.color = color
    d.energy = energy
    d.shadow_soft_size = radius
    o = bpy.data.objects.new(name, d)
    link(o, parent)
    o.location = loc
    return o


def descendants(root, types=('MESH', 'CURVE')):
    out, stack = [], list(root.children)
    while stack:
        o = stack.pop()
        if o.type in types:
            out.append(o)
        stack.extend(o.children)
    return out


# ---------------------------------------------------------------- easing / animation math
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def back_out(x, c1=1.7):
    x = clamp(x)
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def mixv(a, b, k):
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(len(a)))


def face_to(frm, to):
    """yaw so that a character whose front is -Y looks from frm toward to"""
    return math.atan2(to[0] - frm[0], -(to[1] - frm[1]))


def blink_at(t, times, d=0.14):
    for b in times:
        if b <= t <= b + d:
            return math.sin(PI * (t - b) / d)
    return 0.0


def shake(t, amp, freq=23.0, seed=0.0):
    """deterministic small camera shake"""
    return (amp * math.sin(t * freq + seed) * math.sin(t * 7.3 + 1.1 + seed),
            amp * 0.6 * math.sin(t * freq * 1.31 + 2.0 + seed),
            amp * 0.8 * math.sin(t * freq * 0.87 + 4.0 + seed))
