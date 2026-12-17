"""
09_replay_assembly.py — Standalone 480-frame (24 fps, 20 s) Interactive Step-by-Step
Assembly Showcase saved to scene/george_shepherd_assembly.blend.

Does NOT modify scene/george_shepherd_plane.blend or exports/george_shepherd_plane.glb.

Timeline Choreography (Frame 1..480 @ 24 fps):
  1 -  70 : Wireframe skeleton cross-section ribs & spines appear nose-to-tail
 70 - 130 : Yellow & red main hull shell glides & seats over fading ribs
130 - 200 : Canopy interior seats, frame ribs, glass dome & nose loop antenna
200 - 270 : 4-tier cabin windows ripple nose-to-tail in 16 wave bands
270 - 370 : Wings, LE windows, V-struts, floats, 4 red nacelles & spinning 3-blade props
370 - 442 : Tail assembly, nose chrome emblem, dorsal details, nav lights, door & ramp
442 - 480 : Hero hold with spinning propellers; Cam_Showcase lands at 1946 poster angle
"""

import importlib
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

import common
importlib.reload(common)


# ---------------------------------------------------------------------------
# Blender 4.5 Safe Action / FCurve Interpolation Helpers
# ---------------------------------------------------------------------------
def _iter_fcurves(action):
    """Yield every FCurve on a Blender 4.4/4.5 slotted Action or legacy Action."""
    if action is None:
        return
    if hasattr(action, "layers") and len(action.layers) > 0:
        for layer in action.layers:
            for strip in getattr(layer, "strips", ()):
                for bag in getattr(strip, "channelbags", ()):
                    for fc in getattr(bag, "fcurves", ()):
                        yield fc
    elif hasattr(action, "fcurves"):
        for fc in action.fcurves:
            yield fc


def _set_interpolation(obj, data_path: str, interp: str = "BEZIER", handle_type: str = "AUTO_CLAMPED",
                       frame_min=None, frame_max=None):
    """Configure interpolation on matching FCurves for obj."""
    if not obj.animation_data or not obj.animation_data.action:
        return
    for fc in _iter_fcurves(obj.animation_data.action):
        if fc.data_path != data_path:
            continue
        for kp in fc.keyframe_points:
            f = kp.co.x
            if frame_min is not None and f < frame_min - 1e-4:
                continue
            if frame_max is not None and f > frame_max + 1e-4:
                continue
            kp.interpolation = interp
            if interp == "BEZIER":
                kp.handle_left_type = handle_type
                kp.handle_right_type = handle_type
        fc.update()


def _key_visibility(obj, show_frame: int, hide_frame: int = None):
    """Hide object cleanly before show_frame (and optionally after hide_frame) using CONSTANT keys."""
    if show_frame > 1:
        obj.hide_viewport = True
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_viewport", frame=1)
        obj.keyframe_insert(data_path="hide_render", frame=1)

    obj.hide_viewport = False
    obj.hide_render = False
    obj.keyframe_insert(data_path="hide_viewport", frame=show_frame)
    obj.keyframe_insert(data_path="hide_render", frame=show_frame)

    if hide_frame is not None:
        obj.hide_viewport = True
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_viewport", frame=hide_frame)
        obj.keyframe_insert(data_path="hide_render", frame=hide_frame)

    _set_interpolation(obj, "hide_viewport", interp="CONSTANT")
    _set_interpolation(obj, "hide_render", interp="CONSTANT")


