"""Pickups modelled for the kart races: a gold hex nut and a fireworks rocket. Run: Blender -b --factory-startup -P make_items.py"""
import bpy, math
ROOT = '/Users/syabanf/Documents/works/3d-cart'
bpy.ops.wm.read_factory_settings(use_empty=True)
O = bpy.ops


def mat(o, name):
    o.data.materials.clear()
    o.data.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
    return o


def finish(objs, name, bevel):
    for o in objs:
        O.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        b = o.modifiers.new('b', 'BEVEL')
        b.width, b.segments, b.limit_method = bevel, 6, 'ANGLE'
        for m in list(o.modifiers):
            O.object.modifier_apply(modifier=m.name)
    for o in objs:
        o.select_set(True)
    if len(objs) > 1:
        O.object.join()
    O.object.transform_apply()
    O.object.shade_smooth_by_angle(angle=math.radians(40))
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name


def cyl(r, d, y, seg, r2=None):
    O.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=r if r2 is None else r2, depth=d, location=(0, y, 0), rotation=(math.pi / 2, 0, 0))
    return bpy.context.object


nut, hole = cyl(.42, .24, 0, 6), cyl(.22, 1, 0, 72)
cut = nut.modifiers.new('hole', 'BOOLEAN')
cut.object, cut.solver = hole, 'EXACT'
bpy.context.view_layer.objects.active = nut
O.object.modifier_apply(modifier='hole')
bpy.data.objects.remove(hole)
finish([mat(nut, 'ItemGold')], 'Nut', .035)

# Nose along -Y, which is forward in Unity. The cone's second radius sits at -Y after the rotation.
parts = [mat(cyl(.17, .8, 0, 64), 'ItemRed'), mat(cyl(.2, .36, -.58, 64, .01), 'ItemGold'), mat(cyl(.185, .09, -.2, 64), 'ItemWhite'),
         mat(cyl(.185, .09, .12, 64), 'ItemWhite'), mat(cyl(.13, .12, .45, 48), 'ItemDark')]
for i in range(4):
    a = i * math.pi / 2
    O.mesh.primitive_cube_add(size=1, location=(math.cos(a) * .25, .3, math.sin(a) * .25), rotation=(0, -a, 0))
    o = bpy.context.object
    o.scale = (.24, .26, .035)
    parts.append(mat(o, 'ItemWhite'))
finish(parts, 'Rocket', .012)
O.object.select_all(action='SELECT')
O.export_scene.fbx(filepath=f'{ROOT}/ThunderRally/Assets/Art/Items/items.fbx', use_selection=True, object_types={'MESH'}, bake_space_transform=True,
                   mesh_smooth_type='OFF', path_mode='STRIP', bake_anim=False)
O.wm.save_as_mainfile(filepath=f'{ROOT}/BlenderSource/items.blend', compress=True)
print('DONE', [(o.name, len(o.data.polygons), tuple(round(d, 2) for d in o.dimensions)) for o in bpy.data.objects])
