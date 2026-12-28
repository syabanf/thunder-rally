"""One racer's character: sits it in its kart with both hands on the wheel, skins it to one small rig shared by all
racers and adds face shapes (Blink, Open, Happy, Angry). Needs the kart from process_kart.py.
Run: Blender -b --factory-startup -P process_driver.py -- <racer id> <preview prefix>"""
import bpy, bmesh, json, math, os, sys
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from kartlib import *

# Positions are in the raw character's own units, facing -Y, centred on x = 0.
# hip: the point that lands on the seat. size: units to metres. nod: head pitch, lean: spine pitch, in degrees.
# eyes: x, z, half width, half height, and where to sample skin colour below or above. brow, cheek: x, z, radius, then the move for Happy and for Angry.
# shin: slope of the calves. floor: height in the kart that cloth stays above. loose: see near_weights.
# palm: which way the left palm faces, for open hands that must close on the wheel. hull: y against half width of the kart, for cloth below its rim.
# mid: x of the face when the head is turned a little. rigid: loose shells above z and inside |x| follow the head only. atlas: bakes the source materials into one set ('project' unwraps afresh, 'ready' keeps the unwrap as it is).
# jaw: hinge y, z and opening angle. ear: function of |x|, z giving the ear's weight, then the ear root.
DRIVERS = {
    'panda': dict(file='karts.blend', size=1.5, hip=(0, .02, .30), nod=4, lean=6,
                  eyes=((-.124, 1.057, .066, .075, .1), (.122, 1.057, .066, .075, .1)),
                  shapes=((.118, 1.235, .07, (0, .03), (0, 0)), (.085, 1.215, .055, (0, 0), (-.012, -.04)), (.07, .935, .045, (.012, .024), (0, -.018))),
                  ear=(lambda x, z: smooth((x - .17) * .7 + (z - 1.10) * .7, .05, .14) * smooth(x, .09, .16), (.22, .02, 1.17)), tail=((0, .17, .30), (0, .40, .25)),
                  mouth=dict(z=.927, half=.055, depth=.06),
                  joints=dict(Hips=(0, .02, .30), Spine=(0, .03, .42), Chest=(0, .03, .55), Neck=(0, .03, .74), Head=(0, .03, .81), Crown=(0, .03, 1.30),
                              UpperArm=(.17, .02, .64), Forearm=(.31, -.02, .545), Hand=(.40, -.045, .475), Tip=(.465, -.06, .42),
                              Thigh=(.10, .02, .28), Calf=(.11, .02, .16), Foot=(.11, .01, .05), Toe=(.11, -.09, .02))),
    'rabbit': dict(file='karts.blend', size=1.36, hip=(0, -.02, .50), nod=8, lean=-30,
                   eyes=((-.106, .970, .043, .042, -.062), (.112, .970, .043, .042, -.062)), jaw=(-.184, .96, 20),
                   shapes=((.10, 1.02, .07, (0, .035), (0, 0)), (.065, .99, .045, (0, .02), (0, -.012)), (.14, .885, .05, (0, .025), (0, -.01))),
                   ear=(lambda x, z: smooth(z, 1.17, 1.36), (.10, -.16, 1.17))),
    'bull': dict(file='karts.blend', size=1.46, hip=(0, .04, .68), nod=2, lean=0,
                 eyes=((-.053, 1.431, .025, .018, -.03), (.055, 1.431, .025, .018, -.03)), jaw=(-.025, 1.403, 24),
                 shapes=((.05, 1.45, .035, (0, .018), (0, 0)), (.025, 1.438, .025, (0, .008), (0, -.008)), (.04, 1.30, .025, (.006, .014), (0, -.006))),
                 ear=(lambda x, z: smooth(x, .105, .14) * smooth(z, 1.37, 1.39) * (1 - smooth(z, 1.465, 1.48)), (.11, .02, 1.44))),
    'hippo': dict(file='hippo.blend', root='hippo', size=1.5, hip=(0, .12, .40), nod=-2, lean=4, center=.0145, skip='Object_2', refine=True,
                  eyes=((-.0905, 1.069, .024, .024, -.045), (.0895, 1.069, .024, .024, -.045)), jaw=(-.10, .90, 14), rest=-13, rigid=(.74, .25),
                  jaw_line=lambda x, y, z: (z < .906 + (-.122 - y) * .12) * smooth(-y, .06, .15),
                  shapes=((.13, .91, .06, (0, .02), (0, -.01)),),
                  joints=dict(Hips=(0, .12, .40), Spine=(0, .13, .54), Chest=(0, .13, .68), Neck=(0, .11, .84), Head=(0, .05, .92), Crown=(0, -.02, 1.16),
                              UpperArm=(.19, .12, .82), Forearm=(.38, .13, .815), Hand=(.545, .13, .81), Tip=(.63, .13, .81),
                              Thigh=(.10, .13, .36), Calf=(.11, .13, .21), Foot=(.11, .13, .07), Toe=(.11, .02, .03))),
    'croc': dict(file='karts.blend', size=1.44, hip=(0, .03, .66), nod=-4, lean=0,
                 eyes=((.05, 1.395, .017, .015, -.03),), cut=dict(front=(-.28, 1.305), corner=(-.165, 1.36)), jaw=(-.165, 1.36, 20),
                 shapes=((.05, 1.42, .04, (0, .012), (0, -.012)), (.12, 1.33, .035, (0, .012), (0, -.004)))),
    'jesus': dict(file='jesus.blend', size=1.42, hip=(0, -.06, .90), nod=2, lean=4, center=0, palm=(0, -.68, .73), hull=((-1.3, -.2), (.12, .40)), atlas='ready', mid=-.0217, tris=36000,
                  eyes=((-.0508, 1.6471, .0112, .0050, -.021), (.0054, 1.6481, .0112, .0050, -.021)), floor=.34, shin=-.12,
                  shapes=((.026, 1.664, .018, (0, .003), (-.002, -.005)), (.026, 1.565, .014, (.002, .005), (0, -.003))),
                  joints=dict(Hips=(0, .02, .92), Spine=(0, .01, 1.05), Chest=(0, .02, 1.20), Neck=(-.01, .04, 1.46), Head=(-.015, .03, 1.53), Crown=(-.02, .02, 1.75),
                              UpperArm=(.17, .04, 1.39), Forearm=(.28, .02, 1.14), Hand=(.335, -.19, .975), Tip=(.345, -.31, .82),
                              Thigh=(.10, 0, .90), Calf=(.11, -.03, .50), Foot=(.11, 0, .12), Toe=(.12, -.14, .07))),
    'hanoman': dict(file='spirits.blend', size=1.50, hip=(0, -.43, .82), nod=2, lean=4, center=2.6, atlas='keep', skip=('Halo', 'Gada'), rigid=(1.28, .3), front=-.5, tris=30000, curl=True,
                    eyes=((-.029, 1.430, .013, .008, -.022), (.029, 1.430, .013, .008, -.022)),
                    shapes=((.028, 1.448, .018, (0, .005), (-.002, -.006)), (.022, 1.378, .015, (.004, .007), (0, -.005))), tail=((0, -.33, .86), (0, -.25, 1.05)),
                    joints=dict(Hips=(0, -.46, .85), Spine=(0, -.47, .95), Chest=(0, -.47, 1.08), Neck=(0, -.41, 1.26), Head=(0, -.44, 1.31), Crown=(0, -.42, 1.65),
                                UpperArm=(.22, -.42, 1.20), Forearm=(.40, -.43, 1.05), Hand=(.52, -.48, .95), Tip=(.60, -.52, .82),
                                Thigh=(.10, -.45, .80), Calf=(.13, -.42, .38), Foot=(.14, -.40, .10), Toe=(.14, -.52, .03))),
    'baphomet': dict(file='spirits.blend', size=1.30, hip=(0, .12, 1.05), nod=-6, lean=4, center=5.2, atlas='keep', tris=34000,
                     eyes=((-.045, 1.796, .014, .010, -.03), (.045, 1.796, .014, .010, -.03)),
                     joints=dict(Hips=(0, .10, 1.10), Spine=(0, .10, 1.22), Chest=(0, .08, 1.38), Neck=(0, .11, 1.62), Head=(0, .06, 1.70), Crown=(0, .06, 1.98),
                                 UpperArm=(.25, .15, 1.62), Forearm=(.38, .19, 1.40), Hand=(.52, .17, 1.25), Tip=(.62, .13, 1.05),
                                 Thigh=(.12, .09, 1.05), Calf=(.18, .13, .62), Foot=(.20, .17, .20), Toe=(.20, 0, .04))),
    'anubis': dict(file='spirits.blend', size=1.26, hip=(0, .03, 1.06), nod=2, floor=.36, shin=-.2, lean=6, center=7.8, atlas='project', rigid=(1.60, .3),
                   eyes=((-.049, 1.876, .019, .013, .04), (.049, 1.876, .019, .013, .04)), tail=((0, .15, 1.05), (0, .25, .80)),
                   shapes=((.035, 1.80, .03, (.003, .010), (0, -.004)), (.05, 1.905, .025, (0, .006), (-.003, -.008))),
                   joints=dict(Hips=(0, .02, 1.10), Spine=(0, -.01, 1.20), Chest=(0, -.07, 1.38), Neck=(0, -.02, 1.62), Head=(0, -.06, 1.70), Crown=(0, -.10, 1.98),
                               UpperArm=(.22, 0, 1.63), Forearm=(.50, .015, 1.48), Hand=(.78, -.035, 1.37), Tip=(.95, -.035, 1.35),
                               Thigh=(.10, -.02, 1.05), Calf=(.12, -.05, .50), Foot=(.10, -.01, .17), Toe=(.10, -.14, .03))),
    'reaper': dict(file='spirits.blend', size=1.46, hull=((-1.3, -.2), (.24, .32)), hip=(0, .02, .92), nod=4, floor=.36, shin=-.15, loose=True, lean=6, center=10.4, atlas='keep', rigid=(1.43, .2), eyes=(), jaw=(0, 1.54, 16),
                   jaw_line=lambda x, y, z: (z < 1.5205) * (z > 1.481) * (np.abs(x) < .055) * (y < .02),
                   joints=dict(Hips=(0, 0, .95), Spine=(0, 0, 1.05), Chest=(0, 0, 1.20), Neck=(0, 0, 1.42), Head=(0, .02, 1.48), Crown=(0, .02, 1.68),
                               UpperArm=(.18, .015, 1.38), Forearm=(.45, .02, 1.37), Hand=(.80, -.10, 1.37), Tip=(.98, -.15, 1.37),
                               Thigh=(.10, 0, .93), Calf=(.10, 0, .50), Foot=(.10, .03, .10), Toe=(.10, -.08, .03))),
}
BONES = {'Hips': None, 'Spine': 'Hips', 'Chest': 'Spine', 'Neck': 'Chest', 'Head': 'Neck', 'EarL': 'Head', 'EarR': 'Head', 'Tail': 'Hips',
         **{f'{part}{s}': f'{up}{s if up != "Chest" else ""}' for s in 'LR' for part, up in (('UpperArm', 'Chest'), ('Forearm', 'UpperArm'), ('Hand', 'Forearm'))}}