def _animate_slide_in(
    obj,
    f_start: int,
    f_end: int,
    offset_loc: Vector = Vector((0.0, 0.0, 0.0)),
    start_scale: float = 1.0,
    hide_before: bool = True,
):
    """Keyframes smooth settle from offset pose to final rest pose over [f_start, f_end]."""
    rest_loc = obj.location.copy()
    rest_scale = obj.scale.copy()

    if hide_before:
        _key_visibility(obj, show_frame=f_start)

    obj.location = rest_loc + offset_loc
    obj.scale = Vector((rest_scale.x * start_scale, rest_scale.y * start_scale, rest_scale.z * start_scale))
    obj.keyframe_insert(data_path="location", frame=f_start)
    obj.keyframe_insert(data_path="scale", frame=f_start)

    obj.location = rest_loc
    obj.scale = rest_scale
    obj.keyframe_insert(data_path="location", frame=f_end)
    obj.keyframe_insert(data_path="scale", frame=f_end)

    _set_interpolation(obj, "location", "BEZIER", "AUTO_CLAMPED", f_start, f_end)
    _set_interpolation(obj, "scale", "BEZIER", "AUTO_CLAMPED", f_start, f_end)


# ---------------------------------------------------------------------------
# Wireframe Skeleton Ribs & Stringers (Frame 1..70)
# ---------------------------------------------------------------------------
def _get_skeleton_material():
    name = "Mat_SkeletonRib"
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = common.hex_to_linear("#62D8FF", 1.0)
    bsdf.inputs["Metallic"].default_value = 0.25
    bsdf.inputs["Roughness"].default_value = 0.25
    bsdf.inputs["Emission Color"].default_value = common.hex_to_linear("#62D8FF", 1.0)
    bsdf.inputs["Emission Strength"].default_value = 2.6
    return mat


def _sweep_tube(bm: bmesh.types.BMesh, points, radius: float = 0.055, n_sides: int = 6, closed: bool = False):
    """Sweep a lightweight polygonal tube along 3D polyline points."""
    n_pts = len(points)
    if n_pts < 2:
        return
    rings = []
    for i, pt in enumerate(points):
        if closed:
            tan = points[(i + 1) % n_pts] - points[(i - 1) % n_pts]
        elif i == 0:
            tan = points[1] - pt
        elif i == n_pts - 1:
            tan = pt - points[-2]
        else:
            tan = points[i + 1] - points[i - 1]
        if tan.length < 1e-6:
            tan = Vector((0.0, 1.0, 0.0))
        else:
            tan.normalize()

        ref = Vector((0.0, 1.0, 0.0)) if abs(tan.y) < 0.9 else Vector((0.0, 0.0, 1.0))
        u_dir = tan.cross(ref).normalized()
        v_dir = tan.cross(u_dir).normalized()

        ring = []
        for k in range(n_sides):
            ang = 2.0 * math.pi * k / n_sides
            off = (u_dir * math.cos(ang) + v_dir * math.sin(ang)) * radius
            ring.append(bm.verts.new(pt + off))
        rings.append(ring)

    seg_count = n_pts if closed else n_pts - 1
    for i in range(seg_count):
        r0 = rings[i]
        r1 = rings[(i + 1) % n_pts]
        for k in range(n_sides):
            nk = (k + 1) % n_sides
            f = bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
            f.smooth = True

    if not closed:
        bm.faces.new(tuple(reversed(rings[0])))
        bm.faces.new(tuple(rings[-1]))


def _sample_hull_ring_world(y: float):
    """Sample full closed cross-section ring points in world coordinates at station Y."""
    w = common.hull_half_width(y)
    z_k = common.hull_z_keel(y)
    z_c = common.hull_z_chine(y)
    z_t = common.hull_z_top(y)
    z_sh = common.hull_z_shoulder(y)
    p_fl = common.hull_bottom_flare_exponent(y)

    half = []
    # Keel -> Chine
    for i in range(7):
        u = i / 6.0
        half.append(Vector((w * u, y, z_k + (z_c - z_k) * (u ** p_fl))))
    # Chine -> Shoulder
    for i in range(1, 7):
        t = i / 6.0
        bulge = 1.0 + 0.018 * math.sin(math.pi * t)
        half.append(Vector((w * bulge, y, z_c + (z_sh - z_c) * t)))
    # Shoulder -> Top (or Canopy top)
    z_crown = common.hull_z_canopy_top(y) if (common.Y_CANOPY_AFT <= y <= 20.55) else z_t
    for i in range(1, 7):
        ang = (i / 6.0) * (math.pi * 0.5)
        half.append(Vector((w * math.cos(ang), y, z_sh + (z_crown - z_sh) * math.sin(ang))))

    full = list(half)
    for pt in reversed(half[1:-1]):
        full.append(Vector((-pt.x, pt.y, pt.z)))
    return full


