# "Nunca hables en el muelle" - scene builder + shot director (Blender / bpy, Cycles).
# Usage: python3 scene.py [--res 720] [--samples 8] [--shots 1a,2c] [--stills --pos 0.5] [--check] [--out DIR]
import bpy, math, sys, os, json, random
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ARGS = sys.argv[1:]


def arg(name, default=None):
    if name in ARGS:
        i = ARGS.index(name)
        return ARGS[i + 1] if i + 1 < len(ARGS) and not ARGS[i + 1].startswith('--') else True
    return default


RES = int(arg('--res', 720))
SAMPLES = int(arg('--samples', 8))
SHOTS_SEL = arg('--shots', None)
STILLS = bool(arg('--stills', False))
STILL_POS = arg('--pos', '0.5')
CHECK = bool(arg('--check', False))
EXPORT = arg('--export-faces', None)
OUT = arg('--out', os.path.join(HERE, 'frames'))
FPS = 30

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
SC = bpy.context.scene

from lib.common import *            # noqa
from lib import characters as CH
from lib import sets as SETS

# ---------------------------------------------------------------- render settings
SC.render.engine = 'CYCLES'
SC.cycles.device = 'CPU'
SC.cycles.samples = SAMPLES
SC.cycles.use_adaptive_sampling = True
SC.cycles.adaptive_threshold = 0.06
SC.cycles.use_denoising = True
try:
    SC.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception:
    pass
SC.cycles.max_bounces = 4
SC.cycles.diffuse_bounces = 2
SC.cycles.glossy_bounces = 2
SC.cycles.transmission_bounces = 4
SC.cycles.transparent_max_bounces = 8
SC.cycles.volume_bounces = 0
SC.cycles.caustics_reflective = False
SC.cycles.caustics_refractive = False
SC.cycles.blur_glossy = 1.0
SC.render.resolution_x = RES
SC.render.resolution_y = RES * 16 // 9
SC.render.resolution_percentage = 100
SC.render.fps = FPS
SC.render.image_settings.file_format = 'PNG'
SC.render.image_settings.color_mode = 'RGB'
SC.view_settings.view_transform = 'AgX'
try:
    SC.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    pass
SC.view_settings.exposure = 0.9
SC.render.use_persistent_data = True

# ---------------------------------------------------------------- world + sets
SETS.build_world(0.9)
PIER = SETS.build_pier()
VIL = SETS.build_village()
SEA = SETS.build_sea_and_sky()
FOG = SETS.build_fog()
from lib import town as TOWN
TOWNOBJ = TOWN.build_town(VIL)
BOAT = TOWN.boat()
BOAT_S = 0.55
# one small fishing boat drifting slowly out of the bay (positions are continuous in time across all shots)
BOAT_PATH = [(0.0, (-10.5, -7.0, -0.73)), (60.7, (-14.5, -28.3, -0.73)), (90.0, (-16.5, -38.3, -0.73))]
DZ = SETS.DECK_Z

camd = bpy.data.cameras.new('cam')
camd.clip_start = 0.05
camd.clip_end = 1200
CAM = bpy.data.objects.new('cam', camd)
link(CAM)
SC.camera = CAM

# ---------------------------------------------------------------- cast
NICO = CH.build_nico()
NICOR = CH.build_nico('nicor_')          # reflection double (only visible in the diver's glass)
CHELA = CH.build_chela()
BETO = CH.build_beto()
MARU = CH.build_maru()
BZ = CH.Buzo()
BETO_LV = empty('beto_coral_level', (0, 0, -50))
MARU_LV = empty('maru_coral_level', (0, 0, -50))
CH.add_coral(BETO, BETO_LV)
CH.add_coral(MARU, MARU_LV)
BETO_BR = CH.coral_branches(BETO, 16, 5)
MARU_BR = CH.coral_branches(MARU, 16, 8)
for o in NICOR.meshes():
    o.visible_camera = False
    o.visible_shadow = False
    o.visible_diffuse = False
    o.visible_transmission = False
    o.visible_volume_scatter = False

# little fish that "sleep" on Beto's cap
FISH = []
for k, col in enumerate([(1.0, 0.55, 0.1), (0.3, 0.75, 1.0), (1.0, 0.85, 0.2), (0.95, 0.4, 0.6)]):
    f = empty('fish%d' % k)
    box('fishb%d' % k, (0.1, 0.22, 0.12), (0, 0, 0), col, f, 0.04, emit=0.4)
    mesh_obj('fisht%d' % k, [(0, 0.1, 0), (0, 0.2, 0.07), (0, 0.2, -0.07)], [(0, 1, 2)], col, f, emit=0.4)
    for sx in (-1, 1):
        sphere('fishe%d%d' % (k, sx), 0.015, (sx * 0.05, -0.07, 0.02), (0.02, 0.02, 0.02), f, seg=8)
    FISH.append(f)

