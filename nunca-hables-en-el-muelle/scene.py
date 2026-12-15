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
STEP = int(arg('--step', 1))
CHECK = bool(arg('--check', False))
EXPORT = arg('--export-faces', None)
OUT = arg('--out', os.path.join(HERE, 'frames'))
FPS = 30

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
SC = bpy.context.scene

from lib.common import *            # noqa
from lib import characters as CH1
from lib import characters2 as CH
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
if arg('--engine', 'cycles') == 'eevee':
    SC.render.engine = 'BLENDER_EEVEE'
    ee = SC.eevee
    for k, v in (('taa_render_samples', int(arg('--samples', 64))), ('use_shadows', True), ('use_raytracing', True),
                 ('shadow_ray_count', 2), ('shadow_step_count', 8), ('use_volumetric_shadows', True),
                 ('volumetric_tile_size', '4'), ('use_gtao', True), ('fast_gi_method', 'GLOBAL_ILLUMINATION')):
        try:
            setattr(ee, k, v)
        except Exception as ex:
            print('eevee opt', k, ex)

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
BZ = CH1.Buzo()
BETO_LV = empty('beto_coral_level', (0, 0, -50))
MARU_LV = empty('maru_coral_level', (0, 0, -50))
CHAR_GLOW = 0.22      # a touch of self-illumination so the characters read brighter at night


def brighten(chars, k=CHAR_GLOW):
    done = set()
    for c in chars:
        for o in c.meshes():
            if o.type != 'MESH':
                continue
            for m in o.data.materials:
                if m is None or m.name in done or not m.node_tree:
                    continue
                done.add(m.name)
                b = m.node_tree.nodes.get('Principled BSDF')
                if b is None:
                    continue
                if b.inputs['Emission Strength'].default_value > 0.05:
                    continue
                bc = b.inputs['Base Color']
                if bc.is_linked:
                    m.node_tree.links.new(bc.links[0].from_socket, b.inputs['Emission Color'])
                else:
                    b.inputs['Emission Color'].default_value = bc.default_value
                b.inputs['Emission Strength'].default_value = k


brighten([NICO, NICOR, CHELA])
CH.add_coral(BETO, BETO_LV)
CH.add_coral(MARU, MARU_LV)
brighten([BETO, MARU])
BETO_BR = CH.coral_branches(BETO, 16, 5)
MARU_BR = CH.coral_branches(MARU, 16, 8)
for _g in BETO_BR + MARU_BR:
    _g.scale = (0.001, 0.001, 0.001)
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

# ---------------------------------------------------------------- props (interiors, lantern, buoys, footprints)
from lib import props as PROPS
INT = PROPS.build_interiors()
TACO = INT['taco_hand']
LANT = PROPS.lantern('lantern')
BUOY_A = PROPS.buoy('buoyA', 'LE\nCONTESTO', (0.95, 0.25, 0.15), (0.85, 0.15, 0.12))
BUOY_B = PROPS.buoy('buoyB', 'TOCO LA\nCAMPANA', (0.2, 0.5, 0.95), (0.12, 0.35, 0.85))
FPRINTS = PROPS.footprints(14)
PROPS_ANIM = [TACO, LANT, BUOY_A, BUOY_B] + FPRINTS
for k, o in enumerate(PROPS_ANIM):
    o.location = (k * 3.0, 0, -250)
# green light that follows the "double" (Nico's echo) in scene 8
DBL_LIGHT = point_light('dbl_light', (0, 0, 0), (0.35, 1.0, 0.55), 0.0, 0.15)
DBL_LIGHT.location = (0, 0, -250)
PANGA = VIL['pangas'][0]
from lib import env as ENV
ENV.setup(SC, SEA, [o for o in bpy.data.objects if o.name.startswith('fog')])
ENV.set_env('night')

CHARS = [NICO, NICOR, CHELA, BETO, MARU]
ANIM = [CAM, SEA['moon'], SEA['moon_face'], PIER['bell'], BETO_LV, MARU_LV, BOAT, DBL_LIGHT] + FISH + BZ.nodes() + PROPS_ANIM + BETO_BR + MARU_BR
for c in CHARS:
    ANIM += c.nodes()
seen = set()
ANIM = [o for o in ANIM if not (o.name in seen or seen.add(o.name))]
CAM.data.dof.use_dof = True
CAM.data.dof.aperture_fstop = 64.0
CAM.data.dof.focus_distance = 10.0
EXTRA_PROPS = [(CAM.data, 'lens'), (BZ.light.data, 'energy'), (CAM.data, 'dof.focus_distance'), (CAM.data, 'dof.aperture_fstop'),
               (DBL_LIGHT.data, 'energy')]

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