FINGERS = ('Index', 'Mid', 'Ring', 'Pinky')
SHAPES = ('Blink', 'Open', 'Happy', 'Angry')
SIDES = (('L', 1), ('R', -1))

what, shot = sys.argv[-2:]
cfg = DRIVERS[what]
out = CARS + what
os.makedirs(out, exist_ok=True)
kart = json.load(open(f'{CARS}kart_{what}/kart_{what}.json'))
seat, hip = Vector(kart['seat']), Vector(cfg['hip'])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
objs = append(cfg['file'])
root = next(o for o in objs if o.name == cfg.get('root', what))


def canon(bone):
    """Which shared bone a Character Creator bone belongs to."""
    n = bone.name
    s = 'L' if '_L_' in n else 'R' if '_R_' in n else ''
    for keys, to in ((('Toe', 'Thigh', 'Calf', 'Foot', 'Knee'), 'Hips'), (('Hand', 'Thumb') + FINGERS, 'Hand' + s), (('Forearm', 'Elbow'), 'Forearm' + s), (('Upperarm',), 'UpperArm' + s),
                     (('Head', 'Jaw', 'Eye', 'Tongue', 'Teeth', 'Facial'), 'Head'), (('Neck',), 'Neck'), (('Clavicle', 'Breast', 'Spine02', 'Ribs'), 'Chest'), (('Waist', 'Spine01'), 'Spine')):
        if any(k in n for k in keys):
            return to
    return canon(bone.parent) if bone.parent else 'Hips'