CHARS = [NICO, NICOR, CHELA, BETO, MARU]
ANIM = [CAM, SEA['moon'], SEA['moon_face'], PIER['bell'], BETO_LV, MARU_LV, BOAT] + FISH + BZ.nodes()
for c in CHARS:
    ANIM += c.nodes()
seen = set()
ANIM = [o for o in ANIM if not (o.name in seen or seen.add(o.name))]
CAM.data.dof.use_dof = True
CAM.data.dof.aperture_fstop = 64.0
CAM.data.dof.focus_distance = 10.0
EXTRA_PROPS = [(CAM.data, 'lens'), (BZ.light.data, 'energy'), (CAM.data, 'dof.focus_distance'), (CAM.data, 'dof.aperture_fstop')]

DEFAULTS = {o.name: (tuple(o.location), tuple(o.rotation_euler), tuple(o.scale)) for o in ANIM}
def pget(d, a):
    return d.path_resolve(a)


def pset(d, a, v):
    if '.' in a:
        h, t = a.rsplit('.', 1)
        setattr(d.path_resolve(h), t, v)
    else:
        setattr(d, a, v)


PROP_DEF = [pget(d, a) for d, a in EXTRA_PROPS]


def reset_all():
    for o in ANIM:
        l, r, s = DEFAULTS[o.name]
        o.location = l; o.rotation_euler = r; o.scale = s
    for (d, a), v in zip(EXTRA_PROPS, PROP_DEF):
        pset(d, a, v)
    for c in CHARS:
        c.hide()
    BZ.hide()
    for f in FISH:
        f.location = (0, 0, -250)
    BETO_LV.location = (0, 0, -50)
    MARU_LV.location = (0, 0, -50)


def upd():
    bpy.context.view_layer.update()


# ---------------------------------------------------------------- camera helpers
def set_cam(loc, target, lens=35, roll=0.0, shake_amp=0.0, t=0.0):
    loc = Vector(loc)
    if shake_amp:
        s = shake(t, shake_amp)
        loc = loc + Vector(s)
    CAM.location = loc
    d = Vector(target) - loc
    CAM.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if roll:
        CAM.rotation_euler.rotate_axis('Z', roll)
    CAM.data.lens = lens


def moon_at(yaw_off=0.0, elev=0.0, dist=300.0):
    """put the moon in the frame: yaw/elev offsets (rad) from the camera's view direction"""
    fwd = CAM.rotation_euler.to_matrix() @ Vector((0, 0, -1))
    yaw = math.atan2(fwd.y, fwd.x) + yaw_off
    pitch = math.asin(max(-1, min(1, fwd.z))) + elev
    d = Vector((math.cos(pitch) * math.cos(yaw), math.cos(pitch) * math.sin(yaw), math.sin(pitch)))
    SEA['moon'].location = CAM.location + d * dist
    # the moon always shows the same face (local -Y) to the camera, like the real one
    # and is squeezed along the radial direction to cancel the wide-angle stretch near the frame edge
    from mathutils import Matrix
    cosang = max(0.3, d.dot(fwd))
    rdir = d * d.dot(fwd) - fwd
    rdir = rdir.normalized() if rdir.length > 1e-6 else (CAM.rotation_euler.to_matrix() @ Vector((1, 0, 0)))
    zax = rdir.cross(d).normalized()
    rot = Matrix((rdir, d, zax)).transposed()
    SEA['moon'].rotation_euler = rot.to_euler()
    s = dist / 300.0
    SEA['moon'].scale = (s * cosang, s, s)
    # the face keeps the same orientation in every shot: -Y to the camera, Z = world up (projected)
    up = Vector((0, 0, 1)); zf = (up - d * up.dot(d)).normalized(); xf = d.cross(zf).normalized()
    want = Matrix((xf, d, zf)).transposed()
    SEA['moon_face'].rotation_euler = (rot.transposed() @ want).to_euler()


def push(t, D, a, b):
    """slow push-in: interpolate a->b over the shot"""
    return mixv(a, b, ease(t / D) * 0.6 + 0.4 * (t / D))