# ===== SCENE 3 (17.84 - 25.41): Maru's memory - the sea says her name, she answers, coral
MARU_X, MARU_STOP = 0.1, -14.3


def maru_base(T, y, rotz=0.0, head=(0, 0, 0), mouth='closed', brows=0.4, walk=False, blink=None):
    w = walk_pose(T, 0.7, 0.35) if walk else {}
    kw = dict(armN=(rad(-10), rad(-12), 0), armP=(rad(-10), rad(12), 0))
    if walk:
        kw = dict(armN=w['armN'], armP=w['armP'], legN=w['legN'], legP=w['legP'], body_loc=w['body_loc'])
    MARU.pose(loc=(MARU_X, y, DZ), rotz=rotz, mouth=mouth, brows=brows, head=head,
              blink=blink_at(T % 2.9, [1.1]) if blink is None else blink, **kw)


def S_3a(t, D, T):
    y = MARU_STOP + 1.9 - 0.5 * t * 1.0
    y = max(y, MARU_STOP)
    maru_base(T, y, walk=True, brows=0.6)
    set_cam(push(t, D, (1.25, y - 3.3, DZ + 0.45), (1.1, y - 2.8, DZ + 0.5)), (MARU_X, y, DZ + 0.75), 30)
    moon_at(rad(-13), rad(14))


def S_3b(t, D, T):
    y = MARU_STOP
    k = ease(clamp((T - 20.9) / 0.9))           # "el mar dijo su nombre" -> she turns toward the water (+X)
    maru_base(T, y, rotz=rad(25) * k, head=(rad(4), 0, rad(45) * k), brows=0.4 + 0.6 * k)
    hy = DZ + 1.26
    set_cam(push(t, D, (2.7, y - 1.9, hy - 0.1), (2.35, y - 1.6, hy - 0.05)), (MARU_X, y, hy - 0.15), 34)
    moon_at(rad(15), rad(12))


def S_3c(t, D, T):
    y = MARU_STOP
    m = talk(T, 9) if 22.38 < T < 23.25 else ('o' if T >= 23.25 else 'closed')
    maru_base(T, y, rotz=rad(55), head=(rad(-4), 0, rad(15)), mouth=m, brows=0.2)
    hy = DZ + 1.26
    set_cam(push(t, D, (1.75, y - 0.95, hy + 0.02), (1.5, y - 0.8, hy + 0.02)), (MARU_X, y, hy), 42)
    moon_at(rad(-15), rad(9))
    focus_on(MARU, 2.0)


def S_3d(t, D, T):
    y = MARU_STOP
    maru_base(T, y, rotz=rad(55), head=(rad(-4), 0, rad(15)), mouth='o', brows=1.0, blink=0.0)
    lv = DZ - 0.1 + 1.55 * ease(t / D)
    MARU_LV.location = (0, 0, lv)
    coral_branches_update(MARU_BR, lv)
    set_cam(push(t, D, (1.25, y - 2.3, DZ + 0.25), (1.1, y - 1.95, DZ + 0.35)), (MARU_X, y, DZ + 0.7), 27, t=T, shake_amp=0.003)
    moon_at(rad(15), rad(16))


def focus_on(ch, fstop):
    upd()
    CAM.data.dof.focus_distance = (CAM.matrix_world.translation - ch.head.matrix_world.translation).length
    CAM.data.dof.aperture_fstop = fstop


# ===== SCENE 4 (25.41 - 34.77): "me toca a mi" - Nico talks while eating, asleep, to a blackboard
def S_4a(t, D, T):
    ny = 0.9
    NICO.pose(loc=(0.15, ny, DZ), rotz=0.0, mouth='closed', brows=0.9, head=(rad(-3), 0, rad(6) * math.sin(T * 0.8)),
              blink=blink_at(T % 2.6, [1.2]), armN=(rad(-6), rad(-10), 0), armP=(rad(-6), rad(10), 0),
              body=(0, 0.01 * math.sin(T * 2.0), 0))
    hy = DZ + 1.25
    set_cam(push(t, D, (0.85, ny - 2.6, DZ + 0.55), (0.75, ny - 2.15, DZ + 0.62)), (0.15, ny, hy - 0.15), 30)
    moon_at(rad(14), rad(20))
    focus_on(NICO, 2.8)