def build_skeleton_fx(root, mat_rib):
    """Create 24 wireframe hull cross-section ribs and 2 longitudinal spines in 07_Assembly_FX."""
    col = common.ensure_collection("07_Assembly_FX", clear=True)

    # 24 cross-section ribs from nose (+20.4) to tail (-20.0)
    n_ribs = 24
    rib_ys = [20.4 - i * (40.4 / (n_ribs - 1)) for i in range(n_ribs)]
    for idx, y in enumerate(rib_ys):
        pts_w = _sample_hull_ring_world(y)
        center = sum(pts_w, Vector((0.0, 0.0, 0.0))) / len(pts_w)
        pts_local = [p - center for p in pts_w]

        bm = bmesh.new()
        _sweep_tube(bm, pts_local, radius=0.058, n_sides=6, closed=True)
        obj = common.finalize_mesh_object(
            f"Rib_{idx:02d}", bm, col, materials=[mat_rib], location=center
        )
        obj.parent = root

        # Stagger appear nose-to-tail across Frame 3..64, vanish at Frame 126
        f_on = int(round(3 + idx * (56.0 / (n_ribs - 1))))
        f_done = f_on + 9
        _key_visibility(obj, show_frame=f_on, hide_frame=126)

        obj.scale = Vector((0.001, 0.001, 0.001))
        obj.keyframe_insert(data_path="scale", frame=f_on)
        obj.scale = Vector((1.0, 1.0, 1.0))
        obj.keyframe_insert(data_path="scale", frame=f_done)
        obj.keyframe_insert(data_path="scale", frame=102)
        obj.scale = Vector((0.88, 0.88, 0.88))
        obj.keyframe_insert(data_path="scale", frame=125)
        _set_interpolation(obj, "scale", "BEZIER", "AUTO_CLAMPED")

    # 2 longitudinal spines (Keel & Dorsal)
    spine_ys = [20.8 - i * (41.4 / 48.0) for i in range(49)]
    keel_pts = [Vector((0.0, y, common.hull_z_keel(y))) for y in spine_ys]
    dorsal_pts = [
        Vector((0.0, y, common.hull_z_canopy_top(y) if (common.Y_CANOPY_AFT <= y <= 20.55) else common.hull_z_top(y)))
        for y in spine_ys
    ]

    for s_name, pts_w in (("Rib_KeelSpine", keel_pts), ("Rib_DorsalSpine", dorsal_pts)):
        center = Vector((0.0, 0.0, 4.5))
        bm = bmesh.new()
        _sweep_tube(bm, [p - center for p in pts_w], radius=0.062, n_sides=6, closed=False)
        sobj = common.finalize_mesh_object(s_name, bm, col, materials=[mat_rib], location=center)
        sobj.parent = root
        _key_visibility(sobj, show_frame=1, hide_frame=126)
        sobj.scale = Vector((1.0, 0.001, 1.0))
        sobj.keyframe_insert(data_path="scale", frame=1)
        sobj.scale = Vector((1.0, 1.0, 1.0))
        sobj.keyframe_insert(data_path="scale", frame=60)
        sobj.keyframe_insert(data_path="scale", frame=102)
        sobj.scale = Vector((0.88, 0.94, 0.88))
        sobj.keyframe_insert(data_path="scale", frame=125)
        _set_interpolation(sobj, "scale", "BEZIER", "AUTO_CLAMPED")