# ---------------------------------------------------------------- character motion helpers
def talk(t, rate=9.0, seed=0.0):
    v = math.sin(t * rate + seed) + 0.5 * math.sin(t * rate * 1.7 + 1.3 + seed)
    return 'open' if v > 0.55 else ('o' if v > -0.2 else 'closed')


def walk_pose(t, speed=1.0, amp=0.5):
    ph = t * 2 * PI * 0.9 * speed
    s = math.sin(ph)
    return dict(legN=(amp * s, 0, 0), legP=(-amp * s, 0, 0), armN=(-amp * 0.7 * s, rad(4), 0),
                armP=(amp * 0.7 * s, rad(-4), 0), body_loc=(0, 0, 0.03 * abs(math.cos(ph))))


def coral_branches_update(br, level_z, grow=0.25):
    upd()
    for g in br:
        z = g.matrix_world.translation.z
        k = clamp((level_z - z) / grow)
        s = 1.6 * ease(k)
        g.scale = (s, s, s) if s > 0.01 else (0.001, 0.001, 0.001)


def hug_arms():
    return dict(armN=(rad(-40), rad(-50), 0), armP=(rad(-40), rad(50), 0))


def buzo_drops(T):
    upd()
    BZ.update_drops(T)


# ---------------------------------------------------------------- shots
# Each shot: fn(t, D, T) with t = seconds from shot start, D = duration, T = absolute time.

# ===== SCENE 1 (0.00 - 9.07): aerial pier, tiny Nico, the diver rises behind him
def nico_walk_out(T, y0=-14.0, speed=0.55, brows=0.6):
    y = y0 - speed * T
    w = walk_pose(T, 0.8, 0.45)
    NICO.pose(loc=(0.15, y, DZ), rotz=0.0, mouth='closed', brows=brows, blink=blink_at(T % 3.1, [1.4]), **w)
    return y


def S_1a(t, D, T):
    y = nico_walk_out(T)
    rise = ease(t / D)
    BZ.pose(loc=(2.9, y + 2.6, -2.9 + 2.1 * rise), rotz=rad(-28), helmet=(rad(-6), rad(14), 0),
            armN=(rad(10), rad(20)), armP=(rad(25), rad(30)), glow=1.8)
    BZ.light.data.energy = 150
    buzo_drops(T)
    set_cam(push(t, D, (4.5, -43.0, 9.5), (4.2, -41.0, 9.0)), (-0.9, -16.5, 0.5), 33)
    moon_at(rad(9), rad(23))


def S_1b(t, D, T):
    y = nico_walk_out(T)
    set_cam(push(t, D, (0.55, y - 3.8, DZ + 0.32), (0.45, y - 2.7, DZ + 0.36)), (0.1, y, DZ + 0.8), 30,
            t=T, shake_amp=0.004)
    moon_at(rad(-14), rad(18))


def S_1c(t, D, T):
    nico_walk_out(T)
    PIER['bell'].rotation_euler = (0.06 * math.sin(T * 2.2), 0.03 * math.sin(T * 1.3), 0)
    by = SETS.BELL_Y
    set_cam(push(t, D, (1.3, by + 3.4, DZ + 0.5), (1.0, by + 2.5, DZ + 0.7)), (0, by, DZ + 2.4), 26)
    moon_at(rad(12), rad(10))


def S_1d(t, D, T):
    y = nico_walk_out(T)
    rise = ease(t / D)
    bx, by = -3.3, y + 4.0
    BZ.pose(loc=(bx, by, -2.6 + 0.9 * rise), rotz=rad(12), helmet=(rad(-10), rad(-15) + 0.05 * math.sin(T), 0),
            armN=(rad(10), rad(20)), armP=(rad(25), rad(30)), glow=1.0)
    BZ.light.data.energy = 80
    buzo_drops(T)
    # low over the water, looking up at the helmet emerging, slow push
    set_cam(push(t, D, (bx + 0.8, by - 4.4, 0.4), (bx + 0.7, by - 3.5, 0.5)), (bx, by, 1.5), 32,
            t=T, shake_amp=0.008)
    moon_at(rad(-12), rad(12))


# ===== SCENE 2 (9.07 - 17.84): Beto's memory - coral climbs from his boots
BETO_Y = -20.0