def S_4b(t, D, T):
    K = PROPS.KITCHEN
    m = talk(T, 10) if 27.7 < T < 29.4 else 'smile'
    bite = 0.5 + 0.5 * math.sin(T * 3.0)
    NICO.pose(loc=(K.x + 0.1, K.y + 1.25, K.z + 0.02), rotz=0.0, mouth=m, brows=-0.1, head=(rad(4), 0, rad(-8)),
              blink=blink_at(T % 2.4, [0.8]), legN=(rad(-90), 0, 0), legP=(rad(-90), 0, 0),
              armN=(rad(-60), rad(-18), 0), armP=(rad(-112 - 6 * bite), rad(24), 0))
    upd()
    TACO.location = NICO.hand('P')
    TACO.rotation_euler = (0, rad(-20), rad(70))
    set_cam(push(t, D, K + Vector((0.55, -1.6, 1.2)), K + Vector((0.45, -1.3, 1.2))), K + Vector((0.08, 1.2, 1.08)), 32)
    focus_on(NICO, 2.4)


def S_4c(t, D, T):
    B = PROPS.BEDROOM
    NICO.pose(loc=(B.x, B.y + 0.42, B.z + 0.86), rotz=0.0, body=(rad(-90), 0, 0), mouth=talk(T, 8, 1.0),
              brows=-0.15, blink=1.0, head=(rad(-6), 0, rad(-12)),
              armN=(rad(-12), rad(-6), 0), armP=(rad(-12), rad(6), 0))
    set_cam(push(t, D, B + Vector((0.3, 0.75, 2.15)), B + Vector((0.25, 0.95, 2.0))), B + Vector((0.0, 1.62, 0.95)), 30)
    focus_on(NICO, 2.4)


def S_4d(t, D, T):
    C = PROPS.CLASS
    m = talk(T, 10) if T < 32.75 else 'smile'
    gest = math.sin(T * 5)
    NICO.pose(loc=(C.x + 0.0, C.y + 1.25, C.z), rotz=rad(140), mouth=m, brows=-0.2, head=(rad(-14), 0, rad(-6)),
              blink=blink_at(T % 2.2, [0.6]), armN=(rad(-20), rad(-8), 0), armP=(rad(-70 - 15 * gest), rad(25), 0))
    set_cam(push(t, D, C + Vector((1.75, -0.55, 1.1)), C + Vector((1.5, -0.35, 1.12))), C + Vector((0.3, 1.55, 1.3)), 26)


def S_4e(t, D, T):
    C = PROPS.CLASS
    k = ease(clamp((t - 0.35) / 0.5))   # caught: turns to us with a guilty smile
    NICO.pose(loc=(C.x + 0.0, C.y + 1.25, C.z), rotz=rad(150 - 120 * k), mouth='smile' if k > 0.5 else talk(T, 10),
              brows=0.5 * k, head=(rad(-14 + 14 * k), 0, rad(-6)),
              blink=blink_at(T % 2.2, [1.3]), armN=(rad(-8), rad(-8), 0), armP=(rad(-30 * (1 - k)), rad(10), 0))
    hy = C.z + 1.3
    set_cam(push(t, D, C + Vector((0.25, -0.75, 1.18)), C + Vector((0.2, -0.45, 1.2))), C + Vector((0.05, 1.25, 1.2)), 30)
    focus_on(NICO, 2.0)


# ===== SCENE 5 (34.77 - 45.60): Abuela Chela teaches him signs in her boat (beached panga + lantern)
def PL(x, y, z):
    return PANGA.matrix_world @ Vector((x, y, z))


PROT = 0.3      # panga rotation


SIGNS = [((-75, -25), (-75, 25)), ((-100, -10), (-55, 30)), ((-60, -35), (-95, 10)), ((-85, 5), (-85, -5)),
         ((-110, -30), (-70, 30))]


def sign_arms(T, rate=1.6, seed=0):
    i = int(T * rate + seed) % len(SIGNS)
    j = (i + 1) % len(SIGNS)
    u = ease(clamp(((T * rate + seed) % 1.0) * 2.5))
    (a1, b1), (a2, b2) = SIGNS[i], SIGNS[j]
    n = (mixv(a1, a2, u)); p = (mixv(b1, b2, u))
    return dict(armN=(rad(n[0]), rad(n[1]), 0), armP=(rad(p[0]), rad(p[1]), 0))


