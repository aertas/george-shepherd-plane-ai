"""
08_export_glb.py — Assemble Plane_Root hierarchy (preserving individual pivots for
Prop_*, Boarding_Door, Boarding_Ramp), validate scene integrity, save .blend,
and export Three.js-ready .glb.
"""

import importlib
from pathlib import Path
import bpy
from mathutils import Vector

import common
importlib.reload(common)

AIRCRAFT_COLLECTIONS = (
    "01_Hull",
    "02_Canopy",
    "03_Windows",
    "04_Wings_Engines",
    "05_Tail",
    "06_Details",
)

PIVOTED_ANIM_PARTS = (
    "Prop_L2",
    "Prop_L1",
    "Prop_R1",
    "Prop_R2",
    "Boarding_Door",
    "Boarding_Ramp",
)


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _get_or_create_root():
    root = bpy.data.objects.get("Plane_Root")
    if root is None:
        root = bpy.data.objects.new("Plane_Root", None)
        root.empty_display_type = "PLAIN_AXES"
        root.empty_display_size = 2.0
        bpy.context.scene.collection.objects.link(root)
    else:
        # Unparent children temporarily so re-parenting stays idempotent
        for ch in list(root.children):
            mat_world = ch.matrix_world.copy()
            ch.parent = None
            ch.matrix_world = mat_world
    root.location = Vector((0.0, 0.0, 0.0))
    root.rotation_euler = (0.0, 0.0, 0.0)
    root.scale = Vector((1.0, 1.0, 1.0))
    return root


def export_plane():
    scene = bpy.context.scene
    root = _get_or_create_root()

    aircraft_objs = []
    for cname in AIRCRAFT_COLLECTIONS:
        col = bpy.data.collections.get(cname)
        if col is None:
            continue
        for obj in col.objects:
            if obj == root:
                continue
            aircraft_objs.append(obj)

    # Parent all aircraft objects cleanly under Plane_Root preserving world transform
    for obj in aircraft_objs:
        if obj.parent is None or obj.parent != root:
            mat_world = obj.matrix_world.copy()
            obj.parent = root
            obj.matrix_world = mat_world

    bpy.context.view_layer.update()

    # Validate mesh count, scale, and pivoted animation nodes
    mesh_objs = [o for o in aircraft_objs if o.type == "MESH"]
    total_verts = sum(len(o.data.vertices) for o in mesh_objs)
    total_polys = sum(len(o.data.polygons) for o in mesh_objs)

    missing_pivots = [name for name in PIVOTED_ANIM_PARTS if bpy.data.objects.get(name) is None]
    bad_scales = [
        o.name
        for o in mesh_objs
        if (Vector(o.scale) - Vector((1.0, 1.0, 1.0))).length > 1e-3
    ]

    print(f"[08_export_glb] Plane_Root children: {len(aircraft_objs)} objects ({len(mesh_objs)} meshes)")
    print(f"[08_export_glb] Total geometry: {total_verts} verts, {total_polys} polys")
    print(f"[08_export_glb] Missing animated pivots: {missing_pivots}")
    print(f"[08_export_glb] Non-unit scale objects: {bad_scales}")
    for pname in PIVOTED_ANIM_PARTS:
        pobj = bpy.data.objects.get(pname)
        if pobj:
            print(
                f"  - Pivot {pname}: loc={tuple(round(v, 3) for v in pobj.location)}, "
                f"rot_deg={tuple(round(v * 57.2958, 1) for v in pobj.rotation_euler)}"
            )

    # Save main .blend file
    proj = _project_root()
    blend_path = proj / "scene" / "george_shepherd_plane.blend"
    blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Select only Plane_Root and its aircraft children for clean GLB export (exclude 00_Studio)
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for obj in aircraft_objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root

    glb_path = proj / "exports" / "george_shepherd_plane.glb"
    glb_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_materials="EXPORT",
        export_yup=True,
        export_cameras=False,
        export_lights=False,
    )

    bpy.ops.object.select_all(action="DESELECT")
    print(f"[08_export_glb] Saved BLEND: {blend_path} ({blend_path.stat().st_size} bytes)")
    print(f"[08_export_glb] Exported GLB: {glb_path} ({glb_path.stat().st_size} bytes)")


if __name__ == "__main__":
    export_plane()
