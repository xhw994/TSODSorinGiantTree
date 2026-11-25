import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector


source = Path(__file__).resolve().parents[1] / 'SourceArt'
output = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
output.mkdir(parents=True, exist_ok=True)
remove_turf = '--no-turf' in sys.argv[sys.argv.index('--') + 2:]


def trim_turf(tree, floor_z):
    # The Tripo turf and roots share a mesh. Slice just above the turf layer.
    cut_z = floor_z + 0.016
    world = tree.matrix_world.copy()
    mesh = bmesh.new()
    mesh.from_mesh(tree.data)
    mesh.transform(world)
    bmesh.ops.bisect_plane(mesh, geom=[*mesh.verts, *mesh.edges, *mesh.faces],
                          dist=0.000001, plane_co=(0, 0, cut_z), plane_no=(0, 0, 1),
                          clear_inner=True)
    mesh.transform(Matrix.Translation((0, 0, -cut_z)))
    mesh.normal_update()
    mesh.to_mesh(tree.data)
    mesh.free()
    tree.matrix_world = Matrix.Identity(4)
    tree.data.update()

# Blender is Z-up. Keep the construction pieces aligned with the tree.
scale = Matrix.Diagonal((7.0, 7.0, 8.0, 1.0))
for name in ('SUOLIN_GREAT_TREE', 'SORIN_Construction'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(source / f'{name}.fbx'), use_image_search=False)
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
    tree = next(obj for obj in meshes if obj.name in ('SUOLIN_GREAT_TREE', 'SORIN_ConstructionTree'))
    corners = [tree.matrix_world @ Vector(corner) for corner in tree.bound_box]
    center = [(min(v[axis] for v in corners) + max(v[axis] for v in corners)) / 2 for axis in (0, 1)]
    if remove_turf and name == 'SUOLIN_GREAT_TREE':
        trim_turf(tree, min(v.z for v in corners))
        tree.data.calc_loop_triangles()
        print(f'Turf-free geometry: {len(tree.data.vertices)} vertices, {len(tree.data.loop_triangles)} triangles')
    origin = Matrix.Translation((-center[0], -center[1], 0.0))
    print(f'{name}: horizontal center before alignment: {center}')
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes:
        obj.matrix_world = scale @ origin @ obj.matrix_world
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.export_scene.fbx(filepath=str(output / f'{name}.fbx'), use_selection=True,
                             object_types={'MESH'}, use_tspace=True, bake_anim=False,
                             mesh_smooth_type='FACE', add_leaf_bones=False)
