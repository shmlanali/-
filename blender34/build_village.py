# -*- coding: utf-8 -*-
"""
AL ZAEEM — Blender 3.4 compatibility starter
Creates a small stylized 2.5D village set using Blender 3.4 APIs only.
Run: blender -b --python blender34/build_village.py
"""
import bpy
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        pass

def mat(name, color, roughness=0.85):
    m = bpy.data.materials.new(name=name)
    m.diffuse_color = (*color, 1.0)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value = (*color, 1.0)
        bs.inputs["Roughness"].default_value = roughness
    return m

def cube(name, loc, scale, material, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    if bevel:
        mod = o.modifiers.new("Soft handcrafted edges", 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        o.modifiers.new("Weighted corner normals", 'WEIGHTED_NORMAL')
    return o

def cone(name, loc, radius, depth, material, vertices=8):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius, radius2=0, depth=depth, location=loc)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(material)
    return o

def make_house(x, y, label, wall, trim, roof):
    cube(label+"_walls", (x, y, 1.25), (3.0, 2.6, 2.5), wall, 0.06)
    cube(label+"_roof", (x, y, 2.62), (3.35, 2.95, 0.22), roof, 0.05)
    cube(label+"_door", (x, y-1.326, 0.82), (0.72, 0.08, 1.64), trim, 0.025)
    cube(label+"_lintel", (x, y-1.39, 1.72), (0.92, 0.12, 0.16), trim, 0.025)
    for side in (-1, 1):
        cube(label+"_window", (x+side*0.98, y-1.33, 1.55), (0.48, 0.07, 0.48), trim, 0.025)

def make_person(x, y, clothing, skin):
    # Simple articulated proxy; replace with production rigs in later modules.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.32, location=(x,y,1.35))
    torso=bpy.context.object; torso.name="Character_Torso"; torso.scale=(0.72,0.42,1.35); torso.data.materials.append(clothing)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.28, location=(x,y,2.25))
    head=bpy.context.object; head.name="Character_Head"; head.data.materials.append(skin)
    for side in (-1,1):
        cube("Character_Leg", (x+side*0.17,y,0.45), (0.16,0.22,0.9), clothing, 0.04)

def build():
    clear_scene()
    sand=mat("Desert sandstone",(0.58,0.39,0.23))
    wall=mat("Sun baked plaster",(0.72,0.57,0.38))
    trim=mat("Dark timber",(0.22,0.12,0.07))
    roof=mat("Clay roof",(0.38,0.20,0.12))
    green=mat("Palm leaves",(0.16,0.30,0.12))
    trunk=mat("Palm trunk",(0.30,0.18,0.09))
    cloth=mat("Character robe",(0.18,0.25,0.34))
    skin=mat("Character skin",(0.48,0.30,0.20))
    cube("Village_Ground",(0,0,-0.18),(28,20,0.35),sand)
    make_house(-5,2,"House_A",wall,trim,roof)
    make_house(0,3,"House_B",wall,trim,roof)
    make_house(5,2,"House_C",wall,trim,roof)
    # Well
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.85, depth=0.85, location=(0,-3,0.43))
    well=bpy.context.object; well.name="Stone_Well"; well.data.materials.append(wall)
    cube("Well_Crossbeam",(0,-3,1.25),(2.0,0.16,0.16),trim)
    # Palm grove
    for px,py in [(-10,4),(10,5),(-9,-5),(9,-5)]:
        cube("Palm_Trunk",(px,py,2.0),(0.34,0.34,4.0),trunk,0.05)
        for a in range(0,360,60):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=1, location=(px+math.cos(math.radians(a))*1.0,py+math.sin(math.radians(a))*0.7,4.0))
            leaf=bpy.context.object; leaf.name="Palm_Crown"; leaf.scale=(1.25,0.22,0.12); leaf.rotation_euler[2]=math.radians(a); leaf.data.materials.append(green)
    make_person(-2,-2,cloth,skin)
    # Camera: orthographic illustration framing
    bpy.ops.object.camera_add(location=(12,-20,13))
    cam=bpy.context.object; cam.name="AL_ZAEEM_Camera"
    target=Vector((0,0,1.0)); cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO'; cam.data.ortho_scale=27
    bpy.context.scene.camera=cam
    bpy.ops.object.light_add(type='AREA', location=(0,-8,16))
    light=bpy.context.object; light.name="Soft_Sunlight"; light.data.energy=1800; light.data.shape='DISK'; light.data.size=12
    light.rotation_euler=(Vector((0,0,0))-light.location).to_track_quat('-Z','Y').to_euler()
    scene=bpy.context.scene
    scene.render.engine='BLENDER_EEVEE'
    scene.eevee.use_gtao=True
    scene.eevee.gtao_distance=3
    scene.eevee.gtao_factor=1.25
    scene.render.resolution_x=1600; scene.render.resolution_y=900; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.filepath='//AL_ZAEEM_VILLAGE_PREVIEW.png'
    scene.world.color=(0.12,0.12,0.12)
    # Select camera for convenient inspection
    bpy.ops.object.select_all(action='DESELECT')
    cam.select_set(True); bpy.context.view_layer.objects.active=cam
    return scene

if __name__ == "__main__":
    build()
    print("AL ZAEEM Blender 3.4 starter scene created. Render with F12 or add --render.")
