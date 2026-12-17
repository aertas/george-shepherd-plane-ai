"""
02_hull.py — Parametric Chined V-Hull with Concave Bow Flare, Hydrodynamic Step,
Open Canopy Well, Recessed Port Boarding Doorway, and Crisp Red/Yellow Waterline.

Collection: 01_Hull
"""

import importlib
import math
import bpy
import bmesh
from mathutils import Vector

import common
importlib.reload(common)


def _build_station_list():
    """Dense Y stations from nose (+21.0) to tail (-21.0), including exact feature cuts."""
    ys = set()
    # Nose tip and bow flare (very dense)
    for y in [
        21.00, 20.96, 20.88, 20.78, 20.65, 20.50, 20.30, 20.05, 19.75, 19.40,
        19.00, 18.55, 18.05, 17.50, 16.90, 16.25, 15.55, 14.80, 14.00, 13.10,
    ]:
        ys.add(round(y, 4))

    # Mid-forward hull & canopy transition (13.0 -> 1.5)
    for y in [
        12.20, 11.40, 10.70, 10.35, 10.22, 10.16, 10.06, 9.92, 9.75, 9.55,
        9.30, 9.00, 8.65, 8.25, 7.80, 7.00, 6.20, 5.40,
        4.70, common.DOOR_Y_MAX, 4.30, 4.00, 3.70, common.DOOR_Y_MIN, 3.30,
        2.60, 2.00, 1.56, 1.505,
    ]:
        ys.add(round(y, 4))

    # Hydrodynamic step at Y = 1.50 (dual station for crisp vertical step face)
    # Represented as 1.5001 (forward) and 1.4999 (aft)
    ys.add(1.5001)
    ys.add(1.4999)

    # Aft planing bottom & stern tuck & tailcone
    for y in [
        1.44, 0.80, 0.00, -1.00, -2.00, -3.20, -4.40, -5.60, -6.80, -8.00,
        -9.20, -10.40, -11.60, -12.60, common.Y_STERN_TUCK, -13.80, -14.80,
        -15.80, -16.80, -17.80, -18.70, -19.50, -20.15, -20.60, -20.88, -21.00,
    ]:
        ys.add(round(y, 4))

    return sorted(ys, reverse=True)


def _sample_half_ring(y: float, is_fwd_step: bool = True):
    """
    Sample ordered half-ring points from bottom keel (0) -> chine -> upper wall -> top/sill.
    Returns list of (Vector(x, y, z), tag) for +X starboard side (mirror X for port).
    Fixed count = 25 points (24 intervals) so every station connects as clean quads:
      - 0..8   : keel -> chine (9 pts, idx 8 is exact chine)
      - 9..16  : chine -> shoulder (idx 10 = DOOR_Z_MIN, idx 13 = DOOR_Z_MAX when in door zone)
      - 17..24 : shoulder -> top centerline (or canopy sill + well when inside canopy bay)
    """
    y_eval = (common.Y_STEP + 0.005) if (abs(y - common.Y_STEP) < 0.01 and is_fwd_step) else (
        (common.Y_STEP - 0.005) if (abs(y - common.Y_STEP) < 0.01 and not is_fwd_step) else y
    )

    w = common.hull_half_width(y_eval)
    z_k = common.hull_z_keel(y_eval)
    z_c = common.hull_z_chine(y_eval)
    z_t = common.hull_z_top(y_eval)
    p_flare = common.hull_bottom_flare_exponent(y_eval)

    pts = []

    # 1) Keel -> Chine (indices 0..8, 8 intervals)
    n_bot = 8
    for i in range(n_bot + 1):
        u = i / n_bot
        x = w * u
        z = z_k + (z_c - z_k) * (u ** p_flare)
        tag = "keel" if i == 0 else ("chine" if i == n_bot else "bottom")
        pts.append((Vector((x, y, z)), tag))

    # 2) Chine -> Side Shoulder (indices 9..16, 8 intervals)
    z_sh = common.hull_z_shoulder(y_eval)

    # Fixed Z anchors along side wall so doorway Z=0.85..2.75 aligns cleanly when z_c < 0.70
    n_side = 8
    # Build smooth Z values from z_c (excl) to z_sh (incl)
    # Use exact door heights in mid-hull (Y in [-2..10]) so doorway cuts are clean
    side_zs = []
    if -1.0 <= y_eval <= 9.0 and z_c < common.DOOR_Z_MIN - 0.15 and z_sh > common.DOOR_Z_MAX + 0.4:
        # Anchor idx 2 -> DOOR_Z_MIN, idx 5 -> DOOR_Z_MAX
        z_mid1 = common.DOOR_Z_MIN
        z_mid2 = common.DOOR_Z_MAX
        side_zs = [
            z_c + 0.50 * (z_mid1 - z_c),
            z_mid1,
            z_mid1 + (z_mid2 - z_mid1) * (1.0 / 3.0),
            z_mid1 + (z_mid2 - z_mid1) * (2.0 / 3.0),
            z_mid2,
            z_mid2 + (z_sh - z_mid2) * (1.0 / 3.0),
            z_mid2 + (z_sh - z_mid2) * (2.0 / 3.0),
            z_sh,
        ]
    else:
        for i in range(1, n_side + 1):
            t = i / n_side
            side_zs.append(z_c + (z_sh - z_c) * t)

    for idx_s, z in enumerate(side_zs):
        t = (z - z_c) / max(1e-5, z_sh - z_c)
        bulge = 1.0 + 0.018 * math.sin(math.pi * t)
        x = w * bulge
        tag = "shoulder" if idx_s == n_side - 1 else "side"
        pts.append((Vector((x, y, z)), tag))

    # 3) Shoulder -> Top Centerline (indices 17..24, 8 intervals)
    n_top = 8
    for i in range(1, n_top + 1):
        t = i / n_top
        ang = t * (math.pi * 0.5)
        x = w * math.cos(ang)
        z = z_sh + (z_t - z_sh) * math.sin(ang)
        tag = "top_center" if i == n_top else "crown"
        pts.append((Vector((x, y, z)), tag))

    return pts  # length = 25