def beto_base(T, mouth='closed', brows=0.3, walk=False, head=(0, 0, 0)):
    y = BETO_Y - (0.5 * T if walk else 0)
    w = walk_pose(T, 0.7, 0.35) if walk else {}
    kw = dict(hug_arms())
    if walk:
        kw['legN'] = w['legN']; kw['legP'] = w['legP']; kw['body_loc'] = w['body_loc']
    shiver = 0.025 * math.sin(T * 47)
    BETO.pose(loc=(0.1 + shiver * 0.3, y, DZ), rotz=0.0, mouth=mouth, brows=brows, head=head,
              blink=blink_at(T % 2.7, [0.9]), body=(0, shiver, 0), **kw)
    return y


def S_2a(t, D, T):
    y = beto_base(t, walk=True)
    set_cam(push(t, D, (1.6, y - 4.6, DZ + 0.6), (1.4, y - 3.9, DZ + 0.7)), (0.1, y, DZ + 0.75), 32)
    moon_at(rad(-12), rad(14))


def S_2b(t, D, T):
    y = beto_base(1.5, mouth=talk(t, 8) if 0.15 < t < 1.1 else 'closed', brows=0.8, head=(rad(-5), 0, 0))
    hy = DZ + 1.45
    set_cam(push(t, D, (0.25, y - 1.75, hy - 0.05), (0.22, y - 1.45, hy - 0.02)), (0.1, y, hy), 40)
    moon_at(rad(14), rad(8))


def S_2c(t, D, T):
    y = beto_base(1.5, mouth='o', brows=1.0, head=(rad(10), 0, 0))
    lv = DZ - 0.1 + 1.25 * ease(t / D)
    BETO_LV.location = (0, 0, lv)
    coral_branches_update(BETO_BR, lv)
    set_cam(push(t, D, (0.7, y - 2.4, DZ + 0.18), (0.6, y - 2.0, DZ + 0.3)), (0.1, y, DZ + 0.62), 26, t=T, shake_amp=0.003)
    moon_at(rad(-14), rad(16))


def beto_statue(T):
    y = BETO_Y - 0.75
    BETO.pose(loc=(0.1, y, DZ), rotz=0.0, mouth='o', brows=1.0, head=(rad(10), 0, 0), **hug_arms())
    BETO_LV.location = (0, 0, DZ + 3.0)
    coral_branches_update(BETO_BR, DZ + 3.0)
    upd()
    top = BETO.head.matrix_world @ Vector((0, 0, 0.75))
    for k, f in enumerate(FISH):
        a = k * PI / 2 + 0.25 * math.sin(T * 0.7 + k)
        f.location = top + Vector((0.2 * math.cos(a), 0.2 * math.sin(a), 0.02 + 0.02 * math.sin(T * 1.3 + k)))
        f.rotation_euler = (0, 0, a + PI / 2)
        f.scale = (0.8, 0.8, 0.8)
    return y


def S_2d(t, D, T):
    y = beto_statue(T)
    set_cam(push(t, D, (-1.8, y - 3.6, DZ + 0.4), (-1.5, y - 3.0, DZ + 0.55)), (0.1, y, DZ + 0.9), 30)
    moon_at(rad(10), rad(14))


def S_2e(t, D, T):
    y = beto_statue(T)
    hy = DZ + 1.5
    set_cam(push(t, D, (0.6, y - 1.4, hy + 0.45), (0.45, y - 1.1, hy + 0.35)), (0.1, y, hy + 0.05), 40)
    moon_at(rad(-14), rad(10))


# ===== SCENE 7 (57.83 - 66.19): the diver crouches, green light on Nico, the reflection talks
N7 = (0.15, -26.0)


def nico7(T, mouth='closed', brows=1.0, head=(rad(-20), 0, 0), arms=None):
    kw = arms or dict(armN=(rad(-30), rad(-22), 0), armP=(rad(-30), rad(22), 0))
    tr = 0.012 * math.sin(T * 41)
    NICO.pose(loc=(N7[0], N7[1], DZ), rotz=rad(180), mouth=mouth, brows=brows, head=head,
              body=(0, tr, 0), blink=0.0, **kw)


def buzo7(k, T, yaw=0.0):
    """diver 2.2 m in front of Nico (Nico faces +Y toward him); k: 0 standing -> 1 bent down to his face"""
    BZ.pose(loc=(N7[0] - 0.05, N7[1] + 2.25, DZ), rotz=0.0, crouch=k, bend=rad(58) * k,
            helmet=(rad(-24) * k, rad(4) * math.sin(T * 0.8), yaw * k),
            armN=(rad(25) * k, rad(35) * k), armP=(rad(40) * k, rad(50) * k), glow=1.0 + 0.6 * k)
    BZ.light.data.energy = 60 + 100 * k
    buzo_drops(T)


