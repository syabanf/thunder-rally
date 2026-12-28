"""Original textures: sponsor boards, start banner, stock-car livery, kerbs, fence, palette. All brands are fictional."""
import bpy, os
import numpy as np
ROOT = '/Users/syabanf/Documents/works/3d-cart'
OUT = f'{ROOT}/ThunderRally/Assets/Art/Track/Textures'
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.film_transparent = True
s.render.image_settings.file_format = 'PNG'
s.render.image_settings.color_mode = 'RGBA'
s.view_settings.view_transform = 'Standard'
fonts = {k: bpy.data.fonts.load(f'{ROOT}/BlenderSource/textures/Lato-{k}.ttf') for k in ('Black', 'BlackItalic', 'Bold')}


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x < .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


def mat(h):
    m = bpy.data.materials.new(h)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    e, o = t.nodes.new('ShaderNodeEmission'), t.nodes.new('ShaderNodeOutputMaterial')
    e.inputs[0].default_value = lin(h)
    t.links.new(e.outputs[0], o.inputs[0])
    return m


def poly(pts, color, z=0):
    me = bpy.data.meshes.new('p')
    me.from_pydata([(x, y, z) for x, y in pts], [], [list(range(len(pts)))])
    me.materials.append(mat(color))
    o = bpy.data.objects.new('p', me)
    s.collection.objects.link(o)


def rect(x, y, w, h, color, z=0):
    poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], color, z)


def text(t, x, y, w, h, color, font='BlackItalic', z=.02):
    c = bpy.data.curves.new('t', 'FONT')
    c.body, c.font, c.align_x, c.align_y = t, fonts[font], 'LEFT', 'BOTTOM_BASELINE'
    o = bpy.data.objects.new('t', c)
    s.collection.objects.link(o)
    c.materials.append(mat(color))
    bpy.context.view_layer.update()
    lo = [min(b[i] for b in o.bound_box) for i in (0, 1)]
    d = [max(b[i] for b in o.bound_box) - lo[i] for i in (0, 1)]
    k = min(w / d[0], h / d[1])
    o.scale = (k, k, 1)
    o.location = (x + (w - d[0] * k) / 2 - lo[0] * k, y + (h - d[1] * k) / 2 - lo[1] * k, z)


def render(name, w, h, px):
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
    cam.data.type, cam.data.ortho_scale = 'ORTHO', max(w, h)
    cam.location = (w / 2, h / 2, 5)
    s.collection.objects.link(cam)
    s.camera = cam
    s.render.resolution_x, s.render.resolution_y = px, round(px * h / w)
    s.render.filepath = f'{OUT}/{name}.png'
    bpy.ops.render.render(write_still=True)
    for o in list(s.collection.objects):
        bpy.data.objects.remove(o)


def slash(w, h, x, ww, color):
    poly([(x, 0), (x + ww, 0), (x + ww + h * .5, h), (x + h * .5, h)], color, .01)


BOARDS = [('VOLTEX', 'HIGH VOLTAGE ENERGY', '#101418', '#C8FF2E', '#FFFFFF'), ('IRONCLAD', 'TIRES THAT BITE', '#D8231F', '#FFFFFF', '#FFD23C'),
          ('THUNDER OIL', 'KEEP IT ROLLING', '#0B2A6B', '#FFB400', '#FFFFFF'), ('NITRA', 'PURE BOOST', '#FF6A00', '#101418', '#FFFFFF'),
          ('APEX LINE', 'BRAKES', '#F2F2F0', '#D8231F', '#101418'), ('RIDGEBACK', 'OFFROAD SUPPLY CO', '#1E4A34', '#F4E7C8', '#FF9A2E')]
for i, (n, tag, bg, a, b) in enumerate(BOARDS):
    rect(0, 0, 4, 1, bg)
    slash(4, 1, 3.05, .16, a); slash(4, 1, 3.32, .08, b)
    text(n, .2, .36, 2.75, .46, a); text(tag, .22, .12, 2.5, .14, b, 'Bold')
    render(f'board_{i}', 4, 1, 1024)
