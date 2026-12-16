# exec'd by scene.py:  python3 scene.py --res 1080 --samples 128 --exec v5/shots_v5.py --shots h1,h2 [--mode render|still|check]
# The v5 cut: 54 shots of ~1.0-1.5 s, five lighting looks, camera and characters always moving.
import json as _json
V5 = os.path.join(HERE, 'v5')
MOUTH = _json.load(open(os.path.join(V5, 'mouth_v5.json')))['env']
MODE = arg('--mode', 'render')
OUT5 = arg('--out', os.path.join(V5, 'frames'))

SC.render.use_motion_blur = True
SC.render.use_overwrite = False        # resumable: frames already on disk are skipped
SC.render.use_placeholder = True
SC.render.motion_blur_shutter = 0.4
SC.cycles.adaptive_threshold = 0.05
if os.environ.get('FASTER'):
    SC.cycles.adaptive_threshold = float(os.environ['FASTER'])
    SC.cycles.transmission_bounces = 2
    SC.cycles.transparent_max_bounces = 4
    SC.cycles.max_bounces = 3
if os.environ.get('THREADS'):
    SC.render.threads_mode = 'FIXED'
    SC.render.threads = int(os.environ['THREADS'])
if os.environ.get('NOMB'):
    SC.render.use_motion_blur = False

BUOY_POS['A'] = (2.15, BY - 1.5)
BUOY_POS['B'] = (-2.15, BY - 1.5)


# ---------------------------------------------------------------- motion helpers
def mouth_at(T, lo=0.12):
    f = int(T * FPS)
    e = MOUTH[f] if 0 <= f < len(MOUTH) else 0.0
    if e < lo:
        return 'closed'
    return 'open' if (e > 0.55 and f % 3 != 0) else 'o'


def ao(u):
    """anticipation + overshoot: small wind-up backwards, then a fast move that overshoots and settles"""
    u = clamp(u)
    if u < 0.18:
        return -0.12 * math.sin(PI * u / 0.18)
    return back_out((u - 0.18) / 0.82, 1.9)


def fast(u):
    """fast-in, soft settle (camera push)"""
    u = clamp(u)
    # keep a little speed at the end so the camera never stops dead (no near-duplicate frames)
    return 0.8 * (1 - (1 - u) ** 3) + 0.2 * u


def cam5(t, D, a, b, tgt_a, tgt_b=None, lens=30, lens_b=None, whip=0.0, whip_dur=0.24, roll=0.0, shk=0.0, T=0.0):
    """camera from a->b with a fast push; optional whip (yaw offset in deg that snaps to 0 with overshoot)"""
    u = fast(t / D)
    loc = mixv(a, b, u)
    tgt = mixv(tgt_a, tgt_b if tgt_b is not None else tgt_a, u)
    ln = lens + ((lens_b if lens_b is not None else lens) - lens) * u
    set_cam(loc, tgt, ln, roll=roll, shake_amp=shk, t=T)
    if whip:
        w = clamp(t / whip_dur)
        off = rad(whip) * (1 - back_out(w, 2.2)) if w < 1 else 0.0
        CAM.rotation_euler.rotate_axis('Y', off)


def headc(ch):
    upd()
    return ch.head.matrix_world @ Vector((0, 0, ch.D['head_h'] * 0.5))


def cu(t, D, ch, dist=1.5, side=0.35, up=0.02, lens=40, push=1.3, whip=0.0, T=0.0, shk=0.0, fstop=2.2, turn=0.0):
    """close-up on a character's face, from the direction it is facing (+side to its left), pushing in"""
    hc = headc(ch)
    m = ch.head.matrix_world.to_3x3().normalized()
    fwd = (m @ Vector((0, -1, 0)))
    fwd.z = 0
    fwd = fwd.normalized()
    rgt = Vector((-fwd.y, fwd.x, 0))
    if turn:
        fwd = (fwd * math.cos(turn) + rgt * math.sin(turn)).normalized()
        rgt = Vector((-fwd.y, fwd.x, 0))
    a = hc + fwd * dist * push + rgt * side * push + Vector((0, 0, up))
    b = hc + fwd * dist + rgt * side + Vector((0, 0, up))
    cam5(t, D, a, b, hc, lens=lens, whip=whip, T=T, shk=shk)
    CAM.data.dof.focus_distance = (CAM.location - hc).length
    CAM.data.dof.aperture_fstop = fstop


def breathe(T, k=1.0):
    return 1.0 + 0.018 * k * math.sin(T * 2 * PI * 0.45)


def run_pose(T, speed=1.0, amp=0.85):
    ph = T * 2 * PI * 1.7 * speed
    s = math.sin(ph)
    return dict(legN=(amp * s, 0, 0), legP=(-amp * s, 0, 0), armN=(-amp * 0.9 * s - 0.3, rad(6), 0),
                armP=(amp * 0.9 * s - 0.3, rad(-6), 0), body_loc=(0, 0, 0.07 * abs(math.cos(ph))),
                body=(rad(12), 0, 0.04 * s))


def blinkT(T, period=2.6, off=0.0):
    return blink_at((T + off) % period, [period * 0.55])


def flash(on=True):
    NICO.flashlight.data.energy = 70.0 if on else 0.0


def boat_bob(T):
    TOWN.boat_pose(BOAT, T, BOAT_PATH)


def bz_drops(T):
    upd()
    BZ.update_drops(T)


# ================================================================ SCENE 1 - HOOK (night)
HY0 = -18.0


def nico_run(T, t, y0=HY0, v=2.6):
    y = y0 - v * t
    NICO.pose(loc=(0.15 + 0.05 * math.sin(T * 5), y, DZ), rotz=0.0, mouth='closed', brows=1.0, look=(0, 0.1),
              blink=blinkT(T, 2.0), squash=1.0, **run_pose(T))
    flash(True)
    return y