def focus_on_nico(fstop):
    upd()
    CAM.data.dof.focus_distance = (CAM.matrix_world.translation - NICO.head.matrix_world.translation).length
    CAM.data.dof.aperture_fstop = fstop


def S_7a(t, D, T):
    k = ease(clamp(t / (D * 0.85)))
    nico7(T, head=(rad(-8 - 14 * k), 0, 0))
    buzo7(k, T)
    set_cam(push(t, D, (4.8, N7[1] + 0.9, DZ + 0.45), (4.3, N7[1] + 0.95, DZ + 0.55)),
            (N7[0], N7[1] + 1.0, DZ + 1.35), 22)
    moon_at(rad(-16), rad(12))
    focus_on_nico(1.0)


def S_7b(t, D, T):
    nico7(T)
    buzo7(1.0, T, rad(20))
    set_cam(push(t, D, (N7[0] + 1.3, N7[1] + 1.0, DZ + 0.85), (N7[0] + 1.2, N7[1] + 0.92, DZ + 0.9)),
            (N7[0] - 0.1, N7[1] + 0.4, DZ + 1.5), 17, t=T, shake_amp=0.003)
    moon_at(rad(15), rad(20))
    focus_on_nico(1.2)


# ---------------------------------------------------------------- shot table
TL = json.load(open(os.path.join(HERE, 'timeline.json')))
SHOTS = [
    # sid, t0, t1, fn, memory-grade
    ('1a', 0.00, 2.20, S_1a, False), ('1b', 2.20, 4.30, S_1b, False), ('1c', 4.30, 6.50, S_1c, False),
    ('1d', 6.50, 9.07, S_1d, False),
    ('2a', 9.07, 10.60, S_2a, True), ('2b', 10.60, 12.40, S_2b, True), ('2c', 12.40, 14.60, S_2c, True),
    ('2d', 14.60, 16.30, S_2d, True), ('2e', 16.30, 17.84, S_2e, True),
    ('7a', 57.83, 59.90, S_7a, False), ('7b', 59.90, 61.60, S_7b, False),
]


def frames_of(t0, t1):
    return int(round(t0 * FPS)), int(round(t1 * FPS))


def bake(fn, f0, f1, frames=None):
    for o in ANIM:
        o.animation_data_clear()
    for d in {id(d): d for d, a in EXTRA_PROPS}.values():
        d.animation_data_clear()
    D = (f1 - f0) / FPS
    rec = {}
    for f in (frames if frames is not None else range(f0, f1)):
        t = (f - f0) / FPS
        reset_all()
        TOWN.boat_pose(BOAT, f / FPS, BOAT_PATH)
        fn(t, D, f / FPS)
        rec[f] = ([(tuple(o.location), tuple(o.rotation_euler), tuple(o.scale)) for o in ANIM],
                  [pget(d, a) for d, a in EXTRA_PROPS])
    for f, (vals, props) in rec.items():
        for o, (l, r, sc) in zip(ANIM, vals):
            o.location = l; o.rotation_euler = r; o.scale = sc
            o.keyframe_insert('location', frame=f)
            o.keyframe_insert('rotation_euler', frame=f)
            o.keyframe_insert('scale', frame=f)
        for (d, a), v in zip(EXTRA_PROPS, props):
            pset(d, a, v)
            d.keyframe_insert(a, frame=f)


# ---------------------------------------------------------------- QA (framing + eye visibility)
from bpy_extras.object_utils import world_to_camera_view


def vis_meshes(root):
    out, stack = [], list(root.children)
    while stack:
        o = stack.pop()
        if o.type in ('MESH', 'CURVE') and min(o.matrix_world.to_scale()) > 1e-3:
            out.append(o)
        stack.extend(o.children)
    return out