# ---------------------------------------------------------------------------
# Split Windows_Main into 16 Connected-Island Y-Wave Chunks (Frame 200..270)
# ---------------------------------------------------------------------------
def split_windows_for_wave(root, n_buckets: int = 16):
    """Split Windows_Main inside the assembly scene into nose-to-tail wave chunks without tearing frames."""
    win_obj = bpy.data.objects.get("Windows_Main")
    if win_obj is None:
        return []

    col = bpy.data.collections.get("03_Windows") or bpy.context.scene.collection
    mats = list(win_obj.data.materials)

    bm_src = bmesh.new()
    bm_src.from_mesh(win_obj.data)
    bm_src.verts.ensure_lookup_table()
    bm_src.faces.ensure_lookup_table()

    # Connected face islands via shared vertices
    visited = set()
    islands = []
    for f in bm_src.faces:
        if f in visited:
            continue
        stack = [f]
        comp = []
        visited.add(f)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for v in cur.verts:
                for nf in v.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        stack.append(nf)
        # Island centroid in world space
        pts = [v.co for cf in comp for v in cf.verts]
        c_pos = sum(pts, Vector((0.0, 0.0, 0.0))) / len(pts)
        islands.append((c_pos.y, comp))

    y_vals = [isl[0] for isl in islands]
    y_max = max(y_vals) + 0.01
    y_min = min(y_vals) - 0.01
    span_y = max(1e-3, y_max - y_min)

    buckets = [[] for _ in range(n_buckets)]
    for cy, comp in islands:
        idx = int(((y_max - cy) / span_y) * n_buckets)
        idx = max(0, min(n_buckets - 1, idx))
        buckets[idx].extend(comp)

    wave_objs = []
    wave_idx = 0
    for b_faces in buckets:
        if not b_faces:
            continue
        # Compute chunk center from all vertices in this Y-band
        vert_set = {v for f in b_faces for v in f.verts}
        xs = [v.co.x for v in vert_set]
        ys = [v.co.y for v in vert_set]
        zs = [v.co.z for v in vert_set]
        center = Vector((
            0.5 * (min(xs) + max(xs)),
            0.5 * (min(ys) + max(ys)),
            0.5 * (min(zs) + max(zs)),
        ))

        bm_chunk = bmesh.new()
        v_map = {}
        for f in b_faces:
            new_verts = []
            for v in f.verts:
                nv = v_map.get(v.index)
                if nv is None:
                    nv = bm_chunk.verts.new(v.co - center)
                    v_map[v.index] = nv
                new_verts.append(nv)
            nf = bm_chunk.faces.new(new_verts)
            nf.material_index = f.material_index
            nf.smooth = f.smooth

        chunk_obj = common.finalize_mesh_object(
            f"WinWave_{wave_idx:02d}",
            bm_chunk,
            col,
            materials=mats,
            edge_split=False,
            subdiv_levels=0,
            location=center,
        )
        chunk_obj.parent = root
        wave_objs.append(chunk_obj)
        wave_idx += 1

    bm_src.free()

    # Remove unsplit Windows_Main from assembly scene only
    old_mesh = win_obj.data
    bpy.data.objects.remove(win_obj, do_unlink=True)
    if old_mesh and old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)

    return wave_objs


