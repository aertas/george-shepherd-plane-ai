"""
01_setup_scene.py — Clean studio environment, collections, lighting, and 4 verification cameras.
Idempotent: resets studio objects and world without touching aircraft geometry if already present,
or cleans default Cube/Light/Camera on first run.
"""

import importlib
import math
import bpy
from mathutils import Vector

import common
importlib.reload(common)

COLLECTIONS = (
    "00_Studio",
    "01_Hull",
    "02_Canopy",
    "03_Windows",
    "04_Wings_Engines",
    "05_Tail",
    "06_Details",
)


def _look_at(obj, target: Vector):
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _create_camera(name: str, cam_type: str, location: Vector, target: Vector = None,
                   lens: float = 45.0, ortho_scale: float = 55.0,
                   rotation_euler=None, col=None):
    cam_data = bpy.data.cameras.new(name)
    cam_data.type = cam_type
    cam_data.lens = lens
    cam_data.ortho_scale = ortho_scale
    cam_data.clip_start = 0.2
    cam_data.clip_end = 600.0

    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = location
    if rotation_euler is not None:
        cam_obj.rotation_euler = rotation_euler
    elif target is not None:
        _look_at(cam_obj, target)

    col.objects.link(cam_obj)
    return cam_obj


def _create_light(name: str, light_type: str, energy: float, color, location: Vector,
                  target: Vector = None, size: float = 20.0, angle_deg: float = 2.5, col=None):
    ldata = bpy.data.lights.new(name=name, type=light_type)
    ldata.energy = energy
    ldata.color = color
    if light_type == "SUN":
        ldata.angle = math.radians(angle_deg)
    elif light_type == "AREA":
        ldata.size = size

    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = location
    if target is not None:
        _look_at(lobj, target)
    col.objects.link(lobj)
    return lobj


def setup_scene():
    scene = bpy.context.scene

    # Remove default starter objects if present
    for default_name in ("Cube", "Light", "Camera"):
        obj = bpy.data.objects.get(default_name)
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)

    # Ensure all 7 ordered collections
    cols = {}
    for cname in COLLECTIONS:
        cols[cname] = common.ensure_collection(cname, clear=(cname == "00_Studio"))

    studio = cols["00_Studio"]

    # Configure Blender 4.5 EEVEE Next & Color Management
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    # Warm cream studio parchment backdrop matching refs_clean/
    world = bpy.data.worlds.get("Studio_World")
    if world is None:
        world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    world.use_nodes = True
    wnodes = world.node_tree.nodes
    wlinks = world.node_tree.links
    wnodes.clear()
    wout = wnodes.new("ShaderNodeOutputWorld")
    wbg = wnodes.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = common.hex_to_linear("#EFE9DA", 1.0)
    wbg.inputs["Strength"].default_value = 0.72
    wlinks.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Studio Lighting (port-front-top key to match 1946 & 01_iso_3q illumination)
    _create_light(
        "Light_Key_Sun", "SUN", energy=3.6, color=(1.0, 0.96, 0.88),
        location=Vector((-28.0, 32.0, 35.0)), target=Vector((0.0, 0.0, 4.0)),
        angle_deg=2.2, col=studio,
    )
    _create_light(
        "Light_Fill_Sky", "AREA", energy=18000.0, color=(0.82, 0.90, 1.0),
        location=Vector((30.0, 25.0, 26.0)), target=Vector((0.0, 0.0, 5.0)),
        size=32.0, col=studio,
    )
    _create_light(
        "Light_Rim_Back", "AREA", energy=14000.0, color=(1.0, 0.92, 0.80),
        location=Vector((18.0, -38.0, 18.0)), target=Vector((0.0, -2.0, 6.0)),
        size=28.0, col=studio,
    )
    _create_light(
        "Light_Bounce_Water", "AREA", energy=9000.0, color=(0.76, 0.90, 0.92),
        location=Vector((-10.0, 18.0, -14.0)), target=Vector((0.0, 4.0, 2.0)),
        size=40.0, col=studio,
    )

    # 4 Fixed Verification Cameras (Port side -X visible in Poster & Side)
    cam_poster = _create_camera(
        "Cam_Poster", "PERSP",
        location=Vector((-43.0, 42.5, 5.2)),
        target=Vector((0.0, 0.0, 5.2)),
        lens=33.0, col=studio,
    )
    _create_camera(
        "Cam_Side", "ORTHO",
        location=Vector((-68.0, 0.0, 6.8)),
        target=Vector((0.0, 0.0, 6.8)),
        ortho_scale=52.0, col=studio,
    )
    _create_camera(
        "Cam_Front", "ORTHO",
        location=Vector((0.0, 68.0, 6.5)),
        target=Vector((0.0, 0.0, 6.5)),
        ortho_scale=64.0, col=studio,
    )
    _create_camera(
        "Cam_Top", "ORTHO",
        location=Vector((0.0, 0.0, 75.0)),
        rotation_euler=(0.0, 0.0, 0.0),
        ortho_scale=84.0, col=studio,
    )

    scene.camera = cam_poster
    common.ensure_all_materials(refresh=True)
    print("[01_setup_scene] Studio, cameras, lights, and materials ready.")


if __name__ == "__main__":
    setup_scene()