def build_rig(o):
    """Skeleton for a character that came without one, weighted by bone heat, or by distance for loose cloth."""
    j = cfg['joints']
    arm = bpy.data.objects.new('Built', bpy.data.armatures.new('Built'))
    scene.collection.objects.link(arm)
    select([arm])
    bpy.ops.object.mode_set(mode='EDIT')

    def bone(name, a, b, parent=None):
        e = arm.data.edit_bones.new(name)
        e.head, e.tail, e.parent = a, b, arm.data.edit_bones[parent] if parent else None
    spine = ('Hips', 'Spine', 'Chest', 'Neck', 'Head', 'Crown')
    for i in range(5):
        bone(spine[i], j[spine[i]], j[spine[i + 1]], spine[i - 1] if i else None)
    if 'tail' in cfg:
        bone('Tail', *cfg['tail'], 'Hips')
    for s, x in SIDES:
        for chain, up in ((('UpperArm', 'Forearm', 'Hand', 'Tip'), 'Chest'), (('Thigh', 'Calf', 'Foot', 'Toe'), 'Hips')):
            at = [Vector((j[c][0] * x, *j[c][1:])) for c in chain]
            for i in range(3):
                bone(chain[i] + s, at[i], at[i + 1], chain[i - 1] + s if i else up)
    bpy.ops.object.mode_set(mode='OBJECT')
    if cfg.get('loose'):
        near_weights(o, arm)
    else:
        heat_weights(o, arm)
    if 'rigid' in cfg:                         # hats, eyes and teeth are loose shells above the collar
        rigid_head(o, *cfg['rigid'])
    o.modifiers.new('rig', 'ARMATURE').object = arm
    return arm


def heat_weights(o, arm):
    """Bone heat on a watertight copy."""
    shell = o.copy()
    shell.data = o.data.copy()
    scene.collection.objects.link(shell)
    apply_modifier(shell, 'REMESH', mode='VOXEL', voxel_size=.011)
    if 'atlas' in cfg:                         # hollow cloth leaves loose bubbles that no bone can heat
        select([shell])
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.separate(type='LOOSE')
        bpy.ops.object.mode_set(mode='OBJECT')
        pieces = sorted(bpy.context.selected_objects, key=lambda p: -len(p.data.vertices))
        shell = pieces[0]
        for p in pieces[1:]:
            bpy.data.objects.remove(p)
    select([shell, arm])
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    for g in shell.vertex_groups:
        o.vertex_groups.new(name=g.name)
    apply_modifier(o, 'DATA_TRANSFER', object=shell, use_vert_data=True, data_types_verts={'VGROUP_WEIGHTS'}, vert_mapping='POLYINTERP_NEAREST')
    bpy.data.objects.remove(shell)


def near_weights(o, arm):
    """Weights by distance to each bone, for wide sleeves and thin hands that bone heat cannot solve."""
    v, near = coords(o), []
    for b in arm.data.bones:
        a, d = np.array(b.head_local), np.array(b.tail_local - b.head_local)
        t = np.clip((v - a) @ d / (d @ d), 0, 1)
        near.append(np.linalg.norm(v - a - t[:, None] * d, axis=1))
    w = 1 / np.maximum(np.array(near).T, .01) ** 5
    w /= w.sum(1, keepdims=True)
    for i, b in enumerate(arm.data.bones):
        g = o.vertex_groups.new(name=b.name)
        for k in np.nonzero(w[:, i] > .01)[0]:
            g.add([int(k)], float(w[k, i]), 'REPLACE')


def rigid_head(o, floor, half):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    seen, head = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        stack, shell = [v], []
        seen.add(v)
        while stack:
            a = stack.pop()
            shell.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen:
                    seen.add(b)
                    stack.append(b)
        if min(a.co.z for a in shell) > floor and max(abs(a.co.x) for a in shell) < half:
            head += [a.index for a in shell]
    bm.free()
    for g in o.vertex_groups:
        g.remove(head)
    o.vertex_groups['Head'].add(head, 1, 'REPLACE')