# ---------------------------------------------------------------------------
# Smooth Orbiting Cam_Showcase (Frame 1..480)
# ---------------------------------------------------------------------------
def build_showcase_camera():
    studio = common.ensure_collection("00_Studio", clear=False)

    # Remove previous showcase camera/target if re-run
    for name in ("Cam_Showcase", "Cam_Showcase_Target"):
        old = bpy.data.objects.get(name)
        if old is not None:
            data = old.data
            bpy.data.objects.remove(old, do_unlink=True)
            if isinstance(data, bpy.types.Camera) and data.users == 0:
                bpy.data.cameras.remove(data)

    tgt = bpy.data.objects.new("Cam_Showcase_Target", None)
    tgt.empty_display_type = "SPHERE"
    tgt.empty_display_size = 0.8
    studio.objects.link(tgt)

    tgt_keys = [
        (1,   Vector((0.0,  2.0, 4.8))),
        (140, Vector((0.0,  6.0, 6.2))),
        (280, Vector((0.0,  1.0, 5.2))),
        (400, Vector((0.0, -2.0, 5.6))),
        (462, Vector((0.0,  0.0, 5.2))),
        (480, Vector((0.0,  0.0, 5.2))),
    ]
    for fr, pos in tgt_keys:
        tgt.location = pos
        tgt.keyframe_insert(data_path="location", frame=fr)
    _set_interpolation(tgt, "location", "BEZIER", "AUTO_CLAMPED")

    cdata = bpy.data.cameras.new("Cam_Showcase")
    cdata.type = "PERSP"
    cdata.lens = 33.0
    cdata.clip_start = 0.2
    cdata.clip_end = 600.0

    cam = bpy.data.objects.new("Cam_Showcase", cdata)
    studio.objects.link(cam)

    track = cam.constraints.new(type="TRACK_TO")
    track.target = tgt
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    # Smooth 360° orbital sweep ending at exact 1946 Cam_Poster position (-43.0, 42.5, 5.2)
    cam_waypoints = [
        (1,   Vector((36.0,  34.0, 15.0)), 34.0),
        (55,  Vector((48.0,  14.0, 12.0)), 34.0),
        (110, Vector((44.0, -26.0, 16.0)), 34.0),
        (165, Vector((18.0, -48.0, 22.0)), 33.0),
        (220, Vector((-26.0, -46.0, 19.0)), 33.0),
        (275, Vector((-52.0, -22.0, 14.0)), 32.0),
        (330, Vector((-54.0,  14.0, 15.5)), 31.0),
        (385, Vector((-32.0,  46.0, 21.0)), 32.0),
        (430, Vector((-14.0,  52.0, 10.5)), 33.0),
        (465, Vector((-43.0,  42.5,  5.2)), 33.0),
        (480, Vector((-43.0,  42.5,  5.2)), 33.0),
    ]
    for fr, pos, lens in cam_waypoints:
        cam.location = pos
        cam.keyframe_insert(data_path="location", frame=fr)
        cdata.lens = lens
        cdata.keyframe_insert(data_path="lens", frame=fr)

    _set_interpolation(cam, "location", "BEZIER", "AUTO_CLAMPED")
    if cdata.animation_data and cdata.animation_data.action:
        for fc in _iter_fcurves(cdata.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"
            fc.update()

    bpy.context.scene.camera = cam
    return cam


# ---------------------------------------------------------------------------
# Master Assembly Sequence Builder
# ---------------------------------------------------------------------------
def build_assembly():
    proj = Path(__file__).resolve().parent.parent
    src_blend = proj / "scene" / "george_shepherd_plane.blend"
    dst_blend = proj / "scene" / "george_shepherd_assembly.blend"

    if not src_blend.exists():
        raise FileNotFoundError(f"Source blend not found: {src_blend}")

    # Load clean approved plane file so original .blend and .glb remain untouched
    bpy.ops.wm.open_mainfile(filepath=str(src_blend))

    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 480
    scene.render.fps = 24
    scene.frame_set(1)

    root = bpy.data.objects.get("Plane_Root")
    if root is None:
        raise RuntimeError("Plane_Root missing in george_shepherd_plane.blend")

    mat_rib = _get_skeleton_material()

    # 1) Frame 1 - 70 : Wireframe Hull Skeleton Ribs
    build_skeleton_fx(root, mat_rib)

    # 2) Frame 70 - 130 : Solid Main Hull Shell
    hull = bpy.data.objects.get("Fuselage_Hull")
    if hull:
        _animate_slide_in(hull, 70, 124, offset_loc=Vector((0.0, 0.0, -1.6)), start_scale=0.88)

    # 3) Frame 130 - 200 : Observation Canopy Interior, Frame, Glass & Loop Antenna
    for name, f0, f1, dz, sc in (
        ("Canopy_Interior", 130, 154, 2.4, 0.88),
        ("Canopy_Frame",    148, 174, 3.0, 0.92),
        ("Canopy_Glass",    168, 188, 2.2, 0.95),
        ("Loop_Antenna",    184, 200, 1.0, 0.01),
    ):
        obj = bpy.data.objects.get(name)
        if obj:
            _animate_slide_in(obj, f0, f1, offset_loc=Vector((0.0, 0.0, dz)), start_scale=sc)

    # 4) Frame 200 - 270 : Nose-to-Tail Wave of 4-Tier Windows
    wave_objs = split_windows_for_wave(root, n_buckets=16)
    n_w = max(1, len(wave_objs))
    for idx, wobj in enumerate(wave_objs):
        f0 = int(round(200 + idx * (56.0 / max(1, n_w - 1))))
        f1 = f0 + 10
        _animate_slide_in(wobj, f0, f1, offset_loc=Vector((0.0, 0.0, 0.0)), start_scale=0.001)

    # 5) Frame 270 - 370 : Wings, LE Windows, V-Struts, Floats, Engines & Spinning 3-Blade Props
    wings_anim = [
        ("Wing_L",          270, 298, Vector((-7.0, 0.0, 0.0)), 0.88),
        ("Wing_R",          270, 298, Vector(( 7.0, 0.0, 0.0)), 0.88),
        ("Wing_LE_Windows", 292, 306, Vector(( 0.0, 0.8, 0.0)), 0.95),
        ("Float_Struts_L",  302, 318, Vector(( 0.0, 0.0, 1.8)), 0.92),
        ("Float_Struts_R",  302, 318, Vector(( 0.0, 0.0, 1.8)), 0.92),
        ("Float_L",         312, 330, Vector(( 0.0, 0.0, -3.2)), 0.88),
        ("Float_R",         312, 330, Vector(( 0.0, 0.0, -3.2)), 0.88),
        ("Engine_L1",       322, 338, Vector(( 0.0, 4.5, 0.0)), 0.90),
        ("Engine_R1",       322, 338, Vector(( 0.0, 4.5, 0.0)), 0.90),
        ("Engine_L2",       332, 348, Vector(( 0.0, 4.5, 0.0)), 0.90),
        ("Engine_R2",       332, 348, Vector(( 0.0, 4.5, 0.0)), 0.90),
    ]
    for name, f0, f1, off, sc in wings_anim:
        obj = bpy.data.objects.get(name)
        if obj:
            _animate_slide_in(obj, f0, f1, offset_loc=off, start_scale=sc)

    # 4 Three-Blade Propellers mount & spin continuously around local Y
    prop_specs = [
        ("Prop_L1", 344, 358, +1.0),
        ("Prop_R1", 344, 358, -1.0),
        ("Prop_L2", 352, 366, +1.0),
        ("Prop_R2", 352, 366, -1.0),
    ]
    spin_rate_rad_per_frame = (1.6 * 2.0 * math.pi) / 24.0  # 1.6 rev/sec @ 24 fps
    for pname, f_on, f_seat, spin_dir in prop_specs:
        pobj = bpy.data.objects.get(pname)
        if not pobj:
            continue
        base_rot_y = pobj.rotation_euler.y
        _animate_slide_in(pobj, f_on, f_seat, offset_loc=Vector((0.0, 3.2, 0.0)), start_scale=0.85)

        f_spin_start = f_seat - 2
        f_ramp_end = f_spin_start + 16
        ramp_delta = spin_dir * spin_rate_rad_per_frame * 8.0  # smooth 1/2 speed ramp over 16 frames
        end_delta = ramp_delta + spin_dir * spin_rate_rad_per_frame * (480 - f_ramp_end)

        pobj.rotation_euler.y = base_rot_y
        pobj.keyframe_insert(data_path="rotation_euler", index=1, frame=f_spin_start)
        pobj.rotation_euler.y = base_rot_y + ramp_delta
        pobj.keyframe_insert(data_path="rotation_euler", index=1, frame=f_ramp_end)
        pobj.rotation_euler.y = base_rot_y + end_delta
        pobj.keyframe_insert(data_path="rotation_euler", index=1, frame=480)

        _set_interpolation(pobj, "rotation_euler", "BEZIER", "AUTO_CLAMPED", f_spin_start, f_ramp_end)
        _set_interpolation(pobj, "rotation_euler", "LINEAR", "AUTO", f_ramp_end, 480)

    # 6) Frame 370 - 442 : Tail Assembly, Nose Emblem, Dorsal Details, Nav Lights, Door & Ramp
    tail_details = [
        ("Tail_Vertical",      370, 392, Vector((0.0,  0.0, 5.5)), 0.90),
        ("Tail_Rudder_Hinges", 374, 392, Vector((0.0,  0.0, 5.5)), 0.90),
        ("Tail_Horizontal",    382, 402, Vector((0.0, -4.5, 0.0)), 0.90),
        ("Nose_Emblem",        396, 414, Vector((0.0,  3.2, 0.0)), 0.85),
        ("Dorsal_Astro_Dome",  404, 418, Vector((0.0,  0.0, 1.2)), 0.50),
        ("Dorsal_Antennas",    406, 420, Vector((0.0,  0.0, 1.2)), 0.20),
        ("Dorsal_Hatches",     408, 420, Vector((0.0,  0.0, 0.4)), 0.95),
        ("Nav_Lights",         410, 422, Vector((0.0,  0.0, 0.6)), 0.20),
    ]
    for name, f0, f1, off, sc in tail_details:
        obj = bpy.data.objects.get(name)
        if obj:
            _animate_slide_in(obj, f0, f1, offset_loc=off, start_scale=sc)

    # Boarding Door appears CLOSED at Frame 410, then swings OPEN 0 -> 168 deg over Frame 414..432
    door = bpy.data.objects.get("Boarding_Door")
    if door:
        _key_visibility(door, show_frame=410)
        door.scale = Vector((0.01, 0.01, 0.01))
        door.keyframe_insert(data_path="scale", frame=410)
        door.scale = Vector((1.0, 1.0, 1.0))
        door.keyframe_insert(data_path="scale", frame=414)
        _set_interpolation(door, "scale", "BEZIER", "AUTO_CLAMPED")

        door.rotation_euler = (0.0, 0.0, 0.0)
        door.keyframe_insert(data_path="rotation_euler", frame=414)
        door.rotation_euler = (0.0, 0.0, math.radians(168.0))
        door.keyframe_insert(data_path="rotation_euler", frame=432)
        _set_interpolation(door, "rotation_euler", "BEZIER", "AUTO_CLAMPED")

    # Boarding Ramp appears STOWED (-90 deg) at Frame 424, unfolds OUTWARD (-90 -> +24 deg) over Frame 426..442
    ramp = bpy.data.objects.get("Boarding_Ramp")
    if ramp:
        _key_visibility(ramp, show_frame=424)
        ramp.rotation_euler = (0.0, math.radians(-90.0), 0.0)
        ramp.keyframe_insert(data_path="rotation_euler", frame=426)
        ramp.rotation_euler = (0.0, math.radians(24.0), 0.0)
        ramp.keyframe_insert(data_path="rotation_euler", frame=442)
        _set_interpolation(ramp, "rotation_euler", "BEZIER", "AUTO_CLAMPED")

    # 7) Smooth Orbiting Cam_Showcase landing at exact 1946 poster angle
    build_showcase_camera()

    # Reset timeline to Frame 1 so user hits Space and watches from start
    scene.frame_set(1)

    dst_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(dst_blend))
    print(f"[09_replay_assembly] Saved 480-frame showcase: {dst_blend} ({dst_blend.stat().st_size} bytes)")
    print(f"[09_replay_assembly] Window wave chunks: {len(wave_objs)} | FPS: {scene.render.fps}")


if __name__ == "__main__":
    build_assembly()
