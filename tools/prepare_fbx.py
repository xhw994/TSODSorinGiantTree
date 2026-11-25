import bpy, os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=root.parent/'Civ6 modding'/'黎明之剑-素材'/'索林巨树'/'索林巨树-50k-2K.glb'
out=root/'SourceArt'
out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
meshes=[x for x in bpy.context.scene.objects if x.type=='MESH']
assert len(meshes)==1
obj=meshes[0]; obj.name='SUOLIN_GREAT_TREE'; obj.data.name='SUOLIN_GREAT_TREE_Mesh'
for i,img in enumerate([x for x in bpy.data.images if x.size[0]>1]):
    img.filepath_raw=str(out/('SUOLIN_Texture_%d.png'%i)); img.file_format='PNG'; img.save()
bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active=obj
bpy.ops.export_scene.fbx(filepath=str(out/'SUOLIN_GREAT_TREE.fbx'),use_selection=True,object_types={'MESH'},apply_unit_scale=True,mesh_smooth_type='FACE',path_mode='COPY',embed_textures=True,add_leaf_bones=False)
print('EXPORTED',len(obj.data.polygons),flush=True)
