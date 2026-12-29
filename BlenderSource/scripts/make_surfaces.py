"""Writes the normal and roughness maps that a set still lacks, without exporting its models again.
blender -b -P make_surfaces.py -- make_themes.py   (or make_places.py, make_beyond.py)"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from scenery import *

if SET == 'beyond':
    name_pictures()
for m in bpy.data.materials:
    base, normal = images(m)
    if not base:
        continue
    for flag in ('', 'glow'):
        name = slot_name(base, flag)
        path = f'{OUT}/{name}_baseColor.jpg'
        if name in textures or not os.path.exists(path):
            continue
        textures[name] = True
        a = pixels(bpy.data.images.load(path), 1024)
        if not os.path.exists(f'{OUT}/{name}_normal.png'):
            write(name + '_normal', pixels(normal, 1024) if normal else relief(a), True)
            print('NORMAL', name, 'from the model' if normal else 'from the colour')
        write(name + '_metallicRoughness', surface(m, a, 512), True)
        print('SURFACE', name)
print('LEFT', [f[:-14] for f in os.listdir(OUT) if f.endswith('_baseColor.jpg') and f[:-14] not in textures])