def S_h1(t, D, T):
    y = nico_run(T, t)
    cam5(t, D, (0.55, y - 3.2, DZ + 0.45), (0.45, y - 2.3, DZ + 0.55), (0.1, y, DZ + 0.75), lens=24, whip=28, T=T, shk=0.01)
    CAM.location.y = y - 3.2 + 0.9 * fast(t / D)
    moon_at(rad(-10), rad(22))


def S_h2(t, D, T):
    y = nico_run(T, t + 1.0)
    k = ao(t / 0.75)
    BZ.pose(loc=(2.75, y + 3.4, -2.6 + 2.9 * k), rotz=rad(-30), helmet=(rad(-14), rad(16) - rad(10) * k, 0),
            armN=(rad(60) * k, rad(50) * k), armP=(rad(20), rad(30)), glow=1.6, t=T)
    BZ.light.data.energy = 140
    bz_drops(T)
    cam5(t, D, (5.2, y + 0.2, 0.35), (4.6, y + 0.9, 0.55), (2.6, y + 3.4, 1.1), (2.6, y + 3.4, 1.7), lens=26, lens_b=30,
         T=T, shk=0.012)
    moon_at(rad(12), rad(18))


def S_h3(t, D, T):
    y = HY0 - 2.6 * 2.0 - 1.3 * t
    k = ao((t - 0.12) / 0.5)
    w = run_pose(T, 0.6, 0.5)
    NICO.pose(loc=(0.15, y, DZ), rotz=rad(25) * k, mouth='closed', brows=1.0, look=(-0.9 * k, 0.2),
              head=(rad(-4), 0, rad(70) * k), blink=0.0, **w)
    flash(True)
    cu(t, D, NICO, dist=1.6, side=0.3, whip=-24, T=T, shk=0.01)
    moon_at(rad(14), rad(12))


# ================================================================ SCENE 1b - the town in the afternoon (1a / 1b)
def S_t1(t, D, T):
    boat_bob(T)
    NICO.pose(loc=(0.3, -1.0 - 0.6 * t, DZ), rotz=rad(180), **walk_pose(T, 0.9, 0.4))
    cam5(t, D, (14.0, -34.0, 24.0), (10.0, -25.0, 15.0), (0.0, 4.0, 2.0), (0.5, 6.0, 3.0), lens=24, lens_b=26)


def S_t2(t, D, T):
    boat_bob(T)
    y = -2.0 - 0.7 * t
    NICO.pose(loc=(0.35, y, DZ), rotz=0.0, mouth='closed', brows=0.2, head=(0, 0, rad(-25) * math.sin(T * 1.6)),
              blink=blinkT(T), look=(0.3 * math.sin(T * 1.6), 0), **walk_pose(T, 0.9, 0.45))
    cam5(t, D, (-0.9, y - 3.4, DZ + 1.0), (-0.6, y - 2.6, DZ + 0.95), (0.35, y, DZ + 0.75), lens=28, whip=30, T=T)
    focus_on(NICO, 4.0)


def S_t3(t, D, T):
    boat_bob(T)
    PIER['bell'].rotation_euler = (0.05 * math.sin(T * 2.3), 0.02 * math.sin(T * 1.4), 0)
    cam5(t, D, (1.9, BY + 4.2, DZ + 1.5), (1.1, BY + 2.4, DZ + 2.1), (0, BY, DZ + 2.4), lens=30, lens_b=40, roll=rad(4))


def S_t4(t, D, T):
    boat_bob(T)
    gulp = math.exp(-((t - 0.6) / 0.12) ** 2)
    NICO.pose(loc=(0.2, -1.0, DZ), rotz=rad(-10), mouth='closed', brows=0.7 + 0.3 * gulp, look=(0.1, 0.15),
              head=(rad(-8) + rad(5) * gulp, 0, rad(-6)), blink=blinkT(T, 2.0, 0.6), squash=breathe(T) - 0.04 * gulp,
              armN=(rad(-10), rad(-10), 0), armP=(rad(-30), rad(10), 0))
    cu(t, D, NICO, dist=1.55, side=0.4, T=T)


# ================================================================ SCENES 2-3 - memories (sepia, colour returns with coral)
def S_m0(t, D, T):
    y = BETO_Y + 2.2 - 0.5 * t
    beto_walk(T, y)
    cam5(t, D, (2.6, BETO_Y - 8.0, DZ + 6.5), (2.0, BETO_Y - 6.5, DZ + 3.2), (0.3, BETO_Y + 6.0, DZ + 6.0),
         (0.1, BETO_Y + 1.0, DZ + 0.6), lens=26)


def beto_walk(T, y, mouth='closed', brows=0.5):
    w = walk_pose(T, 0.8, 0.35)
    sh = 0.03 * math.sin(T * 47)
    BETO.pose(loc=(0.1 + 0.01 * sh, y, DZ), rotz=0.0, mouth=mouth, brows=brows, blink=blinkT(T, 2.4),
              body=(rad(6), sh, 0), legN=w['legN'], legP=w['legP'], body_loc=w['body_loc'], look=(0, 0.2), **hug_arms())


def S_m1(t, D, T):
    y = BETO_Y + 1.6 - 0.5 * t
    beto_walk(T, y, brows=0.7)
    cam5(t, D, (1.9, y - 2.4, DZ + 0.6), (1.3, y - 1.9, DZ + 0.75), (0.1, y, DZ + 0.8), lens=30, whip=22, T=T)
    focus_on(BETO, 3.0)


def S_b2(t, D, T):
    y = BETO_Y + 0.9 - 0.25 * t
    sh = 0.03 * math.sin(T * 47)
    BETO.pose(loc=(0.1, y, DZ), rotz=rad(-8), mouth=mouth_at(T) if 10.25 < T < 10.9 else 'closed', brows=0.9,
              blink=blinkT(T, 2.4), body=(rad(4), sh, 0), head=(rad(-6), 0, rad(6) * math.sin(T * 3)), look=(0.2, 0.0),
              squash=breathe(T, 2.0), **hug_arms())
    cu(t, D, BETO, dist=1.9, side=0.45, T=T, shk=0.003)


