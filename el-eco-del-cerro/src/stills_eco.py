# 5 approval stills for "El eco del cerro" (exec'd by scene_eco.py)
import os
from mathutils import Vector

SEL = (arg('--stills') or 'all')
SEL = None if SEL in (True, 'all') else SEL.split(',')
os.makedirs(OUT, exist_ok=True)


def V(*a):
    return Vector(a)


def still_hook():
    """1. gancho: Nico on the summit shouting into the evening, the town and plaza below"""
    sky('sunset', sun_yaw=-70)
    x, y = SUMMIT
    z = SUMMIT_Z
    NICO.pose((x, y, z), rotz=math.radians(25), head=(math.radians(14), 0, 0), mouth='open', brows=-0.2, **shout_arms())
    place(LAMINA, (x + 0.75, y + 0.25, z + 0.5), (0, math.radians(14), math.radians(25)))
    set_cam((x + 1.5, y - 2.2, z + 0.45), (x + 0.1, y, z + 0.95), lens=24)


def still_plaza():
    """2. the plaza by day: mosaic, houses, bunting, neighbours; Nico laughing in the middle"""
    sky('day', sun_yaw=-35)
    NICO.pose((0, -1.0, 0.08), rotz=math.radians(-10), mouth='laugh', brows=0.3, armN=arm(30, -20), armP=arm(120, 10),
              look=(0, 0.3))
    MARU.pose((-2.0, 0.6, 0.08), rotz=math.radians(-35), mouth='smile', armP=arm(40, 10))
    CARTERO.pose((2.6, 1.2, 0.08), rotz=math.radians(30), mouth='smile', armN=arm(20))
    for k, v in enumerate(VILL[:4]):
        a = math.radians(40 + 70 * k)
        v.pose((7 * math.cos(a), 6 * math.sin(a) + 1, 0.08), rotz=a + math.pi / 2, mouth='smile')
    set_cam((0.8, -5.2, 1.0), (0, 2, 2.0), lens=22)


def still_cave():
    """3. Abuela Chela at the mouth of the cave, hand at her mouth, the notebook under her arm"""
    sky('day', sun_yaw=-25)
    x, y = CAVE_XY
    z = CAVE_Z - 0.35
    CHELA.pose((x - 0.4, y + 0.6, z), rotz=math.radians(10), mouth='o', brows=0.2,
               armP=arm(150, 30), armN=arm(10, -8), head=(math.radians(6), 0, 0))
    place(LIBRETA, (x - 0.4 - 0.42, y + 0.55, z + 0.95), (0, 0, math.radians(10)))
    set_cam((x + 1.6, y - 5.0, z + 1.1), (x - 0.3, y + 0.6, z + 1.2), lens=32, fstop=4.0)


def still_fog():
    """4. Don Beto making the fog with the tamal pot in front of his house"""
    sky('day', sun_yaw=-50)
    hx, hy = -9.0, -6.0
    DBETO.pose((hx, hy, 0.08), rotz=math.radians(-30), mouth='laugh', brows=0.2, armN=arm(60, -10), armP=arm(60, 10))
    place(OLLA, (hx + 1.2, hy - 0.7, 0.08))
    for k, s in enumerate(STEAM):
        s.scale = (1 + 0.5 * k, 1 + 0.5 * k, 0.8 + 0.3 * k)
        s.location = (0.2 * math.sin(k), 0.15 * k, 1.1 + 0.55 * k)
    set_cam((hx + 3.6, hy - 5.6, 1.9), (hx + 0.5, hy - 0.4, 1.6), lens=26)


def still_night():
    """5. Nico and the abuela (red scarf) on the summit under the swirling night sky"""
    sky('night', sun_yaw=150)
    x, y = SUMMIT
    z = SUMMIT_Z
    CHELA.scarf.scale = (1, 1, 1)
    CHELA.pose((x - 0.5, y, z), rotz=math.radians(-15), head=(math.radians(18), 0, 0), mouth='o', brows=0.7,
               armN=arm(118, 26), armP=arm(118, -26))
    NICO.pose((x + 0.6, y + 0.1, z), rotz=math.radians(10), head=(math.radians(10), 0, math.radians(-30)), mouth='closed',
              brows=0.8, armN=arm(15, -10), armP=arm(40, 20), look=(-0.6, 0.2))
    set_cam((x + 0.8, y - 4.6, z + 0.4), (x, y, z + 2.0), lens=20)


ALL = [('1_gancho', still_hook), ('2_plaza', still_plaza), ('3_cueva', still_cave), ('4_niebla', still_fog),
       ('5_noche', still_night)]
for name, fn in ALL:
    if SEL and not any(name.startswith(s) for s in SEL):
        continue
    for c in CHARS:
        c.hide()
    hidep(LAMINA); hidep(LIBRETA); hidep(OLLA)
    CHELA.scarf.scale = (0.001, 0.001, 0.001)
    fn()
    upd()
    SC.render.filepath = os.path.join(OUT, name + '.png')
    bpy.ops.render.render(write_still=True)
    print('STILL', name)
