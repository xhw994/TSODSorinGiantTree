"""Collect the corners the shipped tree was built from, out of the scaled turf-free FBX.

blender -b --factory-startup --python tools/export_arrays.py -- <scaled SUOLIN_GREAT_TREE.fbx> <arrays.npz>
"""
import sys
from pathlib import Path

import bpy
import numpy as np

source, target = (Path(p).resolve() for p in sys.argv[sys.argv.index('--') + 1:][:2])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(source), use_image_search=False)
tree, = (o for o in bpy.context.scene.objects if o.type == 'MESH')
mesh = tree.data
world = np.array(tree.matrix_world)


def fetch(collection, attribute, width, dtype=np.float64):
    values = np.empty(len(collection) * width, dtype=dtype)
    collection.foreach_get(attribute, values)
    return values.reshape(-1, width) if width > 1 else values


positions = fetch(mesh.vertices, 'co', 3) @ world[:3, :3].T + world[:3, 3]
normals = np.array([c.vector for c in mesh.corner_normals]) @ np.linalg.inv(world[:3, :3])
normals /= np.linalg.norm(normals, axis=1, keepdims=True).clip(1e-12)
uvs = fetch(mesh.uv_layers.active.uv, 'vector', 2)
loop_vertex = fetch(mesh.loops, 'vertex_index', 1, np.int32)
start = fetch(mesh.polygons, 'loop_start', 1, np.int32)
total = fetch(mesh.polygons, 'loop_total', 1, np.int32)
if total.max() > 4:
    raise SystemExit(f'face with {total.max()} corners; only triangles and cut-plane quads are expected')

# The shipped mesh keeps corners 0, 1, 2 of every face, so each cut-plane quad loses its fourth corner.
loops = (start[:, None] + np.arange(3)).ravel()
used, indices = np.unique(loop_vertex[loops], return_inverse=True)
target.parent.mkdir(parents=True, exist_ok=True)
np.savez_compressed(target, name=tree.name, material=mesh.materials[0].name, positions=positions[used],
                    triangles=indices.reshape(-1, 3), uvs=uvs[loops], normals=normals[loops])
print(f'{tree.name}: {len(total)} triangles from {int((total == 3).sum())} triangles and '
      f'{int((total == 4).sum())} quads, {len(used)} points -> {target}', flush=True)
