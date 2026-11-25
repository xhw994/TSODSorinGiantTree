import math
from pathlib import Path

import bpy
from mathutils import Vector


root = Path(__file__).resolve().parents[1]
source_art = root / 'SourceArt'
source = root.parent / 'Civ6 modding' / '黎明之剑-素材' / '索林巨树' / '索林巨树-50k-2K.glb'

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(source))
scene = bpy.context.scene
# The factory view transform (AgX) washes the leaves out; Standard with dim lights keeps the texture green.
scene.view_settings.view_transform = 'Standard'
tree, = (obj for obj in scene.objects if obj.type == 'MESH')
corners = [tree.matrix_world @ Vector(corner) for corner in tree.bound_box]
low = Vector([min(v[i] for v in corners) for i in range(3)])
high = Vector([max(v[i] for v in corners) for i in range(3)])
center = (low + high) / 2
size = max(high - low)

bpy.ops.object.camera_add(location=center + Vector((1, -1, 0.65)).normalized() * size * 3)
camera = bpy.context.object
camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
camera.data.type = 'ORTHO'
camera.data.ortho_scale = size * 1.32
scene.camera = camera

scene.world = bpy.data.worlds.new('Studio')
scene.world.color = (0.35, 0.35, 0.35)
for offset, power in [((1, -2, 3), 1100), ((-2, 1, 2), 750)]:
    bpy.ops.object.light_add(type='AREA', location=center + Vector(offset) * size)
    light = bpy.context.object
    light.rotation_euler = (center - light.location).to_track_quat('-Z', 'Y').to_euler()
    light.data.energy = power * size * size * 0.3
    light.data.size = size * 4

scene.render.engine = 'CYCLES'
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.filepath = str(source_art / 'SORIN_WonderIcon.png')
bpy.ops.render.render(write_still=True)

# The construction tile is a young tree held by a timber support frame.
tree.name = 'SORIN_ConstructionTree'
transform = tree.matrix_world.copy()
for vertex in tree.data.vertices:
    position = transform @ vertex.co
    offset = position - Vector((center.x, center.y, low.z))
    vertex.co = (offset.x * 0.45, offset.y * 0.45, offset.z * 0.58)
tree.matrix_world.identity()
bpy.ops.object.select_all(action='DESELECT')
tree.select_set(True)
timber = bpy.data.materials.new('SORIN_Timber')
timber.diffuse_color = (0.25, 0.13, 0.06, 1)

def beam(start, end, width):
    start = Vector(start) * size
    end = Vector(end) * size
    direction = end - start
    bpy.ops.mesh.primitive_cube_add(size=1, location=(start + end) / 2)
    piece = bpy.context.object
    piece.dimensions = (width * size, width * size, direction.length)
    piece.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
    piece.data.materials.append(timber)
    return piece

frame = []
for i in range(3):
    angle = i * math.tau / 3
    x, y = math.cos(angle), math.sin(angle)
    frame.append(beam((0.23 * x, 0.23 * y, 0), (0.09 * x, 0.09 * y, 0.26), 0.022))
    frame.append(beam((0.09 * x, 0.09 * y, 0.23), (0, 0, 0.23), 0.015))

bpy.ops.object.select_all(action='DESELECT')
for obj in [tree, *frame]:
    obj.select_set(True)
bpy.context.view_layer.objects.active = tree
bpy.ops.export_scene.fbx(filepath=str(source_art / 'SORIN_Construction.fbx'), use_selection=True,
                         object_types={'MESH'}, path_mode='COPY', embed_textures=True,
                         use_tspace=True, bake_anim=False)