def boat_cast(T, chela_mouth='closed', chela_signs=False, nico_signs=False, nico_mouth='closed', nico_brows=0.6,
              chela_head=(0, 0, 0), nico_head=(rad(-6), 0, 0)):
    seated = dict(legN=(rad(-62), rad(-4), 0), legP=(rad(-62), rad(4), 0))
    ca = sign_arms(T) if chela_signs else dict(armN=(rad(-35), rad(-15), 0), armP=(rad(-35), rad(15), 0))
    CHELA.pose(loc=tuple(PL(0.0, 0.8, 0.09)), rotz=PROT, mouth=chela_mouth, brows=0.15, head=chela_head,
               blink=blink_at(T % 3.3, [1.6]), **seated, **ca)
    na = sign_arms(T - 0.35) if nico_signs else dict(armN=(rad(-30), rad(-12), 0), armP=(rad(-30), rad(12), 0))
    NICO.pose(loc=tuple(PL(0.0, -0.8, 0.14)), rotz=PROT + PI, mouth=nico_mouth, brows=nico_brows, head=nico_head,
              blink=blink_at(T % 2.5, [0.7]), **seated, **na)
    LANT.location = PL(-0.72, 0.8, 0.61)
    LANT.rotation_euler = (0, 0, PROT)


def S_5a(t, D, T):
    boat_cast(T, chela_head=(rad(6), 0, 0))
    set_cam(push(t, D, PL(3.6, -3.2, 2.6), PL(3.2, -2.8, 2.45)), PL(0.0, 0.1, 1.0), 28)
    moon_at(rad(-14), rad(22))


def S_5b(t, D, T):
    boat_cast(T, chela_mouth=talk(T, 8) if 38.1 < T < 38.9 else 'closed', chela_head=(rad(8), 0, 0),
              nico_head=(rad(-10), 0, rad(5)))
    set_cam(push(t, D, PL(-1.15, 1.7, 1.75), PL(-1.05, 1.5, 1.7)), PL(0.0, -0.8, 1.25), 30)
    moon_at(rad(15), rad(15))
    focus_on(NICO, 2.0)


def S_5c(t, D, T):
    boat_cast(T, chela_mouth=talk(T, 8), chela_head=(rad(8), 0, rad(-4) * math.sin(T)))
    set_cam(push(t, D, PL(0.5, -0.6, 1.55), PL(0.42, -0.42, 1.55)), PL(0.0, 0.8, 1.52), 32)
    moon_at(rad(-14), rad(15))
    focus_on(CHELA, 2.0)


def S_5d(t, D, T):
    boat_cast(T, chela_mouth=talk(T, 8) if T < 42.2 else 'smile', chela_head=(rad(10), 0, 0), nico_brows=1.0,
              nico_mouth='o' if 41.0 < T < 41.8 else 'closed')
    set_cam(push(t, D, PL(0.95, 0.35, 1.4), PL(0.82, 0.2, 1.38)), PL(0.0, -0.8, 1.25), 32)
    moon_at(rad(15), rad(18))


def S_5e(t, D, T):
    boat_cast(T, chela_signs=True, nico_signs=T > 43.9, chela_head=(rad(12), 0, 0), nico_head=(rad(8), 0, 0),
              nico_brows=0.3)
    set_cam(push(t, D, PL(0.8, -2.5, 2.45), PL(0.7, -2.2, 2.3)), PL(0.0, 0.7, 1.25), 28)
    moon_at(rad(-14), rad(18))


# ===== SCENE 6 (45.60 - 57.83): the walk - planks, wet footprints beside him, hands signing
NX = 0.3
GX = -0.45          # the invisible walker's footprints, on Nico's right
STRIDE = 0.85


def nico_walk6(T, y0, speed=0.55, signs=False, brows=0.8, head=(0, 0, 0)):
    y = y0 - speed * (T)
    w = walk_pose(T, 0.75, 0.4)
    kw = dict(legN=w['legN'], legP=w['legP'], body_loc=w['body_loc'], armN=w['armN'], armP=w['armP'])
    if signs:
        kw.update(sign_arms(T, 1.8))
    NICO.pose(loc=(NX, y, DZ), rotz=0.0, mouth='closed', brows=brows, head=head, blink=blink_at(T % 2.3, [0.9]), **kw)
    return y


def prints_follow(gy, start_y):
    """wet prints of the invisible walker: every stride between start_y and the walker's current y"""
    j0 = math.floor(start_y / STRIDE)
    for k, fp in enumerate(FPRINTS):
        py = (j0 - k) * STRIDE
        side = 0.13 if k % 2 else -0.13
        if py > start_y or py < gy:
            fp.location = (k * 3.0, 0, -250)
            continue
        age = clamp((py - gy) / 0.35)
        s = 0.3 + 0.7 * ease(age)
        fp.location = (GX + side, py, DZ + 0.003)
        fp.rotation_euler = (0, 0, rad(3 * side))
        fp.scale = (s, s, 1)


