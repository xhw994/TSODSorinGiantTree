"""Rebuild an all-triangle FBX that the SDK converter reads with the right UVs and normals.

blender -b --factory-startup --python tools/make_compatible_fbx.py -- <arrays.npz> <output folder>

The FBX gets the name of the one export_arrays.py read, with the same mesh and material names.
"""
import sys
from pathlib import Path

import bpy
import numpy as np

arrays, folder = (Path(p).resolve() for p in sys.argv[sys.argv.index('--') + 1:][:2])
data = np.load(arrays)
bpy.ops.wm.read_factory_settings(use_empty=True)
for name in (str(n) for n in data['objects']):
    # The converter writes triangles in reverse order (seen on the sapling): hand them over back to front.
    triangles, uvs, normals = (data[f'{name}|{key}'].reshape(-1, 3, width)[::-1]
                               for key, width in (('triangles', 1), ('uvs', 2), ('normals', 3)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(data[f'{name}|positions'].tolist(), [], triangles[:, :, 0].tolist())
    mesh.uv_layers.new(name='UVMap').uv.foreach_set('vector', uvs.astype(np.float32).ravel())
    mesh.polygons.foreach_set('use_smooth', np.ones(len(mesh.polygons), dtype=bool))
    # The converter turns normals half a turn about X relative to positions (measured), so pre-turn them.
    mesh.normals_split_custom_set((normals.reshape(-1, 3) * (1, -1, -1)).tolist())
    material = str(data[f'{name}|material'])
    mesh.materials.append(bpy.data.materials.get(material) or bpy.data.materials.new(material))
    mesh.update()
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    item.select_set(True)
    bpy.context.view_layer.objects.active = item
    print(f'{name}: {len(mesh.polygons)} triangles', flush=True)

folder.mkdir(parents=True, exist_ok=True)
target = folder / f'{data["fbx_name"]}.fbx'
# Keep these settings equal to scale_wonder_fbx.py: the converter was measured on files exported this way.
bpy.ops.export_scene.fbx(filepath=str(target), use_selection=True, object_types={'MESH'}, use_tspace=True,
                         bake_anim=False, mesh_smooth_type='FACE', add_leaf_bones=False)
print(f'-> {target}', flush=True)