class Pose:
    """Turns bones in world space."""
    def __init__(self, arm):
        self.arm = arm
        names = [b.name for b in arm.pose.bones if 'scaleComp' not in b.name]
        self.first = lambda *keys: next((n for n in names if all(k in n for k in keys)), None)

    def bone(self, part, s=''):
        built = f'{part}{s}'
        if built in self.arm.pose.bones:
            return built
        cc = {'Spine': 'Spine01', 'Chest': 'Spine02', 'Neck': 'Neck', 'Head': '_Head_', 'UpperArm': 'Upperarm'}.get(part, part)
        return self.first(f'_{s}_{cc}_') if s else self.first(cc)

    def at(self, name):
        return self.arm.matrix_world @ self.arm.pose.bones[name].head

    def turn(self, name, q):
        pb, aw = self.arm.pose.bones[name], self.arm.matrix_world
        h = aw @ pb.head
        pb.matrix = aw.inverted() @ Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ aw @ pb.matrix
        bpy.context.view_layer.update()

    def aim(self, name, child, to):
        self.turn(name, (self.at(child) - self.at(name)).rotation_difference(to))


def frame(f, p):
    f = f.normalized()
    p = (p - f * p.dot(f)).normalized()
    return Matrix((f, p, f.cross(p))).transposed()


def sit(pose):
    """Legs forward, hands closed around the wheel at a quarter to three."""
    b = pose.bone
    pose.turn(b('Spine'), Quaternion((1, 0, 0), math.radians(cfg['lean'])))
    pose.turn(b('Head'), Quaternion((1, 0, 0), math.radians(cfg['nod'])))
    n, center, r = Vector(kart['steer']['normal']), Vector(kart['steer']['center']), kart['steer']['radius']
    up = n.cross(Vector((1, 0, 0)))
    up *= math.copysign(1, up.z)
    for s, x in SIDES:
        thigh, calf, foot, upper, fore, hand = (b(p, s) for p in ('Thigh', 'Calf', 'Foot', 'UpperArm', 'Forearm', 'Hand'))
        pose.aim(thigh, calf, Vector((x * .30, -1, .10)))
        pose.aim(calf, foot, Vector((-x * .08, -1, cfg.get('shin', -.50))))
        knuckle = pose.first(f'_{s}_Mid1')
        tip = pose.at(knuckle) if knuckle else pose.arm.matrix_world @ pose.arm.pose.bones[hand].tail
        length = (tip - pose.at(hand)).length
        fingers = (-n * .8 + up * .45 + Vector((-x * .35, 0, 0))).normalized()
        palm = Vector((-x, 0, 0)) - n * .25
        rim = center + Vector((x * r * .98, 0, 0)) + up * r * .12
        wrist = hip + (rim - seat) / cfg['size'] - fingers * length * .8 - palm.normalized() * length * (.32 if knuckle else 0 if 'palm' in cfg else .2)
        a, e, w = pose.at(upper), pose.at(fore), pose.at(hand)
        l1, l2 = (e - a).length, (w - e).length
        d = wrist - a
        print('REACH', what, s, round(d.length / (l1 + l2), 2))
        reach = min(d.length, (l1 + l2) * .985)
        d.normalize()
        along = (l1 * l1 - l2 * l2 + reach * reach) / (2 * reach)
        pole = Vector((x * .9, .1, -.6))
        pole = (pole - d * pole.dot(d)).normalized()
        elbow = a + d * along + pole * math.sqrt(max(l1 * l1 - along * along, 0))
        pose.aim(upper, fore, elbow - a)
        pose.aim(fore, hand, a + d * reach - elbow)
        if not knuckle:
            tail = pose.arm.matrix_world @ pose.arm.pose.bones[hand].tail
            if 'palm' in cfg:
                pb = pose.arm.pose.bones[hand]
                faces = pb.matrix.to_3x3() @ pb.bone.matrix_local.to_3x3().inverted() @ Vector((cfg['palm'][0] * x, *cfg['palm'][1:]))
                pose.turn(hand, (frame(fingers, palm) @ frame(tail - pose.at(hand), faces).transposed()).to_quaternion())
            else:
                pose.turn(hand, (tail - pose.at(hand)).rotation_difference(fingers))
            continue
        now = pose.at(knuckle) - pose.at(hand)
        thumb = pose.at(pose.first(f'_{s}_Index1')) - pose.at(knuckle)
        pose.turn(hand, (frame(fingers, palm) @ frame(now, now.cross(thumb) * x).transposed()).to_quaternion())
        axis = fingers.cross(palm)
        for f in FINGERS:
            for i, angle in ((1, 50), (2, 70), (3, 45)):
                joint = pose.first(f'_{s}_{f}{i}')
                if joint:
                    pose.turn(joint, Quaternion(axis, math.radians(angle)))
        for i, angle in ((2, 25), (3, 35)):
            pose.turn(pose.first(f'_{s}_Thumb{i}'), Quaternion(axis, math.radians(angle)))


def weights(o, canon_of):
    """Vertex weights summed onto the shared bones, plus the jaw's own weight."""
    names = list(BONES)
    group = {g.index: canon_of(g.name) for g in o.vertex_groups}
    jaws = {g.index for g in o.vertex_groups if any(k in g.name for k in ('JawRoot', 'Tongue', 'Teeth02'))}
    w, jaw = np.zeros((len(o.data.vertices), len(names)), 'f'), np.zeros(len(o.data.vertices), 'f')
    for v in o.data.vertices:
        for g in v.groups:
            w[v.index, names.index(group[g.group])] += g.weight
            if g.group in jaws:
                jaw[v.index] += g.weight
    total = w.sum(1)
    w[total < 1e-4, names.index('Hips')] = 1
    total = np.maximum(w.sum(1), 1e-6)
    return w / total[:, None], jaw / total


