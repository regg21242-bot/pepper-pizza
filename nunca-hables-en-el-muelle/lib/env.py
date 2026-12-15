"""Lighting environments: night, afternoon (golden), memory (afternoon light, graded sepia in post), interior night, dawn.

set_env(name) switches world, sun/moon lights, emissive windows/bulbs, practical lights, fog and exposure.
"""
import bpy, math
from mathutils import Vector
from .common import lrgb, link

_state = {}


def _world_sky(name, top, horizon, ground, sun_dir=None, sun_col=(1, 0.8, 0.5), sun_glow=0.0, clouds=0.0,
               cloud_col=(1, 1, 1), cloud_shadow=(0.6, 0.6, 0.65), strength=1.0, stars=0.0):
    w = bpy.data.worlds.new(name)
    if w.node_tree is None:
        w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep0 = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep0.inputs[0])
    # world 'Generated' is the view direction (-1..1): remap z to 0..1 so 0.5 is the horizon
    zr = nt.nodes.new('ShaderNodeMapRange'); zr.inputs['From Min'].default_value = -1.0
    nt.links.new(sep0.outputs['Z'], zr.inputs['Value'])

    class _S:
        outputs = {'Z': zr.outputs['Result']}
    sep = _S()
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    el = ramp.color_ramp.elements
    el[0].position = 0.47; el[0].color = lrgb(ground)
    el[1].position = 0.85; el[1].color = lrgb(top)
    e = el.new(0.505); e.color = lrgb(horizon)
    e2 = el.new(0.6); e2.color = lrgb(tuple((a + b) / 2 for a, b in zip(horizon, top)))
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    col = ramp.outputs['Color']
    if clouds > 0:
        # flattened noise clouds in the upper sky (projected on the view direction)
        # project the view ray on a flat cloud layer: dir / z
        zm = nt.nodes.new('ShaderNodeMath'); zm.operation = 'MAXIMUM'; zm.inputs[1].default_value = 0.04
        nt.links.new(sep0.outputs['Z'], zm.inputs[0])
        cz = nt.nodes.new('ShaderNodeCombineXYZ')
        for i in range(3):
            nt.links.new(zm.outputs[0], cz.inputs[i])
        dv = nt.nodes.new('ShaderNodeVectorMath'); dv.operation = 'DIVIDE'
        nt.links.new(tc.outputs['Generated'], dv.inputs[0]); nt.links.new(cz.outputs[0], dv.inputs[1])
        mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.35, 0.6, 0.0)
        nt.links.new(dv.outputs[0], mp.inputs['Vector'])
        nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.0; nz.inputs['Detail'].default_value = 8
        nz.inputs['Roughness'].default_value = 0.6
        nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
        cr = nt.nodes.new('ShaderNodeMapRange'); cr.inputs['From Min'].default_value = 0.5; cr.inputs['From Max'].default_value = 0.72
        nt.links.new(nz.outputs['Fac'], cr.inputs['Value'])
        hz = nt.nodes.new('ShaderNodeMapRange'); hz.inputs['From Min'].default_value = 0.51; hz.inputs['From Max'].default_value = 0.6
        nt.links.new(sep.outputs['Z'], hz.inputs['Value'])
        msk = nt.nodes.new('ShaderNodeMath'); msk.operation = 'MULTIPLY'
        nt.links.new(cr.outputs['Result'], msk.inputs[0]); nt.links.new(hz.outputs['Result'], msk.inputs[1])
        msk2 = nt.nodes.new('ShaderNodeMath'); msk2.operation = 'MULTIPLY'; msk2.inputs[1].default_value = clouds
        nt.links.new(msk.outputs[0], msk2.inputs[0])
        # cloud colour: lit tops vs shaded bellies
        cc = nt.nodes.new('ShaderNodeMix'); cc.data_type = 'RGBA'
        cc.inputs[6].default_value = lrgb(cloud_shadow); cc.inputs[7].default_value = lrgb(cloud_col)
        nt.links.new(nz.outputs['Fac'], cc.inputs[0])
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
        nt.links.new(msk2.outputs[0], mx.inputs[0])
        nt.links.new(col, mx.inputs[6]); nt.links.new(cc.outputs[2], mx.inputs[7])
        col = mx.outputs[2]
    if sun_dir is not None and sun_glow > 0:
        d = Vector(sun_dir).normalized()
        dot = nt.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
        dot.inputs[1].default_value = d
        nt.links.new(tc.outputs['Generated'], dot.inputs[0])
        pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 6.0
        cl = nt.nodes.new('ShaderNodeMath'); cl.operation = 'MAXIMUM'; cl.inputs[1].default_value = 0.0
        nt.links.new(dot.outputs['Value'], cl.inputs[0]); nt.links.new(cl.outputs[0], pw.inputs[0])
        gm = nt.nodes.new('ShaderNodeMath'); gm.operation = 'MULTIPLY'; gm.inputs[1].default_value = sun_glow
        nt.links.new(pw.outputs[0], gm.inputs[0])
        add = nt.nodes.new('ShaderNodeMix'); add.data_type = 'RGBA'; add.blend_type = 'ADD'
        nt.links.new(gm.outputs[0], add.inputs[0])
        nt.links.new(col, add.inputs[6]); add.inputs[7].default_value = lrgb(sun_col)
        col = add.outputs[2]
    bg = nt.nodes.new('ShaderNodeBackground'); bg.inputs['Strength'].default_value = strength
    nt.links.new(col, bg.inputs['Color'])
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    return w


