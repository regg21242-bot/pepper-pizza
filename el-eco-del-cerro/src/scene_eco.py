# "El eco del cerro" - scene builder (Blender / bpy, Cycles).
# Usage: python3 scene_eco.py [--res 720] [--samples 64] [--exec FILE] [--out DIR]
import os, sys, math, random
import bpy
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
SAMPLES = int(arg('--samples', 64))
OUT = arg('--out', os.path.join(HERE, 'out'))
FPS = 30

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
from lib.common import *            # noqa
from lib import eco_sets as ES
from lib import eco_chars as EC

# ---------------------------------------------------------------- render settings
SC.render.engine = 'CYCLES'
SC.cycles.device = 'CPU'
SC.cycles.samples = SAMPLES
SC.cycles.use_adaptive_sampling = True
SC.cycles.adaptive_threshold = float(arg('--thr', 0.05))
SC.cycles.use_denoising = True
try:
    SC.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception:
    pass
SC.cycles.max_bounces = 4
SC.cycles.diffuse_bounces = 2
SC.cycles.glossy_bounces = 2
SC.cycles.transmission_bounces = 2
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
SC.render.use_persistent_data = True
if arg('--threads'):
    SC.render.threads_mode = 'FIXED'
    SC.render.threads = int(arg('--threads'))

camd = bpy.data.cameras.new('cam')
camd.clip_start = 0.05
camd.clip_end = 1500
CAM = bpy.data.objects.new('cam', camd)
link(CAM)
SC.camera = CAM


def upd():
    bpy.context.view_layer.update()


def set_cam(loc, target, lens=35, roll=0.0, fstop=None, focus=None):
    loc = Vector(loc)
    if 'HILL' in globals():
        loc.z = max(loc.z, hill_z(loc.x, loc.y) + 0.35)
    CAM.location = loc
    d = Vector(target) - loc
    CAM.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if roll:
        CAM.rotation_euler.rotate_axis('Z', roll)
    CAM.data.lens = lens
    CAM.data.dof.use_dof = fstop is not None
    if fstop is not None:
        CAM.data.dof.aperture_fstop = fstop
        CAM.data.dof.focus_distance = focus if focus else d.length


# ---------------------------------------------------------------- world
SKY = ES.build_sky()
ES.set_sky(SKY, 'day')
MOON, HALO = ES.moon((-70, 230, 95), 9.0)
GROUND = ES.ground(260)
PLAZA = ES.plaza(11.0)
HILL = ES.hill((0, 62, 0), 36, 26, 28)
upd()


def hill_z(x, y):
    """surface height of the hill (or ground) at x,y"""
    ok, loc, n, i = HILL.ray_cast(Vector((x, y, 200)), Vector((0, 0, -1)))
    return max(0.0, loc.z) if ok else 0.0


# houses ring around the plaza, leaving the north side (towards the hill) open
HOUSES = []
k = 0
for ang in range(200, 520, 23):
    a = math.radians(ang)
    if 60 < (ang % 360) < 120:
        continue
    r = 17.5
    x, y = r * math.cos(a), r * math.sin(a)
    rot = math.atan2(-y, -x) - math.pi / 2 + math.pi
    HOUSES.append(ES.house('house%d' % k, (x, y, 0), math.atan2(y, x) + math.pi / 2, w=4.6, d=4.0, h=3.3,
                           col=ES.HOUSE_COLS[k % len(ES.HOUSE_COLS)], seed=k, floors=1 + (k % 3 == 1)))
    k += 1
BUNT = []
for j, (a0, a1) in enumerate([(200, 340), (230, 20), (260, 50), (180, 300), (310, 150)]):
    p0 = Vector((15.5 * math.cos(math.radians(a0)), 15.5 * math.sin(math.radians(a0)), 4.4))
    p1 = Vector((15.5 * math.cos(math.radians(a1)), 15.5 * math.sin(math.radians(a1)), 4.4))
    BUNT += ES.bunting('bunt%d' % j, p0, p1, sag=1.4, n=22, seed=j)