def cut_mouth(o, to_head):
    """Slices a closed snout along the tooth line. Returns the jaw weight of every vertex."""
    (y0, z0), (y1, z1) = cfg['cut']['front'], cfg['cut']['corner']
    slope = (z1 - z0) / (y1 - y0)
    height = lambda h: h.z - (z0 + (h.y - y0) * slope)
    inv = to_head.inverted()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    near = lambda v: (h := to_head @ v.co).y < y1 and abs(height(h)) < .12 and abs(h.x) < .2
    faces = [f for f in bm.faces if all(near(v) for v in f.verts)]
    geom = list({e for f in faces for e in f.edges} | {v for f in faces for v in f.verts}) + faces
    res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=inv @ Vector((0, y0, z0)), plane_no=(inv.to_3x3() @ Vector((0, -slope, 1))).normalized())
    bmesh.ops.split_edges(bm, edges=[g for g in res['geom_cut'] if isinstance(g, bmesh.types.BMEdge)])
    bm.verts.ensure_lookup_table()
    jaw = np.zeros(len(bm.verts), 'f')
    for v in bm.verts:
        h = to_head @ v.co
        if h.y > y1 + .09 or abs(height(h)) > .16 or not v.link_faces:
            continue
        below = np.mean([height(to_head @ f.calc_center_median()) for f in v.link_faces]) < 0
        jaw[v.index] = below * float(1 - smooth(h.y, y1 - .02, y1 + .07))
    bm.to_mesh(o.data)
    bm.free()
    return jaw


def set_groups(o, w, jaw):
    o.vertex_groups.clear()
    for i, n in enumerate(BONES):
        g = o.vertex_groups.new(name=n)
        for v in np.nonzero(w[:, i] > .004)[0]:
            g.add([int(v)], float(w[v, i]), 'REPLACE')
    g = o.vertex_groups.new(name='Jaw')
    for v in np.nonzero(jaw > .004)[0]:
        g.add([int(v)], float(jaw[v]), 'REPLACE')


def get_group(o, name):
    i, out = o.vertex_groups[name].index, np.zeros(len(o.data.vertices), 'f')
    for v in o.data.vertices:
        for g in v.groups:
            if g.group == i:
                out[v.index] = g.weight
    return out


def swatches(o, material):
    """Two UV spots no face uses, for the mouth and tongue colours."""
    n, uv = 128, o.data.uv_layers.active.data
    used = np.zeros((n + 2, n + 2), bool)
    for p in o.data.polygons:
        if p.material_index == material:
            c = np.array([uv[i].uv for i in p.loop_indices]) % 1 * n
            a, b = np.floor(c.min(0)).astype(int), np.ceil(c.max(0)).astype(int)
            used[a[0]:b[0] + 1, a[1]:b[1] + 1] = True
    free = [(x, y) for x in range(1, n - 3, 3) for y in range(1, n - 3, 3) if not used[x - 1:x + 4, y - 1:y + 4].any()]
    print('FREE', what, len(free))
    return [((x + 1.5) / n, (y + 1.5) / n) for x, y in (free[0], free[-1])]