def beto_freeze(T, lv):
    y = BETO_Y + 0.6
    BETO.pose(loc=(0.1, y, DZ), rotz=rad(-8), mouth='o', brows=1.0, head=(rad(10), 0, 0), look=(0, -0.5),
              blink=0.0, **hug_arms())
    BETO_LV.location = (0, 0, lv)
    coral_branches_update(BETO_BR, lv)
    return y


def S_b3(t, D, T):
    lv = DZ - 0.1 + 1.0 * ease(t / D)
    y = beto_freeze(T, lv)
    cam5(t, D, (0.75, y - 1.6, DZ + 0.2), (0.55, y - 1.15, DZ + 0.42), (0.1, y, DZ + 0.3), (0.1, y, DZ + 0.75), lens=28,
         T=T, shk=0.004)


def S_b4(t, D, T):
    y = BETO_Y + 0.6
    beto_statue_v5(T, y)
    a = rad(-40) + rad(70) * fast(t / D)
    c = Vector((0.1 + 2.6 * math.sin(a), y - 2.6 * math.cos(a), DZ + 1.0 + 0.3 * t))
    set_cam(c, (0.1, y, DZ + 0.85), 30)
    focus_on(BETO, 3.0)


def beto_statue_v5(T, y):
    BETO.pose(loc=(0.1, y, DZ), rotz=rad(-8), mouth='o', brows=1.0, head=(rad(10), 0, 0), look=(0, -0.5), blink=0.0,
              **hug_arms())
    BETO_LV.location = (0, 0, DZ + 3.0)
    coral_branches_update(BETO_BR, DZ + 3.0)
    upd()
    top = BETO.head.matrix_world @ Vector((0, 0, BETO.D['head_h'] + 0.28))
    for k, f in enumerate(FISH):
        a = k * PI / 2 + 0.3 * math.sin(T * 0.7 + k)
        f.location = top + Vector((0.18 * math.cos(a), 0.18 * math.sin(a), 0.02 + 0.015 * math.sin(T * 1.6 + k)))
        f.rotation_euler = (0, 0.1 * math.sin(T * 2 + k), a + PI / 2)
        f.scale = (0.75, 0.75, 0.75)


def S_b5(t, D, T):
    y = BETO_Y + 0.6
    beto_statue_v5(T, y)
    upd()
    top = BETO.head.matrix_world @ Vector((0, 0, BETO.D['head_h'] + 0.25))
    cam5(t, D, top + Vector((0.9, -1.5, 0.55)), top + Vector((0.65, -1.1, 0.4)), top + Vector((0, 0, -0.15)), lens=40, T=T)
    CAM.data.dof.focus_distance = (CAM.location - top).length
    CAM.data.dof.aperture_fstop = 2.4


def maru5(T, y, rotz=0.0, head=(0, 0, 0), mouth='closed', brows=0.4, walk=False, blink=None, look=(0, 0), squash=1.0):
    w = walk_pose(T, 0.8, 0.38) if walk else {}
    kw = dict(armN=(rad(-10), rad(-12), 0), armP=(rad(-10), rad(12), 0))
    if walk:
        kw = dict(armN=w['armN'], armP=w['armP'], legN=w['legN'], legP=w['legP'], body_loc=w['body_loc'])
    MARU.pose(loc=(MARU_X, y, DZ), rotz=rotz, mouth=mouth, brows=brows, head=head, look=look, squash=squash,
              blink=blinkT(T, 2.9) if blink is None else blink, **kw)


def S_r1(t, D, T):
    y = MARU_STOP + 1.6 - 0.55 * t
    maru5(T, y, walk=True, brows=0.6, head=(0, 0, rad(8) * math.sin(T * 2)))
    cam5(t, D, (-1.3, y - 2.8, DZ + 0.8), (-0.9, y - 2.0, DZ + 0.8), (MARU_X, y, DZ + 0.8), lens=30, whip=-26, T=T)
    focus_on(MARU, 3.0)


def S_r2(t, D, T):
    y = MARU_STOP + 0.9 - 0.3 * t
    maru5(T, y, walk=True, brows=0.9, look=(0.5, 0), head=(rad(-4), 0, rad(-12)), squash=breathe(T, 1.5))
    cu(t, D, MARU, dist=1.8, side=0.5, T=T)


def S_r3(t, D, T):
    # the sea "says her name": a ripple ring opens on the water next to the pier, the bell glints
    y = MARU_STOP
    maru5(T, y + 0.3, brows=0.9, look=(0.5, -0.3), head=(rad(6), 0, rad(-10)))
    cam5(t, D, (4.2, y - 3.4, 0.35), (3.8, y - 2.6, 0.45), (1.2, y + 0.6, 1.3), (0.6, y + 0.3, DZ + 0.6), lens=26, T=T, shk=0.003)


def S_r4(t, D, T):
    y = MARU_STOP + 0.3
    k = ao((t - 0.05) / 0.55)
    maru5(T, y, rotz=rad(50) * k, head=(rad(-4), 0, rad(18) * k), brows=0.9 - 0.6 * k,
          mouth=mouth_at(T) if 17.95 < T < 18.65 else ('o' if T >= 18.65 else 'closed'), look=(0.6 * k, 0))
    cu(t, D, MARU, dist=1.8, side=0.3, T=T)


def S_r5(t, D, T):
    y = MARU_STOP + 0.3
    maru5(T, y, rotz=rad(50), head=(rad(-4), 0, rad(18)), mouth='o', brows=1.0, blink=0.0, look=(0.6, 0))
    lv = DZ - 0.1 + 1.6 * ease(t / (D * 0.9))
    MARU_LV.location = (0, 0, lv)
    coral_branches_update(MARU_BR, lv)
    cam5(t, D, (1.4, y - 2.5, DZ + 0.2), (1.05, y - 1.9, DZ + 0.55), (MARU_X, y, DZ + 0.5), (MARU_X, y, DZ + 0.9), lens=28,
         T=T, shk=0.004)