def S_6a(t, D, T):
    y = nico_walk6(t, 1.6, brows=0.9)
    set_cam(push(t, D, (0.75, 4.3, DZ + 0.75), (0.7, 3.9, DZ + 0.72)), (0.2, -10.0, DZ + 0.9), 30)
    moon_at(rad(14), rad(16))


def S_6b(t, D, T):
    y = nico_walk6(t, -5.0)
    set_cam(push(t, D, (1.05, y - 1.0, DZ + 0.2), (1.0, y - 0.85, DZ + 0.18)), (NX, y + 0.05, DZ + 0.16), 26,
            t=T, shake_amp=0.002)
    CAM.location.y = y - 0.9 + 0.1 * t / D
    moon_at(rad(-14), rad(18))


def S_6c(t, D, T):
    y = nico_walk6(t, -8.6, speed=0.5, brows=1.0, head=(rad(10), 0, rad(-22) * ease(clamp((T - 50.6) / 0.6))))
    prints_follow(y - 0.05, -7.6)
    set_cam(push(t, D, (-0.25, y - 3.4, DZ + 0.35), (-0.2, y - 3.0, DZ + 0.38)), (-0.05, y - 0.6, DZ + 0.4), 26)
    moon_at(rad(14), rad(20))


def S_6d(t, D, T):
    y = nico_walk6(t, -12.2, speed=0.45, signs=True, brows=1.0)
    prints_follow(y - 0.05, -9.0)
    hy = DZ + 1.0
    set_cam(push(t, D, (0.95, y - 2.6, DZ + 0.6), (0.85, y - 2.2, DZ + 0.65)), (0.0, y, hy - 0.25), 30)
    moon_at(rad(-15), rad(16))
    focus_on(NICO, 3.0)


def S_6e(t, D, T):
    y = nico_walk6(t, -15.0, speed=0.3, signs=True, brows=1.0, head=(rad(-4), 0, 0))
    prints_follow(y - 0.05, -10.0)
    hy = DZ + 1.25
    set_cam(push(t, D, (NX + 0.45, y - 1.45, hy - 0.08), (NX + 0.38, y - 1.2, hy - 0.06)), (NX, y, hy - 0.12), 34,
            t=T, shake_amp=0.002)
    moon_at(rad(15), rad(10))
    focus_on(NICO, 1.8)


def S_6f(t, D, T):
    y = nico_walk6(t, -19.6, speed=0.5, signs=True)
    prints_follow(y - 0.05, -13.0)
    # a faint green glow far ahead in the fog
    BZ.pose(loc=(-0.3, -31.0, -4.2), glow=1.2)
    BZ.light.data.energy = 60
    set_cam(push(t, D, (1.1, y + 5.2, DZ + 2.6), (1.0, y + 4.5, DZ + 2.4)), (0.0, y - 6.0, DZ + 0.3), 28)
    moon_at(rad(-13), rad(14))


# ===== SCENE 7 (cont.): the reflection talks, Nico keeps his mouth shut
GLASS_M = BZ.glass.active_material
GB = GLASS_M.node_tree.nodes['Principled BSDF']
GLASS_KEYS = ['Metallic', 'Roughness', 'Transmission Weight', 'Base Color', 'Coat Weight']
GLASS_ORIG = {}
for _k in GLASS_KEYS:
    try:
        v = GB.inputs[_k].default_value
        GLASS_ORIG[_k] = tuple(v) if hasattr(v, '__len__') else v
    except KeyError:
        pass


def mirror_glass(on):
    if on:
        vals = {'Metallic': 1.0, 'Roughness': 0.03, 'Transmission Weight': 0.0, 'Base Color': (0.42, 0.75, 0.6, 1.0),
                'Coat Weight': 0.0}
        for k, v in vals.items():
            if k in GLASS_ORIG:
                GB.inputs[k].default_value = v
    else:
        for k, v in GLASS_ORIG.items():
            GB.inputs[k].default_value = v
    for o in NICO.meshes():
        o.visible_glossy = not on
        o.visible_shadow = not on
    for o in [BZ.glow] + list(BZ.glow.children_recursive):
        o.hide_render = on
    BZ.light.visible_glossy = not on