def _sun(name, color, energy, angle_deg, direction):
    d = bpy.data.lights.new(name, 'SUN')
    d.color = color; d.energy = energy; d.angle = math.radians(angle_deg)
    o = bpy.data.objects.new(name, d)
    link(o)
    o.rotation_euler = (-Vector(direction)).to_track_quat('-Z', 'Y').to_euler()
    return o


def setup(sc, sea, fog_objs, extra_hide_day=()):
    """create worlds + lights once; remember originals of emissive materials and practical lights"""
    S = _state
    S['sc'] = sc
    S['night_world'] = sc.world
    S['moonlight'] = sea.get('sun')
    S['moon_objs'] = [o for o in bpy.data.objects if o.name.startswith('moon')]
    S['fog'] = list(fog_objs)
    # golden afternoon: sun low in the west (-X), slightly behind the town (so the pier is side-lit)
    sun_dir = (-0.8, -0.3, 0.38)
    S['day_world'] = _world_sky('afternoon', top=(0.36, 0.48, 0.62), horizon=(0.86, 0.74, 0.6), ground=(0.32, 0.3, 0.3),
                                sun_dir=sun_dir, sun_col=(1.0, 0.75, 0.45), sun_glow=0.8, clouds=0.9,
                                cloud_col=(1.0, 0.88, 0.72), cloud_shadow=(0.55, 0.58, 0.66), strength=0.85)
    S['dawn_world'] = _world_sky('dawn', top=(0.42, 0.36, 0.6), horizon=(1.0, 0.55, 0.42), ground=(0.35, 0.25, 0.3),
                                 sun_dir=(0.9, -0.3, 0.06), sun_col=(1.0, 0.55, 0.35), sun_glow=1.5, clouds=0.7,
                                 cloud_col=(1.0, 0.62, 0.62), cloud_shadow=(0.6, 0.42, 0.55), strength=0.8)
    S['sun'] = _sun('sun_day', (1.0, 0.72, 0.42), 0.0, 1.8, sun_dir)
    S['sun_dawn'] = _sun('sun_dawn', (1.0, 0.6, 0.45), 0.0, 2.5, (0.9, -0.3, 0.12))
    # night: cold blue rim light from behind + soft fill so the wood never goes black
    S['rim'] = _sun('night_rim', (0.55, 0.7, 1.0), 0.0, 3.0, (0.3, -0.85, 0.42))
    S['fill'] = _sun('night_fill', (0.45, 0.55, 0.8), 0.0, 20.0, (-0.2, 0.6, 0.75))
    # emissive materials (windows, bulbs, lamp glass) and practical point lights
    S['emis'] = {}
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        b = m.node_tree.nodes.get('Principled BSDF')
        if b is None:
            continue
        es = b.inputs['Emission Strength'].default_value
        col = tuple(b.inputs['Emission Color'].default_value)[:3]
        warm = col[0] > 0.5 and col[0] > col[2] * 1.4
        if es >= 1.5 and warm and not m.name.startswith(('nico', 'chela', 'beto', 'maru', 'fab_')):
            S['emis'][m.name] = (m, es)
    S['lights'] = {}
    for o in bpy.data.objects:
        if o.type == 'LIGHT' and o.data.type == 'POINT' and o.data.color[0] > 0.8 and o.data.color[2] < 0.8:
            S['lights'][o.name] = (o, o.data.energy)
    S['hide_day'] = list(extra_hide_day)


ENVS = {
    #           world  sun   dawnsun moonlt rim  fill  emis  lights  moon  fog   exposure
    'night':    ('night', 0.0, 0.0, None, 0.9, 0.25, 1.0, 1.0, True, 1.0, 1.15),
    'afternoon': ('day', 5.5, 0.0, 0.0, 0.0, 0.0, 0.12, 0.0, False, 0.0, 0.35),
    'memory':   ('day', 5.5, 0.0, 0.0, 0.0, 0.0, 0.12, 0.0, False, 0.0, 0.35),
    'interior': ('night', 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, False, 0.0, 0.6),
    'dawn':     ('dawn', 0.0, 3.0, 0.0, 0.0, 0.0, 0.3, 0.2, False, 0.6, 0.3),
}


def set_env(name):
    S = _state
    sc = S['sc']
    w, sun, dsun, moonl, rim, fill, emis, lights, moon, fog, expo = ENVS[name]
    sc.world = {'night': S['night_world'], 'day': S['day_world'], 'dawn': S['dawn_world']}[w]
    S['sun'].data.energy = sun
    S['sun_dawn'].data.energy = dsun
    if S['moonlight'] is not None:
        if 'moonlight_e' not in S:
            S['moonlight_e'] = S['moonlight'].data.energy
        S['moonlight'].data.energy = S['moonlight_e'] if moonl is None else moonl
    S['rim'].data.energy = rim
    S['fill'].data.energy = fill
    for m, es in S['emis'].values():
        m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = es * emis
    for o, e in S['lights'].values():
        o.data.energy = e * lights
    for o in S['moon_objs']:
        o.hide_render = not moon
    for o in S['fog']:
        o.hide_render = fog <= 0.0
    for o in S['hide_day']:
        o.hide_render = name in ('afternoon', 'memory', 'dawn')
    sc.view_settings.exposure = expo
    S['current'] = name