# ================================================================ SCENE 4 - "me toca a mi" (afternoon / interior night)
def S_s1(t, D, T):
    boat_bob(T)
    k = ao((t - 0.6) / 0.5)          # "Soy Nico": thumb to his chest
    NICO.pose(loc=(0.1, -6.0, DZ), rotz=rad(-12) + rad(10) * math.sin(T * 1.5), mouth=mouth_at(T), brows=-0.2 + 0.4 * (1 - k),
              look=(0.1, 0.05), head=(rad(-6), 0, rad(8) * math.sin(T * 2.2)), blink=blinkT(T, 2.2),
              armN=(rad(-18), rad(-14), 0), armP=(rad(-55 - 50 * k), rad(12 + 40 * k), 0), squash=breathe(T))
    cam5(t, D, (1.0, -9.4, DZ + 1.05), (0.65, -8.9, DZ + 0.95), (0.1, -6.0, DZ + 0.75), lens=34, whip=22, T=T)
    focus_on(NICO, 3.2)


def S_s2(t, D, T):
    B = PROPS.BEDROOM
    NICO.pose(loc=(B.x, B.y + 0.42, B.z + 0.86), rotz=0.0, body=(rad(-90), 0, 0), mouth=mouth_at(T), brows=-0.15,
              blink=1.0, head=(rad(-6), 0, rad(-12) + rad(8) * math.sin(T * 1.3)),
              armN=(rad(-12), rad(-6), 0), armP=(rad(-12 - 25 * max(0, math.sin(T * 3))), rad(6), 0))
    cam5(t, D, B + Vector((1.1, -0.2, 2.2)), B + Vector((0.8, 0.15, 2.0)), B + Vector((0.0, 1.3, 0.95)), lens=26, lens_b=28)
    focus_on(NICO, 2.4)


def S_s3(t, D, T):
    C = PROPS.CLASS
    gest = math.sin(T * 5)
    NICO.pose(loc=(C.x, C.y + 1.25, C.z), rotz=rad(140), mouth=mouth_at(T), brows=-0.2, head=(rad(-14), 0, rad(-6)),
              blink=blinkT(T, 2.2), armN=(rad(-20), rad(-8), 0), armP=(rad(-70 - 25 * gest), rad(25), 0))
    cam5(t, D, C + Vector((2.1, -0.7, 1.1)), C + Vector((1.55, -0.35, 1.12)), C + Vector((0.3, 1.55, 1.3)), lens=26, whip=-25, T=T)


def S_s4(t, D, T):
    C = PROPS.CLASS
    k = ao((t - 0.25) / 0.6)
    NICO.pose(loc=(C.x, C.y + 1.25, C.z), rotz=rad(150 - 125 * k), mouth='smile' if k > 0.5 else mouth_at(T),
              brows=0.6 * clamp(k), head=(rad(-14 + 14 * clamp(k)), 0, rad(-6)), look=(0, 0.2 * clamp(k)),
              blink=blinkT(T, 2.2, 0.9), armN=(rad(-8), rad(-8), 0), armP=(rad(-30 * (1 - clamp(k)) - 40 * clamp(k)), rad(10 + 30 * clamp(k)), 0))
    cam5(t, D, C + Vector((0.3, -0.9, 1.18)), C + Vector((0.2, -0.45, 1.2)), C + Vector((0.05, 1.25, 1.2)), lens=30, T=T)
    focus_on(NICO, 2.0)


# ================================================================ SCENE 5 - the boat (golden afternoon) + dawn flashback
def boat5(T, chela_mouth='closed', chela_signs=False, nico_signs=False, nico_mouth='closed', nico_brows=0.6,
          chela_head=(0, 0, 0), nico_head=(rad(-6), 0, 0), nod=0.0):
    boat_cast(T, chela_mouth=chela_mouth, chela_signs=chela_signs, nico_signs=nico_signs, nico_mouth=nico_mouth,
              nico_brows=nico_brows, chela_head=chela_head,
              nico_head=(nico_head[0] + rad(10) * nod * max(0, math.sin(T * 7)), nico_head[1], nico_head[2]))
    flash(False)
    PANGA.rotation_euler.x = 0.02 * math.sin(T * 1.3)


def S_c1(t, D, T):
    boat5(T, chela_head=(rad(6), 0, rad(6) * math.sin(T)))
    cam5(t, D, PL(4.4, -3.8, 3.0), PL(3.4, -2.9, 2.4), PL(0.0, 0.1, 1.0), lens=26, lens_b=28, whip=20, T=T)


def S_c2(t, D, T):
    # dawn, fifty years ago: a little girl crossing the pier (seen from behind, small, against the pink sky)
    y = -8.0 - 0.6 * t
    CHELA.pose(loc=(0.1, y, DZ), rotz=0.0, mouth='closed', **walk_pose(T, 0.8, 0.35))
    CHELA.root.scale = (0.42, 0.42, 0.42)
    cam5(t, D, (0.9, y + 5.5, DZ + 1.0), (0.7, y + 4.6, DZ + 1.05), (0.0, y - 10.0, DZ + 1.6), lens=30, T=T)


def S_c3(t, D, T):
    boat5(T, chela_mouth=mouth_at(T), chela_head=(rad(8), 0, rad(-6) * math.sin(T * 1.7)))
    cu(t, D, CHELA, dist=1.7, side=0.45, T=T)


def S_c4(t, D, T):
    boat5(T, chela_mouth=mouth_at(T), nico_brows=0.9, nico_head=(rad(-10), 0, rad(5)), nod=1.0 if t > 0.5 else 0.0)
    cu(t, D, NICO, dist=1.5, side=0.0, turn=rad(55), T=T)