def S_7c(t, D, T):
    nico7(T)
    NICOR.pose(loc=(N7[0], N7[1], DZ), rotz=rad(180), mouth=talk(T, 9) if 61.4 < T < 63.5 else 'smile', brows=-0.3,
               head=(rad(-20), 0, 0), body=(0, 0, 0), blink=0.0,
               armN=(rad(-30), rad(-22), 0), armP=(rad(-30), rad(22), 0))
    buzo7(1.0, T, rad(20))
    upd()
    gm = BZ.glass.matrix_world
    g = gm.translation.copy()
    n = (gm.to_3x3() @ Vector((0, 0, 1))).normalized()
    if n.dot(Vector((0, -1, 0))) < 0:
        n = -n
    h = NICO.head.matrix_world @ Vector((0, -0.17, 0.3))      # Nico's face
    fr = h - 2 * (h - g).dot(n) * n                           # his mirror image
    dirc = (g - fr).normalized()
    c0 = g + dirc * 0.8
    set_cam(push(t, D, c0, g + dirc * 0.62), g, 32)
    CAM.data.dof.focus_distance = (CAM.location - g).length + (g - h).length
    CAM.data.dof.aperture_fstop = 2.8


def S_7d(t, D, T):
    m = 'closed'
    nico7(T, mouth=m, brows=1.0, head=(rad(-20), 0, rad(3) * math.sin(T * 7)),
          arms=dict(armN=(rad(-70), rad(-38), 0), armP=(rad(-70), rad(38), 0)))
    buzo7(1.0, T, rad(20))
    BZ.light.data.energy = 18
    BZ.glow.scale = (0.45, 0.45, 0.45)
    upd()
    h = NICO.head.matrix_world @ Vector((0, 0, 0.3))
    set_cam(push(t, D, h + Vector((-0.55, 0.85, 0.05)), h + Vector((-0.45, 0.7, 0.04))), h, 36, t=T, shake_amp=0.006)
    moon_at(rad(15), rad(8))
    focus_on(NICO, 1.6)


# ===== SCENE 8 (66.19 - 76.24): the bell; a voice behind him - his own
BY = SETS.BELL_Y
N8 = (0.38, BY + 0.62)


def nico8(T, reach=0.0, mouth='closed', brows=0.8, head=(rad(-14), 0, 0), blink=None, walk_y=0.0, tr=0.0):
    w = walk_pose(T, 0.75, 0.35) if walk_y else {}
    kw = dict(armN=(rad(-8 - 90 * reach), rad(-6 * reach), 0), armP=(rad(-8), rad(8), 0))
    if walk_y:
        kw.update(legN=w['legN'], legP=w['legP'], body_loc=w['body_loc'])
    NICO.pose(loc=(N8[0], N8[1] + walk_y, DZ), rotz=0.0, mouth=mouth, brows=brows, head=head,
              blink=blink_at(T % 2.4, [1.0]) if blink is None else blink, body=(0, tr * math.sin(T * 40), 0), **kw)


def double8(T, mouth='closed', y_off=3.4):
    NICOR.pose(loc=(N8[0] - 0.15, N8[1] + y_off, DZ), rotz=0.0, mouth=mouth, brows=-0.2, head=(rad(-6), 0, 0),
               blink=0.0, armN=(rad(-4), rad(-6), 0), armP=(rad(-4), rad(6), 0))
    upd()
    DBL_LIGHT.location = NICOR.head.matrix_world @ Vector((0, 0.9, 0.6))
    DBL_LIGHT.data.energy = 25.0


def S_8a(t, D, T):
    walk = max(0.0, 0.7 * (1 - t / 1.0))
    reach = ease(clamp((t - 0.9) / 1.2))
    nico8(T, reach=reach, walk_y=walk, head=(rad(-14 * reach), 0, 0))
    set_cam(push(t, D, (-2.4, BY + 2.6, DZ + 1.0), (-2.1, BY + 2.3, DZ + 1.05)), (0.2, BY + 0.3, DZ + 1.35), 26)
    moon_at(rad(-14), rad(16))


def S_8b(t, D, T):
    reach = 1.0 + 0.03 * ease(t / D)
    nico8(T, reach=reach, head=(rad(-14), 0, 0))
    PIER['bell'].rotation_euler = (0.015 * math.sin(T * 1.7), 0, 0)
    upd()
    hnd = NICO.hand('N')
    set_cam(push(t, D, hnd + Vector((-0.7, 0.05, 0.12)), hnd + Vector((-0.58, 0.02, 0.1))), hnd + Vector((0.03, -0.09, 0.1)), 34)
    moon_at(rad(15), rad(18))
    CAM.data.dof.focus_distance = (CAM.location - hnd).length
    CAM.data.dof.aperture_fstop = 2.0