# the cave on the hill's south face, and a stone path from the plaza up to it
CAVE_XY = (0.0, 36.0)
CAVE_Z = hill_z(*CAVE_XY)
CAVE, CAVE_LAMP = ES.cave_mouth('cave', (CAVE_XY[0], CAVE_XY[1], CAVE_Z - 0.4), 0.0)
# carve the tunnel and a little landing out of the hill so the arch stands free
_cut = box('cave_cut', (5.2, 9.0, 4.6), (CAVE_XY[0], CAVE_XY[1] + 0.5, CAVE_Z - 0.4 + 2.25), (0, 0, 0), None, 0.0)
_cut.hide_render = True; _cut.display_type = 'WIRE'
_bo = HILL.modifiers.new('cave', 'BOOLEAN'); _bo.object = _cut; _bo.operation = 'DIFFERENCE'; _bo.solver = 'EXACT'
_landing = box('cave_landing', (5.4, 4.5, 0.3), (CAVE_XY[0], CAVE_XY[1] - 2.2, CAVE_Z - 0.55), (0.62, 0.52, 0.4), None, 0.05,
               rough=0.95)
PATH = []
for k in range(40):
    u = k / 39
    x = 3.5 * math.sin(u * 5.0)
    y = 12.0 + u * (CAVE_XY[1] - 2.5 - 12.0)
    PATH.append((x, y, hill_z(x, y) + 0.04))
ES.path_stones('pst', PATH)
random.seed(5)
for k in range(14):
    a = random.uniform(0, 2 * math.pi)
    rr = random.uniform(0.45, 0.85)
    x, y = 36 * 1.4 * rr * math.cos(a) * 0.7, 62 + 26 * 1.4 * rr * math.sin(a) * 0.7
    if abs(x) < 6 and y < 40:
        continue
    ES.cardon('cardon%d' % k, (x, y, hill_z(x, y) - 0.2), h=random.uniform(3.5, 6.5), arms=random.randint(1, 3), seed=k)
for k, (x, y) in enumerate([(-24, 8), (25, 2), (-20, -24), (23, -22), (-30, 30), (30, 28)]):
    ES.cardon('cardonP%d' % k, (x, y, 0), h=5.5, arms=2, seed=40 + k)
# a ledge on the summit where the thunder is made
SUMMIT = (6.0, 50.0)
SUMMIT_Z = hill_z(*SUMMIT)
BEDROOM, BED_LAMP = ES.bedroom((80, -60, 0))

# ---------------------------------------------------------------- cast
NICO = EC.build_nico()
CHELA = EC.build_chela(scarf=False)
DBETO = EC.build_don_beto()
MARU = EC.build_maru()
CARTERO = EC.build_cartero()
VILL = [EC.build_villager('v%d_' % k, 100 + k) for k in range(6)]
LAMINA = EC.lamina()
LIBRETA = EC.notebook()
OLLA, STEAM = EC.olla()
CHARS = [NICO, CHELA, DBETO, MARU, CARTERO] + VILL
for c in CHARS:
    c.hide()


def place(obj, loc, rot=(0, 0, 0), s=1.0):
    obj.location = loc
    obj.rotation_euler = rot
    obj.scale = (s, s, s)


def hidep(obj):
    obj.location = (0, 0, -300)


hidep(LAMINA); hidep(LIBRETA); hidep(OLLA)


def arm(fwd, side=0.0, roll=0.0):
    return (math.radians(-fwd), math.radians(side), math.radians(roll))


def shout_arms():
    """both hands cupped at the mouth"""
    return dict(armN=arm(132, 33, 0), armP=arm(132, -33, 0))


# soft fill light that rides with the camera so faces always read (the reference look is bright and clear)
_fd = bpy.data.lights.new('fill', 'AREA'); _fd.size = 3.0; _fd.energy = 60.0; _fd.color = (1.0, 0.95, 0.9)
FILL = bpy.data.objects.new('fill', _fd); link(FILL, CAM); FILL.location = (0.6, 0.8, 0.0)
FILL.visible_camera = False
FILL_E = {'day': 40.0, 'sunset': 90.0, 'night': 55.0, 'dawn': 60.0}
FILL_C = {'day': (1, 0.96, 0.9), 'sunset': (1, 0.8, 0.65), 'night': (0.6, 0.7, 1.0), 'dawn': (1, 0.85, 0.8)}


def sky(name, sun_yaw=-40.0):
    ES.set_sky(SKY, name, sun_yaw)
    FILL.data.energy = FILL_E[name]
    FILL.data.color = FILL_C[name]
    MOON.hide_render = HALO.hide_render = name != 'night'



if arg('--exec'):
    exec(open(os.path.join(HERE, arg('--exec'))).read())
