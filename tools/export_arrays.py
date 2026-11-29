"""Collect triangle corners (position, UV, normal) from every mesh of a scaled FBX.

blender -b --factory-startup --python tools/export_arrays.py -- <scaled FBX> <arrays.npz> [--split-quads]

Without --split-quads each quad keeps only corners 0, 1, 2: the shipped finished tree was built that way.
With it each quad becomes two triangles: use it for the construction models.
"""
import sys
from pathlib import Path

import bpy
import numpy as np

arguments = sys.argv[sys.argv.index('--') + 1:]
source, target = (Path(p).resolve() for p in arguments[:2])
split = '--split-quads' in arguments[2:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(source), use_image_search=False)
meshes = sorted((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: o.name)


def fetch(collection, attribute, width, dtype=np.float64):
    values = np.empty(len(collection) * width, dtype=dtype)
    collection.foreach_get(attribute, values)
    return values.reshape(-1, width) if width > 1 else values


data = {'fbx_name': source.stem, 'objects': [o.name for o in meshes]}
for item in meshes:
    mesh, world = item.data, np.array(item.matrix_world)
    # Node transforms are baked in here: the converter was only measured on untransformed nodes.
    positions = fetch(mesh.vertices, 'co', 3) @ world[:3, :3].T + world[:3, 3]
    normals = np.array([c.vector for c in mesh.corner_normals]) @ np.linalg.inv(world[:3, :3])
    normals /= np.linalg.norm(normals, axis=1, keepdims=True).clip(1e-12)
    uvs = fetch(mesh.uv_layers.active.uv, 'vector', 2)
    loop_vertex = fetch(mesh.loops, 'vertex_index', 1, np.int32)
    start = fetch(mesh.polygons, 'loop_start', 1, np.int32)
    total = fetch(mesh.polygons, 'loop_total', 1, np.int32)
    if total.max() > 4:
        raise SystemExit(f'{item.name}: face with {total.max()} corners; only triangles and quads are expected')

    loops = start[:, None] + np.arange(3)
    quads = np.flatnonzero(total == 4)
    if split and len(quads):
        # Each quad's second half goes right after its first.
        order = np.argsort(np.r_[np.arange(len(start)), quads + 0.5], kind='stable')
        loops = np.vstack([loops, start[quads, None] + np.array([0, 2, 3])])[order]
    loops = loops.ravel()
    used, indices = np.unique(loop_vertex[loops], return_inverse=True)
    data.update({f'{item.name}|material': mesh.materials[0].name, f'{item.name}|positions': positions[used],
                 f'{item.name}|triangles': indices.reshape(-1, 3), f'{item.name}|uvs': uvs[loops],
                 f'{item.name}|normals': normals[loops]})
    print(f'{item.name}: {len(loops) // 3} triangles from {int((total == 3).sum())} triangles and '
          f'{len(quads)} quads, {len(used)} points', flush=True)

target.parent.mkdir(parents=True, exist_ok=True)
np.savez_compressed(target, **data)
print(f'{len(meshes)} mesh(es), quads {"split" if split else "cut to one triangle"} -> {target}', flush=True)