def frame_report(sid, f):
    msgs = []
    dg = bpy.context.evaluated_depsgraph_get()
    origin = CAM.matrix_world.translation
    for ch in (NICO, CHELA, BETO, MARU):
        if ch.root.location.z < -50:
            continue
        xs, ys, zs = [], [], []
        for o in vis_meshes(ch.root):
            for c in o.bound_box:
                v = world_to_camera_view(SC, CAM, o.matrix_world @ Vector(c))
                xs.append(v.x); ys.append(v.y); zs.append(v.z)
        if min(zs) > 0 and (min(xs) < 0.01 or max(xs) > 0.99 or min(ys) < 0.01 or max(ys) > 0.99):
            msgs.append('%s OUT x[%.2f,%.2f] y[%.2f,%.2f]' % (ch.p, min(xs), max(xs), min(ys), max(ys)))
        fwd = (ch.head.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
        for o in ch.eyes.children:
            if '_eye' not in o.name:
                continue
            tgt = o.matrix_world.translation
            vv = world_to_camera_view(SC, CAM, tgt)
            if not (0 < vv.x < 1 and 0 < vv.y < 1):
                continue
            if fwd.dot((origin - tgt).normalized()) < 0.05:
                continue
            d = tgt - origin
            hit, loc, nor, idx, obj, mw = SC.ray_cast(dg, origin, d.normalized(), distance=d.length - 0.01)
            if hit and obj is not None and not obj.name.startswith(ch.p + 'eye') and not obj.name.startswith(ch.p + 'hl') \
                    and not obj.name.startswith('fog'):
                msgs.append('%s eye hidden by %s' % (ch.p, obj.name))
    if msgs:
        print('CHK', sid, f, '; '.join(msgs))


# ---------------------------------------------------------------- main
if arg('--probe', False):
    for sid, t0, t1, fn, memory in SHOTS:
        if SHOTS_SEL and sid not in SHOTS_SEL.split(','):
            continue
        f0, f1 = frames_of(t0, t1)
        for f in (f0, (f0 + f1) // 2, f1 - 1):
            reset_all(); TOWN.boat_pose(BOAT, f / FPS, BOAT_PATH); fn((f - f0) / FPS, (f1 - f0) / FPS, f / FPS); upd()
            v = world_to_camera_view(SC, CAM, BOAT.matrix_world.translation + Vector((0, 0, 1)))
            nv = world_to_camera_view(SC, CAM, NICO.head.matrix_world.translation)
            bv = world_to_camera_view(SC, CAM, BZ.helmet.matrix_world.translation)
            print('PROBE', sid, f, 'boat %.2f %.2f %.1f' % tuple(v), 'nico %.2f %.2f' % tuple(nv)[:2], 'buzo %.2f %.2f' % tuple(bv)[:2],
                  'boatpos', tuple(round(c, 1) for c in BOAT.location))
    sys.exit(0)
if arg('--ray', False):
    sx, sy, pz = [float(v) for v in arg('--ray').split(',')]
    for sid, t0, t1, fn, memory in SHOTS:
        if sid != SHOTS_SEL:
            continue
        f0, f1 = frames_of(t0, t1); f = (f0 + f1) // 2
        reset_all(); fn((f - f0) / FPS, (f1 - f0) / FPS, f / FPS); upd()
        fr = CAM.data.view_frame(scene=SC)   # tr, br, bl, tl
        xs = [v.x for v in fr]; ys = [v.y for v in fr]
        p = Vector((min(xs) + (max(xs) - min(xs)) * sx, min(ys) + (max(ys) - min(ys)) * sy, fr[0].z))
        o = CAM.matrix_world.translation; d = (CAM.matrix_world.to_3x3() @ p).normalized()
        u = (pz - o.z) / d.z
        print('RAY', sid, f, tuple(round(c, 2) for c in (o + d * u)), 'dist %.1f' % u)
    sys.exit(0)
if arg('--validate', False):
    for line in TOWN.validate(ignore_pairs=()):
        print('VAL', line)
    print('VALIDATED', flush=True)
    sys.exit(0)
os.makedirs(OUT, exist_ok=True)
sel = SHOTS_SEL.split(',') if SHOTS_SEL else None
meta = []
for sid, t0, t1, fn, memory in SHOTS:
    f0, f1 = frames_of(t0, t1)
    meta.append(dict(sid=sid, f0=f0, f1=f1, memory=memory))
    if sel and sid not in sel:
        continue
    D = (f1 - f0) / FPS
    if CHECK:
        for f in range(f0, f1, 3):
            reset_all(); TOWN.boat_pose(BOAT, f / FPS, BOAT_PATH); fn((f - f0) / FPS, D, f / FPS); upd(); frame_report(sid, f)
        print('CHECKED', sid, flush=True)
        continue
    if STILLS:
        for pstr in STILL_POS.split(':'):
            f = min(f1 - 1, f0 + int((f1 - f0) * float(pstr)))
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
json.dump(meta, open(os.path.join(HERE, 'shots.json'), 'w'))