def S_c5(t, D, T):
    boat5(T, chela_mouth=mouth_at(T), chela_signs=True, chela_head=(rad(12), 0, 0))
    cu(t, D, CHELA, dist=2.4, side=0.0, up=-0.1, lens=36, turn=rad(-50), T=T, fstop=3.5)
    hc = headc(CHELA)
    set_cam(CAM.location, hc + Vector((0, 0, -0.32)), CAM.data.lens)


def S_c6(t, D, T):
    boat5(T, chela_signs=True, nico_signs=True, chela_head=(rad(12), 0, 0), nico_head=(rad(8), 0, 0), nico_brows=0.2,
          chela_mouth='smile', nico_mouth='smile')
    cam5(t, D, PL(3.9, 0.0, 2.0), PL(3.3, 0.0, 1.8), PL(0.0, 0.0, 1.15), lens=22, whip=-22, T=T)


def S_c7(t, D, T):
    # night falls: Nico at the start of the pier, flashlight on
    k = ease(t / D)
    NICO.pose(loc=(0.3, 1.9, DZ), rotz=rad(-10), mouth='closed', brows=0.8, look=(0, 0.1), head=(rad(-6), 0, 0),
              blink=blinkT(T, 2.4), squash=breathe(T, 2.0), armN=(rad(-10), rad(-10), 0), armP=(rad(-55), rad(8), 0))
    flash(True)
    cam5(t, D, (1.5, 6.5, DZ + 3.4), (1.1, 5.0, DZ + 2.2), (0.0, -14.0, DZ + 0.5), (0.2, -6.0, DZ + 0.6), lens=24, lens_b=28)
    moon_at(rad(-12), rad(14))


# ================================================================ SCENE 6 - the walk (night)
def walk6(T, t, y0, v=0.55, signs=False, brows=0.9, head=(0, 0, 0), look=(0, 0), tremble=0.0):
    y = y0 - v * t
    w = walk_pose(T, 0.8, 0.4)
    kw = dict(legN=w['legN'], legP=w['legP'], body_loc=w['body_loc'], armN=w['armN'], armP=(rad(-55), rad(8), 0))
    if signs:
        kw.update(sign_arms(T, 1.8))
    NICO.pose(loc=(NX, y, DZ), rotz=0.0, mouth='closed', brows=brows, head=head, look=look, blink=blinkT(T, 2.3),
              body=(0, tremble * math.sin(T * 40), 0), **kw)
    flash(not signs)
    return y


def S_w1(t, D, T):
    y = walk6(T, t, 1.7, v=0.7)
    upd()
    fp = NICO.root.matrix_world.translation
    cam5(t, D, (NX + 0.55, y - 0.9, DZ + 0.12), (NX + 0.45, y - 0.75, DZ + 0.15), (NX, y + 0.1, DZ + 0.2), lens=24, T=T)
    moon_at(rad(-14), rad(18))


def S_w2(t, D, T):
    y = walk6(T, t, -1.0, v=0.6)
    cam5(t, D, (1.3, y - 1.6, DZ + 0.95), (1.2, y - 1.2, DZ + 0.9), (NX, y, DZ + 0.7), lens=24, whip=26, T=T)
    moon_at(rad(14), rad(16))
    focus_on(NICO, 3.0)


W3P = SETS.blob('puddle_w3', 0.55, 0.32, (NX - 0.05, -5.0, DZ + 0.004), bpy.data.materials['puddle'], None, seed=77)


def S_w3(t, D, T):
    # puddle detail: his reflection passes over the water on the planks
    y = walk6(T, t, -4.2, v=0.6)
    p = Vector((NX - 0.05, -5.0, DZ))
    cam5(t, D, p + Vector((0.25, -1.5, 0.22)), p + Vector((0.2, -1.2, 0.2)), p + Vector((0, 0.4, 0.25)), lens=26, T=T)
    moon_at(rad(-15), rad(20))


def S_w4(t, D, T):
    y = walk6(T, t, -6.6, v=0.5, brows=1.0)
    prints_follow(y - 0.05, -5.0)
    cam5(t, D, (GX - 0.3, y - 2.0, DZ + 0.35), (GX - 0.2, y - 1.6, DZ + 0.3), (GX, y + 0.2, DZ + 0.05), lens=26, T=T, shk=0.002)
    moon_at(rad(14), rad(16))


def S_w5(t, D, T):
    y = walk6(T, t, -7.4, v=0.25, brows=1.0, look=(-0.9 * ao(t / 0.6), 0), head=(rad(6), 0, rad(-18) * ao(t / 0.7)))
    prints_follow(y - 0.15, -5.0)
    cu(t, D, NICO, dist=1.5, side=0.5, T=T, shk=0.003)
    moon_at(rad(-14), rad(12))


def S_w6(t, D, T):
    y = walk6(T, t, -8.2, v=0.4, signs=True, brows=1.0)
    prints_follow(y - 0.05, -5.0)
    cu(t, D, NICO, dist=2.0, side=0.5, up=-0.15, lens=36, whip=-20, T=T, fstop=3.2)
    upd()
    mid = (NICO.hand('N') + NICO.hand('P')) / 2
    set_cam(CAM.location, (mid + headc(NICO)) / 2, CAM.data.lens)
    moon_at(rad(14), rad(18))


def S_w7(t, D, T):
    y = walk6(T, t, -9.0, v=0.45, signs=True, brows=1.0, tremble=0.012)
    prints_follow(y - 0.05, -5.0)
    cam5(t, D, (NX + 0.9, y - 2.9, DZ + 0.8), (NX + 0.6, y - 2.1, DZ + 0.8), (NX, y, DZ + 0.7), lens=30, T=T, shk=0.003)
    moon_at(rad(-14), rad(16))
    focus_on(NICO, 3.0)


W8Y = -10.2