def _split_redline_edges(bm: bmesh.types.BMesh):
    """Split quads crossing z = hull_z_redline(y) cleanly with bmesh.utils.edge_split + face_split."""
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    def _signed_dist(co: Vector) -> float:
        if co.y < -14.50:
            return 1.0  # keep aft tailcone yellow
        return co.z - common.hull_z_redline(co.y)

    # Nudge vertices lying almost exactly on the seam to guarantee clean crossings
    eps_snap = 0.015
    for v in bm.verts:
        if v.co.y >= -14.50:
            zr = common.hull_z_redline(v.co.y)
            dz = v.co.z - zr
            if abs(dz) < eps_snap:
                v.co.z = zr + (eps_snap if dz >= 0.0 else -eps_snap)

    # Collect edges crossing the redline surface and split each cleanly in-place
    crossing = []
    for e in list(bm.edges):
        v0, v1 = e.verts
        # Skip vertical step drop edge itself
        if abs(v0.co.y - common.Y_STEP) < 0.006 and abs(v1.co.y - common.Y_STEP) < 0.006:
            continue
        d0 = _signed_dist(v0.co)
        d1 = _signed_dist(v1.co)
        if d0 * d1 < 0.0:
            fac = max(0.04, min(0.96, abs(d0) / (abs(d0) + abs(d1))))
            crossing.append((e, v0, v1, fac))

    split_verts = set()
    for e, v0, v1, fac in crossing:
        if not e.is_valid:
            continue
        # Ensure fac corresponds to edge's actual v0
        if e.verts[0] != v0:
            fac = 1.0 - fac
        _, new_v = bmesh.utils.edge_split(e, e.verts[0], fac)
        new_v.co.z = common.hull_z_redline(new_v.co.y)
        split_verts.add(new_v)

    # Split each face that has two split vertices across its boundary
    bm.faces.ensure_lookup_table()
    for f in list(bm.faces):
        if not f.is_valid:
            continue
        sv = [v for v in f.verts if v in split_verts]
        if len(sv) == 2:
            try:
                bmesh.utils.face_split(f, sv[0], sv[1])
            except ValueError:
                pass


def _carve_canopy_well(bm: bmesh.types.BMesh, mat_yellow_idx: int, mat_floor_idx: int, mat_dark_idx: int):
    """Replace the solid upper crown inside Y in [10.35, 20.35] with an open recessed deck tub."""
    bm.faces.ensure_lookup_table()
    well_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        if 10.35 <= c.y <= 20.40:
            w = common.hull_half_width(c.y)
            zt = common.hull_z_top(c.y)
            if c.z >= zt - 0.34 and abs(c.x) < max(0.25, w * 0.86):
                well_faces.append(f)

    if not well_faces:
        return

    res = bmesh.ops.extrude_face_region(bm, geom=well_faces)
    extruded_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    extruded_faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]

    for v in extruded_verts:
        v.co.z = 7.22
        v.co.x *= 0.93

    for f in extruded_faces:
        f.material_index = mat_floor_idx

    extruded_set = set(extruded_faces)
    for g in res["geom"]:
        if isinstance(g, bmesh.types.BMFace) and g not in extruded_set:
            g.material_index = mat_dark_idx

    bmesh.ops.delete(bm, geom=well_faces, context="FACES")


def _carve_port_doorway(bm: bmesh.types.BMesh, mat_dark_idx: int):
    """Extrude inward (-X -> +X) the port boarding doorway pocket at Y=[3.35, 4.65], Z=[0.85, 2.75]."""
    bm.faces.ensure_lookup_table()
    door_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        if (
            c.x < -2.5
            and common.DOOR_Y_MIN + 0.02 <= c.y <= common.DOOR_Y_MAX - 0.02
            and common.DOOR_Z_MIN + 0.02 <= c.z <= common.DOOR_Z_MAX - 0.02
        ):
            door_faces.append(f)

    if not door_faces:
        return

    res = bmesh.ops.extrude_face_region(bm, geom=door_faces)
    extruded_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    for v in extruded_verts:
        v.co.x += 1.90  # Push inward toward cabin centerline (encloses stowed boarding ladder)

    for g in res["geom"]:
        if isinstance(g, bmesh.types.BMFace):
            g.material_index = mat_dark_idx

    # Mark doorway frame edges sharp
    for f in door_faces:
        for e in f.edges:
            e.smooth = False

    bmesh.ops.delete(bm, geom=door_faces, context="FACES")