def S_8c(t, D, T):
    nico8(T, reach=0.85, brows=1.0, blink=0.0, head=(rad(-6), 0, 0), tr=0.01)
    double8(T, mouth=talk(T, 8) if 70.7 < T < 72.5 else 'closed')
    upd()
    h = NICO.head.matrix_world @ Vector((0, 0, 0.3))
    set_cam(push(t, D, (-0.3, BY - 1.0, DZ + 1.0), (-0.25, BY - 0.85, DZ + 1.02)), (0.3, BY + 2.0, DZ + 1.12), 30)
    focus_on(NICO, 4.0)
    moon_at(rad(15), rad(18))


def S_8d(t, D, T):
    nico8(T, reach=0.6, brows=1.0, blink=0.0, head=(rad(-4), 0, 0), tr=0.012)
    upd()
    h = NICO.head.matrix_world @ Vector((0, 0, 0.28))
    set_cam(push(t, D, h + Vector((0.18, -0.78, 0.0)), h + Vector((0.14, -0.6, 0.0))), h, 40, t=T,
            shake_amp=0.004 if T > 73.3 else 0.0)
    focus_on(NICO, 2.0)
    moon_at(rad(15), rad(18))


def S_8e(t, D, T):
    nico8(T, reach=0.3, brows=1.0, blink=0.0, head=(rad(-4), 0, rad(-25) * ease(clamp(t / 0.8))))
    double8(T, mouth='smile', y_off=2.4 - 0.2 * t / D)
    upd()
    d = NICOR.head.matrix_world.translation
    set_cam(push(t, D, (0.95, BY + 0.1, DZ + 1.3), (0.92, BY + 0.35, DZ + 1.28)), d + Vector((0, 0, -0.2)), 36)
    CAM.data.dof.focus_distance = (CAM.location - d).length
    CAM.data.dof.aperture_fstop = 3.0
    moon_at(rad(-14), rad(14))


# ===== SCENE 9 (76.24 - 86.87): what do I do? buoy A / buoy B, comment
BUOY_POS = {'A': (3.4, BY - 1.6), 'B': (-3.4, BY - 1.6)}


def buoys(T):
    for k, (o, (x, y)) in enumerate(((BUOY_A, BUOY_POS['A']), (BUOY_B, BUOY_POS['B']))):
        o.location = (x, y, -0.12 + 0.05 * math.sin(T * 1.4 + k * 2))
        o.rotation_euler = (0.05 * math.sin(T * 1.1 + k), 0.04 * math.sin(T * 0.9 + 1 + k), PI + (-0.25 if k == 0 else 0.25))


def S_9a(t, D, T):
    buoys(T)
    k = ease(clamp((t - 0.15) / 0.6))
    nico8(T, reach=0.0, brows=1.0, head=(rad(-4), 0, rad(-110) * k), mouth='closed')
    NICO.root.rotation_euler.z = rad(-40) * k
    set_cam(push(t, D, (0.95, BY + 2.5, DZ + 1.05), (0.85, BY + 2.1, DZ + 1.08)), (N8[0], N8[1], DZ + 1.15), 34)
    moon_at(rad(14), rad(18))
    focus_on(NICO, 2.4)


def S_9b(t, D, T):
    buoys(T)
    nico8(T, reach=0.0, brows=0.9, head=(rad(10), 0, rad(-30)))
    x, y = BUOY_POS['A']
    set_cam(push(t, D, (x - 2.2, y + 3.0, 3.1), (x - 1.9, y + 2.6, 2.9)), (x, y, 0.9), 32)
    moon_at(rad(-14), rad(16))


def S_9c(t, D, T):
    buoys(T)
    nico8(T, reach=0.0, brows=0.9, head=(rad(10), 0, rad(30)))
    x, y = BUOY_POS['B']
    set_cam(push(t, D, (x + 2.2, y + 3.0, 3.1), (x + 1.9, y + 2.6, 2.9)), (x, y, 0.9), 32)
    moon_at(rad(14), rad(16))


def S_9d(t, D, T):
    buoys(T)
    nico8(T, reach=0.0, brows=0.9, head=(rad(-6), 0, rad(15) * math.sin(T * 1.5)))
    set_cam(push(t, D, (0.3, BY + 6.0, DZ + 3.2), (0.3, BY + 7.2, DZ + 3.6)), (0.0, BY - 0.8, DZ + 0.9), 24)
    moon_at(rad(0), rad(19))