def S_w8(t, D, T):
    walk6(T, 0.0, W8Y, v=0.0, brows=1.0, tremble=0.01)
    k = ao(t / 0.85)
    BZ.pose(loc=(2.1, W8Y + 0.9, -2.3 + 2.0 * k), rotz=rad(-90), helmet=(rad(-10), 0, 0),
            armN=(rad(90) * k, rad(40) * k), armP=(rad(40), rad(30)), glow=1.4, t=T)
    BZ.light.data.energy = 120
    bz_drops(T)
    cam5(t, D, (0.5, W8Y - 2.3, DZ + 0.35), (0.65, W8Y - 1.9, DZ + 0.35), (2.1, W8Y + 0.9, 0.9), (2.1, W8Y + 0.9, 1.9), lens=26,
         T=T, shk=0.01)
    moon_at(rad(15), rad(22))


def S_w9(t, D, T):
    walk6(T, 0.0, W8Y, v=0.0, brows=1.0, tremble=0.012, look=(0.8, 0.3), head=(rad(-10), 0, rad(-30)))
    k = ao(t / 0.8)
    BZ.pose(loc=(1.95 - 0.7 * k, W8Y + 0.8 + 0.3 * k, -0.3 + 1.9 * k), rotz=rad(-70 + 40 * k), helmet=(rad(-14), rad(10), 0),
            armN=(rad(40), rad(40)), armP=(rad(30), rad(30)), glow=1.5, t=T)
    if BZ.root.location.z > DZ:
        BZ.root.location.z = DZ
    BZ.light.data.energy = 140
    bz_drops(T)
    cam5(t, D, (-1.6, W8Y - 4.6, DZ + 0.4), (-1.3, W8Y - 3.9, DZ + 0.5), (0.8, W8Y + 0.6, DZ + 1.6), lens=24, T=T, shk=0.006)
    moon_at(rad(-12), rad(14))


# ================================================================ SCENE 7 - the reflection (night)
def S_d1(t, D, T):
    k = ease(clamp(t / (D * 0.9)))
    nico7(T, head=(rad(-8 - 14 * k), 0, 0))
    flash(True)
    buzo7(k, T)
    cam5(t, D, (4.6, N7[1] + 1.6, DZ + 0.4), (4.0, N7[1] + 1.6, DZ + 0.55), (N7[0], N7[1] + 1.0, DZ + 1.35), lens=22, T=T)
    moon_at(rad(-16), rad(12))
    focus_on_nico(1.4)


def S_d2(t, D, T):
    nico7(T)
    flash(True)
    buzo7(1.0, T, rad(20))
    cam5(t, D, (N7[0] + 1.5, N7[1] + 1.1, DZ + 0.8), (N7[0] + 1.15, N7[1] + 0.9, DZ + 0.9), (N7[0] - 0.1, N7[1] + 0.4, DZ + 1.5),
         lens=17, lens_b=20, T=T, shk=0.003)
    moon_at(rad(15), rad(20))
    focus_on_nico(1.4)


def S_d3(t, D, T):
    nico7(T)
    NICOR.pose(loc=(N7[0], N7[1], DZ), rotz=rad(180), mouth=mouth_at(T) if 46.95 < T < 48.75 else 'smile', brows=-0.3,
               head=(rad(-20), 0, 0), blink=0.0, armN=(rad(-30), rad(-22), 0), armP=(rad(-30), rad(22), 0))
    buzo7(1.0, T, rad(20))
    upd()
    gm = BZ.glass.matrix_world
    g = gm.translation.copy()
    n = (gm.to_3x3() @ Vector((0, 0, 1))).normalized()
    if n.dot(Vector((0, -1, 0))) < 0:
        n = -n
    h = NICO.head.matrix_world @ Vector((0, -0.17, 0.3))
    fr = h - 2 * (h - g).dot(n) * n
    dirc = (g - fr).normalized()
    cam5(t, D, g + dirc * 0.9, g + dirc * 0.62, g, lens=32, T=T)
    CAM.data.dof.focus_distance = (CAM.location - g).length + (g - h).length
    CAM.data.dof.aperture_fstop = 2.8


def S_d4(t, D, T):
    k = ao(t / 0.5)
    nico7(T, mouth='closed', brows=1.0, head=(rad(-20), 0, rad(3) * math.sin(T * 7)),
          arms=dict(armN=(rad(-30 - 45 * k), rad(-22 - 18 * k), 0), armP=(rad(-30 - 45 * k), rad(22 + 18 * k), 0)))
    flash(False)
    buzo7(1.0, T, rad(20))
    BZ.light.data.energy = 25
    BZ.glow.scale = (0.5, 0.5, 0.5)
    cu(t, D, NICO, dist=1.25, side=0.0, up=-0.2, turn=rad(40), T=T, shk=0.006)
    moon_at(rad(15), rad(8))


# ================================================================ SCENE 8 - the bell and the voice (night)
def S_e1(t, D, T):
    walk = 1.4 * (1 - fast(t / D))
    nico8(T, reach=0.0, walk_y=walk, head=(rad(-14), 0, 0))
    flash(True)
    PIER['bell'].rotation_euler = (0.015 * math.sin(T * 1.7), 0, 0)
    cam5(t, D, (-2.2, BY + 4.6, DZ + 1.6), (-1.6, BY + 3.4, DZ + 1.5), (0.1, BY, DZ + 1.9), lens=26, whip=24, T=T)
    moon_at(rad(-14), rad(16))


def S_e2(t, D, T):
    reach = ao((t - 0.1) / 0.9)
    nico8(T, reach=clamp(reach, 0, 1.08), head=(rad(-14 - 6 * clamp(reach)), 0, 0))
    flash(True)
    PIER['bell'].rotation_euler = (0.015 * math.sin(T * 1.7), 0, 0)
    upd()
    sh = NICO.armN.matrix_world.translation
    hnd = NICO.hand('N')
    mid = (sh + hnd) / 2
    cam5(t, D, mid + Vector((-1.55, 0.55, 0.15)), mid + Vector((-1.25, 0.45, 0.12)), mid + Vector((0, -0.1, 0.12)), lens=30, T=T)
    moon_at(rad(15), rad(18))
    CAM.data.dof.focus_distance = (CAM.location - mid).length
    CAM.data.dof.aperture_fstop = 3.2