def build_hull():
    col = common.ensure_collection("01_Hull", clear=True)
    mats = common.ensure_all_materials(refresh=False)
    mat_list = [
        mats["Mat_Yellow"],        # 0
        mats["Mat_Red"],           # 1
        mats["Mat_InteriorFloor"], # 2
        mats["Mat_InteriorDark"],  # 3
    ]

    stations = _build_station_list()
    # Build ordered list of (y, is_fwd_step, ring_pts_full)
    # Full closed ring per station:
    #   bottom-center (0) -> stbd chine (8) -> stbd top (24) -> port crown (25..40) -> port bottom (41..47)
    rings = []
    for y in stations:
        is_fwd = y >= common.Y_STEP
        half = _sample_half_ring(y, is_fwd_step=is_fwd)  # 25 pts: 0=keel, 8=chine, 24=top_center
        # Full ring of 48 unique vertices around cross-section:
        # 0: keel(0), 1..23: starboard 1..23, 24: top(24), 25..47: port 23..1
        full = []
        for idx, (pt, tag) in enumerate(half):
            full.append((pt.copy(), tag, "S" if 0 < idx < 24 else "C"))
        for idx in range(23, 0, -1):
            pt, tag = half[idx]
            full.append((Vector((-pt.x, pt.y, pt.z)), tag, "P"))
        rings.append((y, full))

    bm = bmesh.new()
    bm_rings = []
    n_ring = len(rings[0][1])

    for y, full in rings:
        v_ring = []
        for pt, tag, side_lbl in full:
            v = bm.verts.new(pt)
            v_ring.append((v, tag))
        bm_rings.append((y, v_ring))

    bm.verts.ensure_lookup_table()

    # Connect adjacent station rings into quads
    for r_idx in range(len(bm_rings) - 1):
        y0, r0 = bm_rings[r_idx]
        y1, r1 = bm_rings[r_idx + 1]
        is_step_wall = abs(y0 - 1.5001) < 0.002 and abs(y1 - 1.4999) < 0.002

        for i in range(n_ring):
            ni = (i + 1) % n_ring
            v00, t00 = r0[i]
            v01, t01 = r0[ni]
            v11, t11 = r1[ni]
            v10, t10 = r1[i]

            # Collapse degenerate nose/tail tip rings smoothly into triangles
            verts_quad = [v00, v01, v11, v10]
            unique_v = []
            for v in verts_quad:
                if not unique_v or (v.co - unique_v[-1].co).length > 1e-5:
                    unique_v.append(v)
            if len(unique_v) > 2 and (unique_v[0].co - unique_v[-1].co).length < 1e-5:
                unique_v.pop()

            if len(unique_v) >= 3:
                try:
                    f = bm.faces.new(unique_v)
                    f.smooth = True
                except ValueError:
                    pass

        # Mark step wall loop edges sharp
        if is_step_wall:
            for i in range(n_ring):
                v_a = r0[i][0]
                v_b = r0[(i + 1) % n_ring][0]
                e = bm.edges.get((v_a, v_b))
                if e:
                    e.smooth = False
                v_c = r1[i][0]
                v_d = r1[(i + 1) % n_ring][0]
                e2 = bm.edges.get((v_c, v_d))
                if e2:
                    e2.smooth = False

    bm.edges.ensure_lookup_table()
    # Mark longitudinal chine & keel edges sharp
    for r_idx in range(len(bm_rings) - 1):
        _, r0 = bm_rings[r_idx]
        _, r1 = bm_rings[r_idx + 1]
        for idx, (_, tag) in enumerate(r0):
            if tag in ("chine", "keel"):
                e = bm.edges.get((r0[idx][0], r1[idx][0]))
                if e:
                    e.smooth = False

    # Clean up tiny degenerate tip vertices
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)

    # Split along curved red/yellow waterline
    _split_redline_edges(bm)

    # Assign yellow / red materials by face centroid vs hull_z_redline(y)
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y >= -14.50 and c.z < common.hull_z_redline(c.y):
            f.material_index = 1  # Mat_Red
        else:
            f.material_index = 0  # Mat_Yellow

    # Recess canopy observation well and port boarding doorway
    _carve_canopy_well(bm, mat_yellow_idx=0, mat_floor_idx=2, mat_dark_idx=3)
    _carve_port_doorway(bm, mat_dark_idx=3)

    # Finalize object
    hull_obj = common.finalize_mesh_object(
        "Fuselage_Hull",
        bm,
        col,
        materials=mat_list,
        edge_split=True,
        subdiv_levels=0,
    )
    print(
        f"[02_hull] Built Fuselage_Hull: {len(hull_obj.data.vertices)} verts, "
        f"{len(hull_obj.data.polygons)} polys."
    )
    return hull_obj


if __name__ == "__main__":
    build_hull()