class Face:
    """Builds the face shapes in head space, where the character still looks straight along -Y."""
    def __init__(self, o, to_head):
        self.o, self.to_head = o, to_head
        self.v = np.array([to_head @ v.co for v in o.data.vertices], 'f')
        head = get_group(o, 'Head') + (get_group(o, 'EarL') + get_group(o, 'EarR'))
        self.head, self.jaw = head, get_group(o, 'Jaw')
        polys = [p for p in o.data.polygons if all(head[i] > .6 for i in p.vertices)]
        self.polys = polys
        self.tree = BVHTree.FromPolygons([Vector(v) for v in self.v.tolist()], [list(p.vertices) for p in polys])
        self.keys = {k: self.v.copy() for k in SHAPES}
        self.patches = []

    def hit(self, x, z, lift):
        """Surface point seen from the front, lifted off the skin."""
        p, n, i, _ = self.tree.ray_cast(Vector((x, -3, z)), Vector((0, 1, 0)))
        if p is None:
            p, n, i, _ = self.tree.find_nearest(Vector((x, self.last, z)))
        self.last = p.y
        return p + n * lift, n, i

    def skin(self, x, z):
        """UV and material of the skin at a point."""
        p, _, i = self.hit(x, z, 0)
        poly, uv = self.polys[i], self.o.data.uv_layers.active.data
        near = min(poly.loop_indices, key=lambda l: (Vector(self.v[self.o.data.loops[l].vertex_index].tolist()) - p).length)
        return tuple(uv[near].uv), poly.material_index

    def dome(self, x, z, rx, rz):
        """Smooth surface over an eye or mouth: (x, z, lift) to point and normal. Ignores lashes, lids and brows."""
        middle = self.hit(x, z, 0)[0].y
        rows = []
        for a in np.linspace(-1, 1, 15):
            for b in np.linspace(-1, 1, 15):
                if a * a + b * b < .5 and abs((y := self.hit(x + a * rx, z + b * rz, 0)[0].y) - middle) < min(rx, rz) * .9:
                    rows.append((a, b, y))
        a, b, y = np.array(rows).T
        terms = lambda a, b: np.array([np.ones_like(a), a, b, a * a, b * b, a * b])
        k = np.linalg.lstsq(terms(a, b).T, y, rcond=None)[0]
        k[3:5] = np.maximum(k[3:5], .08 * min(rx, rz))
        k[0] += np.percentile(y - k @ terms(a, b), 15)

        def surface(px, pz, lift):
            a, b = (px - x) / rx, (pz - z) / rz
            n = Vector(((k[1] + 2 * k[3] * a + k[5] * b) / rx, -1, (k[2] + 2 * k[4] * b + k[5] * a) / rz)).normalized()
            return Vector((px, float(k @ terms(a, b)), pz)) + n * lift, n
        return surface

    def patch(self, surface, cols, rows, spot, material, rest, **shapes):
        """A small sheet over the skin. rest and shapes map (u, v) to (x, z, lift)."""
        grid = [(c / (cols - 1) * 2 - 1, r / (rows - 1)) for r in range(rows) for c in range(cols)]
        place = {k: [surface(*f(u, v)) for u, v in grid] for k, f in dict(rest=rest, **shapes).items()}
        faces = [(r * cols + c, (r + 1) * cols + c, (r + 1) * cols + c + 1, r * cols + c + 1) for r in range(rows - 1) for c in range(cols - 1)]
        show = next(iter(shapes))
        a, b, c = (place[show][i][0] for i in faces[len(faces) // 2][:3])
        if (b - a).cross(c - a).y > 0:
            faces = [f[::-1] for f in faces]
        self.patches.append(dict(pos={k: [p for p, _ in place[k]] for k in place}, normal=[n for _, n in place[show]], faces=faces, uv=spot, material=material, jaw=False))

    def eyes(self):
        for x, z, rx, rz, dz in cfg['eyes']:
            spot, mat = self.skin(x, z + dz)
            side = math.copysign(1, x)
            over = self.dome(x, z, rx, rz)
            edge = lambda u: rz * 1.12 * math.sqrt(max(1 - u * u, 0))
            lid = lambda cover, sign: lambda u, v: (x + rx * 1.12 * u, z + sign * (edge(u) - 2 * edge(u) * v * cover(u)), .003)
            hidden = lambda sign: lambda u, v: (x + rx * 1.12 * u, z + sign * edge(u), -.012)
            self.patch(over, 13, 8, spot, mat, hidden(1), Blink=lid(lambda u: 1, 1), Angry=lid(lambda u: .20 + .28 * (1 - side * u) / 2, 1))
            self.patch(over, 13, 5, spot, mat, hidden(-1), Happy=lid(lambda u: .34, -1))

    def painted_mouth(self, spots, material):
        m = cfg['mouth']
        low = lambda u: m['depth'] * max(1 - u * u, 0) ** .6
        over = self.dome(0, m['z'] - m['depth'] * .4, m['half'] * 1.1, m['depth'] * .7)
        closed = lambda u, v: (u * m['half'], m['z'], -.012)
        self.patch(over, 13, 8, spots[0], material, closed, Open=lambda u, v: (u * m['half'], m['z'] + .01 * u * u - low(u) * v, .009))
        self.patch(over, 9, 5, spots[1], material, closed, Open=lambda u, v: (u * m['half'] * .62, m['z'] - .036 - (low(u * .62) * .93 - .036) * v, .012))

    def mouth_sheets(self, spots, material):
        """Dark roof and floor behind the tooth line, hinged at the corner."""
        (y0, z0), (y1, z1) = cfg['cut']['front'], cfg['cut']['corner']
        along = Vector((0, y0 - y1, z0 - z1)).normalized()
        hinge = Vector((0, y1 + .01, z1))
        for up in (1, -1):
            origin, ring = hinge + along * .02, []
            for i in range(17):
                a = math.pi * (i / 16 - .5)
                d = along * math.cos(a) + Vector((math.sin(a), 0, 0))
                far, start = None, origin.copy()
                while (h := self.tree.ray_cast(start, d, .4))[0] is not None:
                    far, start = h[0], h[0] + d * .002
                ring.append(origin + d * ((far - origin).length * .95 if far else .05) + Vector((0, 0, up * .0015)))
            n = Vector((0, 0, -up))
            faces = [(0, i + 1, i + 2) if up > 0 else (0, i + 2, i + 1) for i in range(16)]
            self.patches.append(dict(pos=dict(rest=[hinge] + ring), normal=[n] * 18, faces=faces, uv=spots[0], material=material, jaw=up < 0))

    def finish(self):
        """Joins the sheets to the head and writes shape keys and normals."""
        o, me = self.o, self.o.data
        select([o])
        bpy.ops.object.shade_smooth()
        normals = [Vector(n.vector) for n in me.vertex_normals]
        hinge = np.array((0, *cfg['jaw'][:2]), 'f') if 'jaw' in cfg else None
        swing = lambda v, w: bend(v, w, hinge, (1, 0, 0), math.radians(cfg['jaw'][2])) if hinge is not None else v
        self.keys['Open'] = swing(self.keys['Open'], self.jaw)
        for x, z, r, happy, angry in cfg.get('shapes', ()):
            for s in (1, -1):
                near = np.exp(-((self.v[:, 0] - cfg.get('mid', 0) - x * s) ** 2 + (self.v[:, 2] - z) ** 2) / (r * r) * 1.5) * (self.head > .6) * (1 - smooth(self.v[:, 1], cfg.get('front', 0), .1))
                for key, (dx, dz) in (('Happy', happy), ('Angry', angry)):
                    self.keys[key][:, 0] += near * dx * s
                    self.keys[key][:, 2] += near * dz
        back, turn = self.to_head.inverted(), self.to_head.inverted().to_3x3()
        added = []
        for i, p in enumerate(self.patches):
            m = bpy.data.meshes.new(f'patch{i}')
            m.from_pydata([back @ v for v in p['pos']['rest']], [], p['faces'])
            m.uv_layers.new(name=me.uv_layers.active.name).data.foreach_set('uv', np.tile(np.array(p['uv'], 'f'), len(m.loops)))
            for mat in me.materials:
                m.materials.append(mat)
            m.polygons.foreach_set('material_index', np.full(len(m.polygons), p['material'], 'i'))
            po = bpy.data.objects.new(m.name, m)
            scene.collection.objects.link(po)
            po.vertex_groups.new(name='Head').add(range(len(m.vertices)), 1, 'REPLACE')
            added.append(po)
            normals += [(turn @ n).normalized() for n in p['normal']]
            rest = np.array(p['pos']['rest'], 'f')
            for k in SHAPES:
                pos = np.array(p['pos'][k], 'f') if k in p['pos'] else rest
                if k == 'Open' and p['jaw']:
                    pos = swing(rest, np.ones(len(rest), 'f'))
                self.keys[k] = np.concatenate([self.keys[k], pos])
        join([o] + added, o.name)
        bpy.ops.object.shade_smooth()
        o.data.normals_split_custom_set_from_vertices(normals)
        o.shape_key_add(name='Basis')
        m = np.array(back)
        for k in SHAPES:
            key = o.shape_key_add(name=k)
            key.data.foreach_set('co', (self.keys[k] @ m[:3, :3].T + m[:3, 3]).astype('f').ravel())
            key.value = 0


def curl_tail(o):
    """Bends a tail that was modelled straight back into a rising S."""
    v, (_, y0, z0) = coords(o), cfg['tail'][0]
    on = (v[:, 1] > y0 + .02) & (np.abs(v[:, 0]) < .1) & (np.abs(v[:, 2] - z0) < .08)
    t = np.linspace(0, 1, 200)
    a = np.radians(np.interp(t, (0, .15, .45, .8, 1), (30, 75, 105, 60, 10)))
    y, z = (np.cumsum(f(a)) * t[1] for f in (np.cos, np.sin))
    s, up = v[on, 1] - y0, v[on, 2] - z0
    tilt = np.interp(s, t, a)
    v[on, 1], v[on, 2] = y0 + np.interp(s, t, y) - up * np.sin(tilt), z0 + np.interp(s, t, z) + up * np.cos(tilt)
    set_coords(o, v)


def close_hands(o):
    """Curls the fingers of open hands around a rim lying across the palm."""
    v = coords(o)
    for s, x in SIDES:
        wrist, tip, palm = (Vector((p[0] * x, *p[1:])) for p in (cfg['joints']['Hand'], cfg['joints']['Tip'], cfg['palm']))
        along = tip - wrist
        for at, angle in ((.50, 55), (.70, 60), (.84, 35)):
            t = (v - wrist) @ along / along.length_squared
            near = np.linalg.norm(v - wrist - t[:, None] * along, axis=1) < .10
            v = bend(v, smooth(t, at - .06, at + .06) * near, np.array(wrist + along * at), along.cross(palm).normalized(), math.radians(angle))
    set_coords(o, v)


def atlas(o):
    """Replaces the source materials with one baked set."""
    name = f'{what}_Skin0'
    bake(o, out, name, cfg['atlas'])
    m = textured(name, f'{out}/{name}_baseColor.png')
    for kind in ('normal', 'metallicRoughness'):
        m.node_tree.nodes.new('ShaderNodeTexImage').image = bpy.data.images.load(f'{out}/{name}_{kind}.png')
    o.data.materials.clear()
    o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index', np.zeros(len(o.data.polygons), 'i'))


def rigid_fit(a, b):
    """The rotation and shift that best carry points a onto b."""
    ca, cb = a.mean(0), b.mean(0)
    u, _, vt = np.linalg.svd((a - ca).T @ (b - cb))
    r = vt.T @ np.diag((1, 1, np.sign(np.linalg.det(vt.T @ u.T)))) @ u.T
    print('HEADFIT', what, 'worst', round(float(np.abs((a - ca) @ r.T + cb - b).max()), 4))
    m = Matrix(r.tolist()).to_4x4()
    m.translation = Vector((cb - r @ ca).tolist())
    return m


# Rest pose, posed copy, then everything moves into kart space.
meshes = [o for o in root.children_recursive if o.type == 'MESH' and o.data.polygons and not o.name.startswith(cfg.get('skip', '#'))]
arm = next((o for o in root.children_recursive if o.type == 'ARMATURE'), None)
middle = Vector((cfg.get('center', root.location.x), 0, 0))
if arm:
    arm.animation_data_clear()
    arm.data.pose_position = 'POSE'
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    top = arm
    while top.parent:
        top = top.parent
    top.location -= middle
    bpy.context.view_layer.update()
    canon_of = {b.name: canon(b) for b in arm.data.bones}.__getitem__
else:
    meshes = flatten(meshes, middle)
    for m in meshes:                           # joining matches UV layers by name
        for uv in m.data.uv_layers[:1]:
            uv.name = 'UVMap'
    solid = join(meshes, 'Solid')
    select([solid])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=1e-4)
    bpy.ops.object.mode_set(mode='OBJECT')
    if 'atlas' in cfg:
        reduce(solid, 120000)
        atlas(solid)
    if cfg.get('curl'):
        curl_tail(solid)
    if 'palm' in cfg:
        close_hands(solid)
    if cfg.get('refine'):
        apply_modifier(solid, 'SUBSURF', levels=1)
    arm, meshes = build_rig(solid), [solid]
    canon_of = lambda n: n if n in BONES else 'Hips'
pose = Pose(arm)
rest = coords(join(flatten(meshes, Vector()), 'Rest'))
sit(pose)
seated = Matrix.Translation(seat) @ Matrix.Scale(cfg['size'], 4) @ Matrix.Translation(-hip)
o = join(flatten(meshes, Vector()), 'Driver')
w, jaw = weights(o, canon_of)
head = list(BONES).index('Head')
rigid = w[:, head] > .98
from_head = seated @ rigid_fit(rest[rigid], coords(o)[rigid])
joints = {n: seated @ pose.at(pose.bone(n)) for n in ('Spine', 'Chest', 'Neck', 'Head')}
joints['Hips'] = seat
for s, x in SIDES:
    for p in ('UpperArm', 'Forearm', 'Hand'):
        joints[p + s] = seated @ pose.at(pose.bone(p, s))
    if 'ear' in cfg:
        e = cfg['ear'][1]
        joints['Ear' + s] = from_head @ Vector((e[0] * x, *e[1:]))
if 'tail' in cfg:
    joints['Tail'] = seated @ Vector(cfg['tail'][0])

o.data.transform(seated)
if 'floor' in cfg:                             # robes stay inside the kart
    v = coords(o)
    low = v[:, 2] < cfg['floor']
    v[low, 2] = cfg['floor'] + (v[low, 2] - cfg['floor']) * .08
    if 'hull' in cfg:
        most = np.where(v[:, 2] < .66, np.interp(v[:, 1], *cfg['hull']), 9)
        v[:, 0] = np.sign(v[:, 0]) * np.where(np.abs(v[:, 0]) > most, most + (np.abs(v[:, 0]) - most) * .08, np.abs(v[:, 0]))
    set_coords(o, v)
to_head = from_head.inverted()
if 'cut' in cfg:
    jaw = cut_mouth(o, to_head)
    w, _ = weights(o, canon_of)
v = np.array([to_head @ p.co for p in o.data.vertices], 'f')
if 'ear' in cfg:
    e = cfg['ear'][0](np.abs(v[:, 0]), v[:, 2]) * w[:, head]
    for s, x in SIDES:
        mine = e * (v[:, 0] * x > 0)
        w[:, list(BONES).index('Ear' + s)] = mine
        w[:, head] -= mine
if 'jaw_line' in cfg:
    jaw = cfg['jaw_line'](v[:, 0], v[:, 1], v[:, 2]) * w[:, head]
    m = np.array(from_head)
    v = bend(v, jaw, np.array((0, *cfg['jaw'][:2]), 'f'), (1, 0, 0), math.radians(cfg.get('rest', 0)))
    set_coords(o, v @ m[:3, :3].T + m[:3, 3])
set_groups(o, w, jaw)

for m in {m for m in o.data.materials}:        # one slot per material
    first = o.data.materials.find(m.name)
    for p in o.data.polygons:
        if o.data.materials[p.material_index] == m:
            p.material_index = first
info, maps = dict(name=what, materials=[]), []
for i, m in enumerate(o.data.materials):
    m.name = f'{what}_Skin{i}'
    files = {}
    for n in m.node_tree.nodes:
        kind = n.type == 'TEX_IMAGE' and n.image and next((k for k in ('baseColor', 'normal', 'metallicRoughness') if k in n.image.name), None)
        if kind:
            files[kind] = f'{m.name}_{kind}.png'
            maps.append([i, kind, pixels(n.image), n.image.size[:], f'{out}/{files[kind]}'])
    info['materials'].append(dict(name=m.name, maps=files))

done = lods(o, cfg.get('tris', 24000), 5000)
face = Face(done[0], to_head)
face.eyes()
if 'mouth' in cfg or 'cut' in cfg:
    slot = face.skin(0, (cfg['mouth']['z'] if 'mouth' in cfg else cfg['cut']['front'][1] + .02))[1]
    spots = swatches(done[0], slot)
    (face.painted_mouth if 'mouth' in cfg else face.mouth_sheets)(spots, slot)
    for i, kind, px, (tw, th), _ in maps:
        if i == slot:
            for (u, t), color in ((spots[1], (.75, .22, .22)), (spots[0], (.23, .02, .025))):
                box = np.s_[int((t - .008) * th):int((t + .008) * th), int((u - .008) * tw):int((u + .008) * tw)]
                px.reshape(th, tw, 4)[box] = {'baseColor': (*[c ** (1 / 2.2) for c in color], 1), 'normal': (.5, .5, 1, 1), 'metallicRoughness': (0, 0, 0, .5)}[kind]
face.finish()
for i, kind, px, size, path in maps:
    if kind != 'metallicRoughness':            # its alpha is the gloss
        px[:, 3] = 1
    save_png(px, *size, path, kind != 'baseColor')

rig = bpy.data.objects.new('Rig', bpy.data.armatures.new('Rig'))
scene.collection.objects.link(rig)
select([rig])
bpy.ops.object.mode_set(mode='EDIT')
for n, parent in BONES.items():
    if n in joints:
        e = rig.data.edit_bones.new(n)
        e.head, e.tail = joints[n], joints[n] + Vector((0, 0, .1))
        e.parent = rig.data.edit_bones[parent] if parent else None
bpy.ops.object.mode_set(mode='OBJECT')
for x in done:
    x.vertex_groups.remove(x.vertex_groups['Jaw'])
    for g in [g for g in x.vertex_groups if g.name not in joints]:
        x.vertex_groups.remove(g)
    x.parent = rig
    x.modifiers.new('rig', 'ARMATURE').object = rig
json.dump(info, open(f'{out}/{what}.json', 'w'), indent=1)
export([rig] + done, f'{out}/{what}.fbx', object_types={'ARMATURE', 'MESH'})

# Preview in the kart: calm, then one frame per mood.
before = set(scene.objects)
bpy.ops.import_scene.fbx(filepath=f'{CARS}kart_{what}/kart_{what}.fbx')
karts = [x for x in scene.objects if x not in before and x.name.split('.')[0].endswith('LOD0')]
paint = textured('KartPreview', f'{CARS}kart_{what}/kart_{what}_baseColor.png')
for x in karts:
    x.data.materials[0] = paint
nose = joints['Head'] + Vector((0, -.1, .12))
show = [done[0]] + karts
preview(show, shot, (('a', (2.6, -3.6, 2.3), (0, 0, .95), 50), ('b', (-2.4, 2.6, 2.8), (0, -.1, .9), 50), ('grip', (1.3, .9, 2.0), Vector(kart['steer']['center']), 50)))
for tag, keys in (('calm', {}), ('happy', dict(Happy=1, Open=.8)), ('angry', dict(Angry=1, Open=.25)), ('blink', dict(Blink=1))):
    for k in SHAPES:
        done[0].data.shape_keys.key_blocks[k].value = keys.get(k, 0)
    preview(show, shot, ((tag, nose + Vector((.55, -2.0, .15)), nose, 60),), (420, 420))
print('DONE', what, [(x.name, triangles(x)) for x in done], {n: [round(c, 2) for c in p] for n, p in joints.items()})