def S_e3(t, D, T):
    nico8(T, reach=1.0, brows=1.0, blink=0.0, head=(rad(-10), 0, rad(-6) * ao((t - 0.6) / 0.5)), tr=0.012)
    flash(True)
    NICO.pupils[0].location.x -= 0.004 * ao((t - 0.6) / 0.5)
    cu(t, D, NICO, dist=1.5, side=-0.35, T=T)
    moon_at(rad(15), rad(18))


def S_e4(t, D, T):
    nico8(T, reach=0.85, brows=1.0, blink=0.0, head=(rad(-6), 0, 0), tr=0.01)
    flash(True)
    double8(T, mouth=mouth_at(T) if 54.0 < T < 55.5 else 'closed', y_off=3.2 - 0.3 * t / D)
    upd()
    cam5(t, D, (-0.4, BY - 1.2, DZ + 1.0), (-0.25, BY - 0.85, DZ + 1.02), (0.3, BY + 2.0, DZ + 1.12), lens=30, T=T)
    focus_on(NICOR, 3.0)
    moon_at(rad(15), rad(18))


def S_e5(t, D, T):
    k = ao((t - 0.35) / 0.6)
    nico8(T, reach=0.6, brows=1.0, blink=0.0, head=(rad(-4), 0, rad(-22) * k), tr=0.012)
    flash(True)
    cu(t, D, NICO, dist=1.4, side=0.15, turn=rad(22) * k, T=T, shk=0.004 if T > 56.0 else 0.0)
    moon_at(rad(15), rad(18))


def S_e6(t, D, T):
    nico8(T, reach=0.3, brows=1.0, blink=0.0, head=(rad(-4), 0, rad(-25)))
    flash(True)
    double8(T, mouth='smile', y_off=2.4 - 0.25 * t / D)
    cu(t, D, NICOR, dist=1.6, side=0.4, T=T, fstop=2.8)
    moon_at(rad(-14), rad(14))


# ================================================================ SCENE 9 - what do I do? (night)
def nico9(T, rotz=PI, head=(rad(-6), 0, 0), look=(0, 0), brows=1.0, arms=None):
    kw = arms or dict(armN=(rad(-12), rad(-14), 0), armP=(rad(-50), rad(10), 0))
    NICO.pose(loc=(N8[0] - 0.3, N8[1] - 0.3, DZ), rotz=rotz, mouth='closed', brows=brows, head=head, look=look,
              blink=blinkT(T, 2.0), body=(0, 0.01 * math.sin(T * 38), 0), squash=breathe(T, 2.0), **kw)
    flash(True)


def S_f1(t, D, T):
    buoys(T)
    sw = math.sin(T * 3.2)
    nico9(T, head=(rad(-6), 0, rad(30) * sw), look=(0.8 * sw, 0))
    cu(t, D, NICO, dist=1.6, side=0.3, whip=22, T=T)
    moon_at(rad(14), rad(14))


def sign_shot(t, D, T, key, side):
    buoys(T)
    nico9(T, head=(rad(-6), 0, rad(35) * side), look=(0.8 * side, 0))
    x, y = BUOY_POS[key]
    tgt = Vector((x, y, 1.15))
    cam5(t, D, tgt + Vector((-0.4 * side, 4.6, 0.6)), tgt + Vector((-0.25 * side, 3.4, 0.35)), tgt, lens=30, whip=-24 * side, T=T)
    CAM.data.dof.focus_distance = (CAM.location - tgt).length
    CAM.data.dof.aperture_fstop = 4.0


def S_f2(t, D, T):
    sign_shot(t, D, T, 'A', 1)
    moon_at(rad(-14), rad(16))


def S_f3(t, D, T):
    sign_shot(t, D, T, 'B', -1)
    moon_at(rad(14), rad(16))


def S_f4(t, D, T):
    buoys(T)
    sw = math.sin(T * 2.6)
    nico9(T, head=(rad(-4), 0, rad(28) * sw), look=(0.7 * sw, 0),
          arms=dict(armN=(rad(-35), rad(-25), 0), armP=(rad(-60), rad(15), 0)))
    cam5(t, D, (0.0, BY + 7.6, DZ + 2.4), (0.0, BY + 6.4, DZ + 2.0), (0.0, BY - 1.0, DZ + 0.2), lens=20, T=T)
    moon_at(rad(0), rad(20))


def S_f5(t, D, T):
    buoys(T)
    gulp = math.exp(-((t - 0.7) / 0.12) ** 2)
    nico9(T, head=(rad(-8) + rad(6) * gulp, 0, 0), look=(0, 0.1), arms=dict(armN=(rad(-12), rad(-14), 0), armP=(rad(-50), rad(10), 0)))
    NICO.body.scale.z -= 0.04 * gulp
    cu(t, D, NICO, dist=1.45, side=0.1, T=T)
    moon_at(rad(15), rad(12))


def S_f6(t, D, T):
    buoys(T)
    PIER['bell'].rotation_euler = (0.03 * math.sin(T * 2.0), 0, 0)
    nico9(T, rotz=0.0, head=(rad(-14), 0, 0))
    cam5(t, D, (1.6, BY + 5.0, DZ + 1.0), (1.1, BY + 3.6, DZ + 1.6), (0.0, BY, DZ + 2.2), lens=26, lens_b=30, T=T)
    moon_at(rad(-9), rad(14))