rect(0, 0, 8, 1, '#101418')
for i in range(12):
    for j in range(4):
        if (i + j) % 2 == 0:
            for x0 in (0, 6.5):
                rect(x0 + i * .125, j * .25, .125, .25, '#FFFFFF', .01)
text('THUNDER RALLY', 1.75, .2, 4.5, .6, '#FFB400')
render('banner', 8, 1, 2048)
text('77', .08, .08, .84, .84, '#101418', z=.01); text('77', .05, .11, .84, .84, '#FFFFFF')
text('THUNDER OIL', 1.03, .58, .94, .34, '#FFB400')
render('livery', 2, 1, 1024)
for name, chev in (('boostpad', '#22E0FF'), ('ramp', '#FFB400')):
    rect(0, 0, 1, 1, '#0D1117')
    for k in range(3):
        y = .1 + k * .28
        poly([(.12, y), (.5, y + .2), (.88, y), (.88, y + .12), (.5, y + .32), (.12, y + .12)], chev, .01)
    render(name, 1, 1, 512)

# Overhead road signs: two boards in one sheet, 4:1 each.
for k, rows in enumerate(((('THUNDER BOWL', 0), ('MIDNIGHT PRECINCT', 1)), (('LANTERN HILL', -1), ('CLOVER RUN', 0)))):
    y = k * 1.0
    rect(0, y, 4, 1, '#F2F2F0'); rect(.04, y + .04, 3.92, .92, '#0B6B3A', .005)
    rect(1.985, y + .1, .03, .8, '#F2F2F0', .01)
    for j, (name, way) in enumerate(rows):
        x = .12 + j * 1.98
        text(name, x + .42, y + .36, 1.36, .3, '#FFFFFF', 'Bold')
        t, c, q = {0: 0, 1: -1.5708, -1: 1.5708}[way], (x + .2, y + .5), .16
        turn = lambda a, b: (c[0] + (a * np.cos(t) - b * np.sin(t)) * q, c[1] + (a * np.sin(t) + b * np.cos(t)) * q)
        poly([turn(*p) for p in ((-.28, -1), (.28, -1), (.28, .1), (-.28, .1))], '#FFFFFF', .01)
        poly([turn(*p) for p in ((-.8, .1), (.8, .1), (0, 1.1))], '#FFFFFF', .01)
render('roadsign', 4, 2, 2048)


def save(name, a):
    h, w = a.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(a, 'f').ravel())
    img.filepath_raw, img.file_format = f'{OUT}/{name}.png', 'PNG'
    img.save()


for name, dark in (('kerb', (.78, .06, .05)), ('kerb_black', (.05, .05, .055))):
    k = np.ones((128, 32, 4)); k[:64, :, :3] = dark; k[64:, :, :3] = (.92, .92, .9)
    k[..., :3] *= np.random.default_rng(1).uniform(.86, 1, (128, 32, 1)); save(name, k)
y, x = np.mgrid[0:256, 0:256]
wire = (np.minimum((x + y) % 32, 31 - (x + y) % 32) < 2) | (np.minimum((x - y) % 32, 31 - (x - y) % 32) < 2)
f = np.zeros((256, 256, 4)); f[..., :3] = .62; f[..., 3] = wire; save('fence', f)
PAL = ['#D8231F', '#0B4FA8', '#FFB400', '#F2F2F0', '#1E8A4A', '#7A3FB0', '#FF7A1A', '#22262C', '#8E9299', '#C9CCD0', '#3A3F46', '#E8B58E', '#9A6240', '#5B3A26', '#6B1F1C', '#2E5E8C']
p = np.ones((4 * 8, 4 * 8, 4))
for i, h in enumerate(PAL):
    r, c = divmod(i, 4); p[r * 8:r * 8 + 8, c * 8:c * 8 + 8, :3] = [int(h[j:j + 2], 16) / 255 for j in (1, 3, 5)]
save('palette', p)
print('DONE textures')
