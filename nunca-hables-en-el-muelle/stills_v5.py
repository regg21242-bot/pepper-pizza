# exec'd by scene.py (--exec stills_v5.py [--only 1,3]): the 5 approval stills of the redo.
import os
OUTD = os.path.join(HERE, 'aprobacion_v5')
os.makedirs(OUTD, exist_ok=True)
ONLY = arg('--only', None)
ONLY = ONLY.split(',') if ONLY else None


def nico_flash(on):
    NICO.flashlight.data.energy = 60.0 if on else 0.0


def still_1():
    """Nico (new design) from the front, golden afternoon on the pier, town behind"""
    ENV.set_env('afternoon')
    ny = -6.0
    NICO.pose(loc=(0.1, ny, DZ), rotz=rad(-12), mouth='laugh', brows=-0.25, look=(0.1, 0.05),
              head=(rad(-6), 0, rad(8)), armN=(rad(-18), rad(-14), 0), armP=(rad(-55), rad(12), 0),
              legN=(rad(6), 0, 0), legP=(rad(-8), 0, 0))
    nico_flash(False)
    BOAT.location = (-6.5, -2.0, -0.73)
    set_cam((0.65, ny - 3.1, DZ + 0.95), (0.05, ny, DZ + 0.72), 40)
    focus_on(NICO, 3.2)


def still_2():
    """the town in the afternoon, wide, from the pier"""
    ENV.set_env('afternoon')
    NICO.pose(loc=(0.4, -3.0, DZ), rotz=rad(180), mouth='closed', **walk_pose(0.3, 0.8, 0.45))
    BOAT.location = (-9.0, -4.0, -0.73)
    set_cam((1.6, -15.0, DZ + 3.2), (1.0, 12.0, 3.5), 26)
    CAM.data.dof.aperture_fstop = 64.0


def still_3():
    """Beto's memory (graded to sepia afterwards)"""
    ENV.set_env('memory')
    y = BETO_Y
    BETO.pose(loc=(0.1, y, DZ), rotz=rad(-10), mouth='fear', brows=1.0, look=(0.0, -0.4), head=(rad(12), 0, 0),
              **hug_arms())
    set_cam((0.9, y - 3.0, DZ + 1.0), (0.1, y, DZ + 0.8), 36)
    focus_on(BETO, 3.0)


def still_4():
    """abuela Chela in the boat, golden afternoon, teaching signs to Nico"""
    ENV.set_env('afternoon')
    boat_cast(40.0, chela_mouth='smile', chela_signs=True, chela_head=(rad(8), 0, 0), nico_head=(rad(-8), 0, rad(6)))
    CHELA.pose(loc=tuple(PL(0.0, 0.8, 0.09)), rotz=PROT, mouth='smile', brows=0.1, head=(rad(6), 0, rad(-6)),
               look=(0.3, -0.1), legN=(rad(-62), rad(-4), 0), legP=(rad(-62), rad(4), 0),
               armN=(rad(-70), rad(-30), 0), armP=(rad(-100), rad(20), 0))
    set_cam(PL(1.75, -1.9, 1.95), PL(0.0, 0.7, 1.05), 30)
    focus_on(CHELA, 4.0)


def still_5():
    """Nico with the Buzo at night: flashlight on, the diver rising behind him over the railing"""
    ENV.set_env('night')
    ny = -18.0
    NICO.pose(loc=(0.3, ny, DZ), rotz=rad(-25), mouth='fear', brows=1.0, look=(-0.4, 0.1), head=(rad(-4), 0, rad(-14)),
              armN=(rad(-25), rad(-20), 0), armP=(rad(-70), rad(10), 0), legN=(rad(10), 0, 0), legP=(rad(-14), 0, 0),
              body=(0, rad(-4), 0))
    nico_flash(True)
    BZ.pose(loc=(2.6, ny + 1.6, 0.75), rotz=rad(-35), helmet=(rad(-12), rad(10), 0), bend=rad(10),
            armN=(rad(70), rad(40)), armP=(rad(35), rad(30)), glow=1.4)
    BZ.update_drops(1.0)
    set_cam((-0.7, ny - 3.5, DZ + 0.9), (1.2, ny + 0.9, DZ + 1.5), 30)
    moon_at(rad(-11), rad(17))
    focus_on(NICO, 3.5)


STILLS_V5 = [('1_nico_frente', still_1), ('2_pueblo_tarde', still_2), ('3_recuerdo_beto', still_3),
             ('4_abuela_lancha', still_4), ('5_nico_buzo_noche', still_5)]
for i, (nm, fn) in enumerate(STILLS_V5):
    if ONLY and str(i + 1) not in ONLY:
        continue
    reset_all()
    SC.frame_set(1)
    fn()
    upd()
    SC.render.filepath = os.path.join(OUTD, nm + '.png')
    bpy.ops.render.render(write_still=True)
    print('STILL', nm, flush=True)