# ---------------------------------------------------------------- shot table: sid, t0, t1, fn, env, memory-grade (strength a->b)
SH5 = [
    ('h1', 0.00, 1.00, S_h1, 'night', None), ('h2', 1.00, 2.00, S_h2, 'night', None), ('h3', 2.00, 3.00, S_h3, 'night', None),
    ('t1', 3.00, 4.20, S_t1, 'afternoon', None), ('t2', 4.20, 5.40, S_t2, 'afternoon', None),
    ('t3', 5.40, 6.60, S_t3, 'afternoon', None), ('t4', 6.60, 7.80, S_t4, 'afternoon', None),
    ('m0', 7.80, 8.90, S_m0, 'memory', (0.9, 0.9)), ('m1', 8.90, 10.20, S_m1, 'memory', (0.9, 0.9)),
    ('b2', 10.20, 11.30, S_b2, 'memory', (0.9, 0.9)), ('b3', 11.30, 12.50, S_b3, 'memory', (0.9, 0.25)),
    ('b4', 12.50, 13.70, S_b4, 'memory', (0.2, 0.1)), ('b5', 13.70, 15.00, S_b5, 'memory', (0.1, 0.1)),
    ('r1', 15.00, 16.00, S_r1, 'memory', (0.9, 0.9)), ('r2', 16.00, 17.00, S_r2, 'memory', (0.9, 0.9)),
    ('r3', 17.00, 18.00, S_r3, 'memory', (0.9, 0.9)), ('r4', 18.00, 19.20, S_r4, 'memory', (0.9, 0.9)),
    ('r5', 19.20, 20.60, S_r5, 'memory', (0.9, 0.1)),
    ('s1', 20.60, 22.30, S_s1, 'afternoon', None), ('s2', 22.30, 23.60, S_s2, 'interior', None),
    ('s3', 23.60, 24.90, S_s3, 'afternoon', None), ('s4', 24.90, 26.10, S_s4, 'afternoon', None),
    ('c1', 26.10, 27.00, S_c1, 'afternoon', None), ('c2', 27.00, 28.00, S_c2, 'dawn', None),
    ('c3', 28.00, 29.30, S_c3, 'afternoon', None), ('c4', 29.30, 30.50, S_c4, 'afternoon', None),
    ('c5', 30.50, 31.60, S_c5, 'afternoon', None), ('c6', 31.60, 32.90, S_c6, 'afternoon', None),
    ('c7', 32.90, 34.40, S_c7, 'night', None),
    ('w1', 34.40, 35.50, S_w1, 'night', None), ('w2', 35.50, 36.50, S_w2, 'night', None),
    ('w3', 36.50, 37.40, S_w3, 'night', None), ('w4', 37.40, 38.80, S_w4, 'night', None),
    ('w5', 38.80, 40.30, S_w5, 'night', None), ('w6', 40.30, 41.50, S_w6, 'night', None),
    ('w7', 41.50, 42.80, S_w7, 'night', None), ('w8', 42.80, 43.80, S_w8, 'night', None),
    ('w9', 43.80, 44.80, S_w9, 'night', None),
    ('d1', 44.80, 46.00, S_d1, 'night', None), ('d2', 46.00, 47.00, S_d2, 'night', None),
    ('d3', 47.00, 48.70, S_d3, 'night', None), ('d4', 48.70, 50.20, S_d4, 'night', None),
    ('e1', 50.20, 51.40, S_e1, 'night', None), ('e2', 51.40, 52.60, S_e2, 'night', None),
    ('e3', 52.60, 54.10, S_e3, 'night', None), ('e4', 54.10, 55.50, S_e4, 'night', None),
    ('e5', 55.50, 57.00, S_e5, 'night', None), ('e6', 57.00, 58.50, S_e6, 'night', None),
    ('f1', 58.50, 59.70, S_f1, 'night', None), ('f2', 59.70, 61.00, S_f2, 'night', None),
    ('f3', 61.00, 62.20, S_f3, 'night', None), ('f4', 62.20, 63.80, S_f4, 'night', None),
    ('f5', 63.80, 65.20, S_f5, 'night', None), ('f6', 65.20, 66.50, S_f6, 'night', None),
]
SETUP5 = {'d3': mirror_glass, 'e4': setup_8, 'e6': setup_8}

if __name__ != '__never__':
    os.makedirs(OUT5, exist_ok=True)
    sel = SHOTS_SEL.split(',') if SHOTS_SEL else None
    meta = []
    for sid, t0, t1, fn, envn, grade in SH5:
        f0, f1 = frames_of(t0, t1)
        meta.append(dict(sid=sid, f0=f0, f1=f1, env=envn, grade=grade))
        if sel and sid not in sel:
            continue
        D = (f1 - f0) / FPS
        ENV.set_env(envn)
        flash(False)
        if sid in SETUP5:
            SETUP5[sid](True)
        if MODE == 'check':
            for f in range(f0, f1, 4):
                reset_all(); boat_bob(f / FPS); fn((f - f0) / FPS, D, f / FPS); upd(); frame_report(sid, f)
            print('CHECKED', sid, flush=True)
        elif MODE == 'still':
            for pstr in STILL_POS.split(':'):
                f = min(f1 - 1, f0 + int((f1 - f0) * float(pstr)))
                bake(fn, f0, f1, [f - 1, f, f + 1])
                SC.frame_set(f)
                SC.render.filepath = os.path.join(OUT5, 'still_%s_%04d.png' % (sid, f))
                bpy.ops.render.render(write_still=True)
                print('STILL', sid, f, flush=True)
        else:
            # bake one frame beyond each end so motion blur has motion at the cut frames
            bake(fn, f0, f1, list(range(f0 - 1, f1 + 1)))
            d = os.path.join(OUT5, sid)
            os.makedirs(d, exist_ok=True)
            SC.frame_start = f0
            SC.frame_end = f1 - 1
            SC.frame_step = 1
            SC.render.filepath = os.path.join(d, 'f_')
            bpy.ops.render.render(animation=True)
            print('SHOT', sid, 'done', flush=True)
        if sid in SETUP5:
            SETUP5[sid](False)
    json.dump(meta, open(os.path.join(V5, 'shots_v5.json'), 'w'))
