"""Rebuild an all-triangle FBX that the SDK converter reads with the right UVs and normals.

blender -b --factory-startup --python tools/make_compatible_fbx.py -- <arrays.npz> <output folder>
"""
import sys
from pathlib import Path

import bpy
import numpy as np

arrays, folder = (Path(p).resolve() for p in sys.argv[sys.argv.index('--') + 1:][:2])
data = np.load(arrays)
name, material = str(data['name']), str(data['material'])
# The converter writes triangles in reverse order (seen on the sapling): hand them over back to front.
triangles, uvs, normals = (a.reshape(-1, 3, w)[::-1] for a, w in
                           ((data['triangles'], 1), (data['uvs'], 2), (data['normals'], 3)))
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh = bpy.data.meshes.new(name)
mesh.from_pydata(data['positions'].tolist(), [], triangles[:, :, 0].tolist())
mesh.uv_layers.new(name='UVMap').uv.foreach_set('vector', uvs.astype(np.float32).ravel())
mesh.polygons.foreach_set('use_smooth', np.ones(len(mesh.polygons), dtype=bool))
# The converter turns normals half a turn about X relative to positions (measured on the sapling), so pre-turn them.
mesh.normals_split_custom_set((normals.reshape(-1, 3) * (1, -1, -1)).tolist())
mesh.materials.append(bpy.data.materials.new(material))
mesh.update()

tree = bpy.data.objects.new(name, mesh)
bpy.context.scene.collection.objects.link(tree)
tree.select_set(True)
bpy.context.view_layer.objects.active = tree
folder.mkdir(parents=True, exist_ok=True)
target = folder / f'{name}.fbx'
# Keep these settings equal to scale_wonder_fbx.py: the converter was measured on files exported this way.
bpy.ops.export_scene.fbx(filepath=str(target), use_selection=True, object_types={'MESH'}, use_tspace=True,
                         bake_anim=False, mesh_smooth_type='FACE', add_leaf_bones=False)
print(f'{name}: {len(mesh.polygons)} triangles -> {target}', flush=True)