def S_9e(t, D, T):
    buoys(T)
    k = ease(clamp((t - 0.2) / 0.6))
    nico8(T, reach=0.0, brows=0.6, head=(rad(-8), 0, 0), mouth='closed')
    NICO.root.rotation_euler.z = rad(180) * k
    upd()
    h = NICO.head.matrix_world @ Vector((0, 0, 0.28))
    c = Vector((N8[0] + 0.1, N8[1] + 1.35, DZ + 1.12))
    set_cam(push(t, D, c, c + Vector((0, -0.25, 0))), (N8[0], N8[1], DZ + 1.05), 32)
    focus_on(NICO, 2.4)
    moon_at(rad(14), rad(14))


def setup_8(on):
    for o in NICOR.meshes():
        o.visible_camera = on
        o.visible_shadow = on
        o.visible_diffuse = on


SETUP = {'7c': mirror_glass, '8c': setup_8, '8e': setup_8}


# ---------------------------------------------------------------- shot table
TL = json.load(open(os.path.join(HERE, 'timeline.json')))
SHOTS = [
    # sid, t0, t1, fn, memory-grade
    ('1a', 0.00, 2.20, S_1a, False), ('1b', 2.20, 4.30, S_1b, False), ('1c', 4.30, 6.50, S_1c, False),
    ('1d', 6.50, 9.07, S_1d, False),
    ('2a', 9.07, 10.60, S_2a, True), ('2b', 10.60, 12.40, S_2b, True), ('2c', 12.40, 14.60, S_2c, True),
    ('2d', 14.60, 16.30, S_2d, True), ('2e', 16.30, 17.84, S_2e, True),
    ('3a', 17.84, 19.70, S_3a, True), ('3b', 19.70, 21.55, S_3b, True), ('3c', 21.55, 23.40, S_3c, True),
    ('3d', 23.40, 25.41, S_3d, True),
    ('4a', 25.41, 27.60, S_4a, False), ('4b', 27.60, 29.50, S_4b, False), ('4c', 29.50, 30.95, S_4c, False),
    ('4d', 30.95, 32.85, S_4d, False), ('4e', 32.85, 34.77, S_4e, False),
    ('5a', 34.77, 36.95, S_5a, False), ('5b', 36.95, 38.95, S_5b, False), ('5c', 38.95, 40.95, S_5c, False),
    ('5d', 40.95, 43.00, S_5d, False), ('5e', 43.00, 45.60, S_5e, False),
    ('6a', 45.60, 47.40, S_6a, False), ('6b', 47.40, 49.30, S_6b, False), ('6c', 49.30, 51.60, S_6c, False),
    ('6d', 51.60, 53.60, S_6d, False), ('6e', 53.60, 55.70, S_6e, False), ('6f', 55.70, 57.83, S_6f, False),
    ('7a', 57.83, 59.90, S_7a, False), ('7b', 59.90, 61.60, S_7b, False), ('7c', 61.60, 63.80, S_7c, False),
    ('7d', 63.80, 66.19, S_7d, False),
    ('8a', 66.19, 68.40, S_8a, False), ('8b', 68.40, 70.60, S_8b, False), ('8c', 70.60, 72.95, S_8c, False),
    ('8d', 72.95, 74.70, S_8d, False), ('8e', 74.70, 76.24, S_8e, False),
    ('9a', 76.24, 78.10, S_9a, False), ('9b', 78.10, 80.35, S_9b, False), ('9c', 80.35, 82.75, S_9c, False),
    ('9d', 82.75, 84.85, S_9d, False), ('9e', 84.85, 86.87, S_9e, False),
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
if arg('--exec', False):
    exec(open(arg('--exec')).read())
    sys.exit(0)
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
    if sid in SETUP:
        SETUP[sid](True)
    if CHECK:
        for f in range(f0, f1, 3):
            reset_all(); TOWN.boat_pose(BOAT, f / FPS, BOAT_PATH); fn((f - f0) / FPS, D, f / FPS); upd(); frame_report(sid, f)
        print('CHECKED', sid, flush=True)
        if sid in SETUP:
            SETUP[sid](False)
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
        SC.frame_step = STEP
        SC.render.filepath = os.path.join(OUT, 'f_')
        bpy.ops.render.render(animation=True)
        print('SHOT', sid, 'done', flush=True)
    if sid in SETUP:
        SETUP[sid](False)
json.dump(meta, open(os.path.join(HERE, 'shots.json'), 'w'))
