"""
04_windows.py — 4-Tier Conforming Recessed Cabin Windows, Upper Shoulder Portholes,
Port Open Boarding Door, and Port Boarding Ladder/Ramp.

Collection: 03_Windows
"""

import importlib
import math
import bpy
import bmesh
from mathutils import Vector, Matrix

import common
importlib.reload(common)


# ---------------------------------------------------------------------------
# Surface-Conforming Window Helpers
# ---------------------------------------------------------------------------
def _sample_polyline_arc_lengths(ring):
    """Compute cumulative arc lengths along an ordered list of (point, normal)."""
    s_list = [0.0]
    for i in range(1, len(ring)):
        s_list.append(s_list[-1] + (ring[i][0] - ring[i - 1][0]).length)
    return s_list


def _interp_polyline_at_s(ring, s_list, s_target: float):
    """Interpolate (point, normal) at arc length s_target along ring."""
    if s_target <= 0.0:
        return ring[0][0].copy(), ring[0][1].copy()
    if s_target >= s_list[-1]:
        return ring[-1][0].copy(), ring[-1][1].copy()

    lo = 0
    hi = len(s_list) - 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if s_list[mid] <= s_target:
            lo = mid
        else:
            hi = mid

    ds = max(1e-6, s_list[lo + 1] - s_list[lo])
    t = (s_target - s_list[lo]) / ds
    p = ring[lo][0].lerp(ring[lo + 1][0], t)
    n = ring[lo][1].lerp(ring[lo + 1][1], t)
    if n.length > 1e-6:
        n.normalize()
    return p, n


def _sample_nose_skin_vertical_col(p_mid: Vector, z_target: float):
    """
    Given a point p_mid on the mid-height nose-wrap curve, find the hull skin
    (point, normal) at z_target directly above/below p_mid (same Y on sides, same X on front nose),
    eliminating arc-length drift / parallelogram skew.
    """
    if abs(p_mid.x) >= 0.45:
        side = -1 if p_mid.x < 0.0 else 1
        return common.hull_surface_point_and_normal(p_mid.y, z_target, side=side)

    # Front nose face (|x| < 0.45): find Y where hull_x_at(y, z_target) == |p_mid.x|
    x_abs = abs(p_mid.x)
    y_lo = 19.5
    y_hi = common.Y_NOSE
    for _ in range(28):
        y_m = 0.5 * (y_lo + y_hi)
        if common.hull_x_at(y_m, z_target) > x_abs:
            y_lo = y_m
        else:
            y_hi = y_m
    y_hit = 0.5 * (y_lo + y_hi)
    if x_abs < 0.05:
        return Vector((p_mid.x, y_hit, z_target)), Vector((0.0, 1.0, 0.0))
    side = -1 if p_mid.x < 0.0 else 1
    return common.hull_surface_point_and_normal(y_hit, z_target, side=side)


def _add_curved_rect_window_nose(
    bm: bmesh.types.BMesh,
    ring_mid,
    s_mid,
    z_c: float,
    half_h: float,
    s_center_mid: float,
    half_w: float,
    frame_border: float = 0.036,
    mat_frame: int = 0,
    mat_glass: int = 1,
):
    """
    Build one curved rectangular window centered at arc-length s_center_mid on the nose-wrap curve,
    sampling top/bottom at the exact same horizontal position so mullions remain strictly vertical.
    """
    cols_u = (-1.0, 0.0, 1.0)
    z_out_bot = z_c - half_h - frame_border
    z_in_bot = z_c - half_h
    z_in_top = z_c + half_h
    z_out_top = z_c + half_h + frame_border

    # Sample 3 columns along mid-line for outer width and inner width
    col_mid_out = [_interp_polyline_at_s(ring_mid, s_mid, s_center_mid + u * (half_w + frame_border)) for u in cols_u]
    col_mid_in = [_interp_polyline_at_s(ring_mid, s_mid, s_center_mid + u * half_w) for u in cols_u]

    def _build_3x3(col_pts, z_bot, z_top, off_n):
        rows = [[], [], []]
        for p_m, n_m in col_pts:
            pb, nb = _sample_nose_skin_vertical_col(p_m, z_bot)
            pt, nt = _sample_nose_skin_vertical_col(p_m, z_top)
            rows[0].append(pb + nb * off_n)
            rows[1].append(p_m + n_m * off_n)
            rows[2].append(pt + nt * off_n)
        return rows

    g_out_back = _build_3x3(col_mid_out, z_out_bot, z_out_top, -0.045)
    g_out_front = _build_3x3(col_mid_out, z_out_bot, z_out_top, 0.026)
    g_in_front = _build_3x3(col_mid_in, z_in_bot, z_in_top, 0.026)
    g_in_glass = _build_3x3(col_mid_in, z_in_bot, z_in_top, 0.013)

    # Glass quads
    gv = [[bm.verts.new(g_in_glass[r][c]) for c in range(3)] for r in range(3)]
    for r in range(2):
        for c in range(2):
            f = bm.faces.new((gv[r][c], gv[r][c + 1], gv[r + 1][c + 1], gv[r + 1][c]))
            f.material_index = mat_glass
            f.smooth = False

    def _ring_8(g):
        return [
            g[0][0], g[0][1], g[0][2],
            g[1][2],
            g[2][2], g[2][1], g[2][0],
            g[1][0],
        ]

    v_ob = [bm.verts.new(p) for p in _ring_8(g_out_back)]
    v_of = [bm.verts.new(p) for p in _ring_8(g_out_front)]
    v_if = [bm.verts.new(p) for p in _ring_8(g_in_front)]
    v_ig = [bm.verts.new(p) for p in _ring_8(g_in_glass)]

    for i in range(8):
        ni = (i + 1) % 8
        for a, b in ((v_ob, v_of), (v_of, v_if), (v_if, v_ig)):
            f = bm.faces.new((a[i], a[ni], b[ni], b[i]))
            f.material_index = mat_frame
            f.smooth = False


def _add_side_rect_window(
    bm: bmesh.types.BMesh,
    y_c: float,
    z_c: float,
    side: int,
    half_w: float,
    half_h: float,
    frame_border: float = 0.042,
    mat_frame: int = 0,
    mat_glass: int = 1,
):
    """Build a surface-conforming rectangular window at (y_c, z_c) on side (-1 port, +1 stbd)."""
    # Sample 3x3 points directly on hull skin; sign determines winding
    ys = (y_c - half_w, y_c, y_c + half_w)
    ys_out = (y_c - half_w - frame_border, y_c, y_c + half_w + frame_border)
    zs_out = (z_c - half_h - frame_border, z_c, z_c + half_h + frame_border)
    zs_in = (z_c - half_h, z_c, z_c + half_h)

    def _sample_grid(y_vals, z_vals, off_n):
        rows = []
        for z in z_vals:
            row = []
            for y in y_vals:
                p, n = common.hull_surface_point_and_normal(y, z, side=side)
                row.append(p + n * off_n)
            rows.append(row)
        return rows

    g_out_back = _sample_grid(ys_out, zs_out, -0.045)
    g_out_front = _sample_grid(ys_out, zs_out, 0.028)
    g_in_front = _sample_grid(ys, zs_in, 0.028)
    g_in_glass = _sample_grid(ys, zs_in, 0.014)

    # Glass quads
    gv = [[bm.verts.new(g_in_glass[r][c]) for c in range(3)] for r in range(3)]
    for r in range(2):
        for c in range(2):
            quad = (gv[r][c], gv[r][c + 1], gv[r + 1][c + 1], gv[r + 1][c])
            if side < 0:
                quad = tuple(reversed(quad))
            f = bm.faces.new(quad)
            f.material_index = mat_glass
            f.smooth = False

    def _ring_8(g):
        return [
            g[0][0], g[0][1], g[0][2],
            g[1][2],
            g[2][2], g[2][1], g[2][0],
            g[1][0],
        ]

    v_ob = [bm.verts.new(p) for p in _ring_8(g_out_back)]
    v_of = [bm.verts.new(p) for p in _ring_8(g_out_front)]
    v_if = [bm.verts.new(p) for p in _ring_8(g_in_front)]
    v_ig = [bm.verts.new(p) for p in _ring_8(g_in_glass)]

    for i in range(8):
        ni = (i + 1) % 8
        for a, b in ((v_ob, v_of), (v_of, v_if), (v_if, v_ig)):
            quad = (a[i], a[ni], b[ni], b[i])
            if side < 0:
                quad = tuple(reversed(quad))
            f = bm.faces.new(quad)
            f.material_index = mat_frame
            f.smooth = False


def _add_circular_porthole(
    bm: bmesh.types.BMesh,
    center: Vector,
    normal: Vector,
    r_inner: float = 0.14,
    r_outer: float = 0.19,
    mat_frame: int = 0,
    mat_glass: int = 1,
    n_seg: int = 16,
):
    """Build a small circular recessed porthole oriented along normal."""
    n = normal.normalized()
    up = Vector((0.0, 0.0, 1.0))
    if abs(n.dot(up)) > 0.95:
        up = Vector((0.0, 1.0, 0.0))
    tx = up.cross(n).normalized()
    ty = n.cross(tx).normalized()

    v_ob, v_of, v_if, v_ig = [], [], [], []
    for i in range(n_seg):
        ang = 2.0 * math.pi * i / n_seg
        dir_r = tx * math.cos(ang) + ty * math.sin(ang)
        v_ob.append(bm.verts.new(center + dir_r * r_outer - n * 0.045))
        v_of.append(bm.verts.new(center + dir_r * r_outer + n * 0.028))
        v_if.append(bm.verts.new(center + dir_r * r_inner + n * 0.028))
        v_ig.append(bm.verts.new(center + dir_r * r_inner + n * 0.014))

    for i in range(n_seg):
        ni = (i + 1) % n_seg
        for a, b in ((v_ob, v_of), (v_of, v_if), (v_if, v_ig)):
            f = bm.faces.new((a[i], a[ni], b[ni], b[i]))
            f.material_index = mat_frame
            f.smooth = (a is v_ob)

    # Glass disc
    f_glass = bm.faces.new(v_ig)
    f_glass.material_index = mat_glass
    f_glass.smooth = False


# ---------------------------------------------------------------------------
# 1. All Cabin Windows & Portholes
# ---------------------------------------------------------------------------
def build_windows(col, mats):
    bm = bmesh.new()
    mat_frame = 0
    mat_glass = 1

    # A. Upper 3 Nose-Wrapping Rows (Z = 6.12, 5.05, 3.95)
    #    Continuous around the blunt nose back to wing leading edge (no gap at canopy rear)
    nose_rows = [
        (6.12, 0.17, 0.21, 0.76, 6.10),   # Top row runs continuously back ahead of wing top
        (5.05, 0.18, 0.21, 0.76, 5.65),   # Mid row stops cleanly ahead of wing leading edge (Y=5.05)
        (3.95, 0.18, 0.21, 0.76, 5.20),   # Lower-mid row continues aft below wing root
    ]
    for z_c, hh, hw, pitch, y_aft in nose_rows:
        ring_mid = common.hull_nose_wrap_points(z_c, y_aft=y_aft, num_half=240)
        s_mid = _sample_polyline_arc_lengths(ring_mid)

        # Symmetrical placement around nose centerline (s_center = 0.5 * s_mid[-1])
        s_nose_center = 0.5 * s_mid[-1]
        k = 0
        while True:
            offset = (k + 0.5) * pitch
            if s_nose_center - offset < 0.32:
                break
            for sign in (-1.0, 1.0):
                _add_curved_rect_window_nose(
                    bm,
                    ring_mid, s_mid,
                    z_c=z_c,
                    half_h=hh,
                    s_center_mid=s_nose_center + sign * offset,
                    half_w=hw,
                    frame_border=0.036,
                    mat_frame=mat_frame,
                    mat_glass=mat_glass,
                )
            k += 1

    # B. Row 3 continuation directly under the wing root (Z = 3.95, Y = 4.45 -> -3.65)
    y_curr = 4.45
    while y_curr >= -3.65:
        for side in (-1, 1):
            _add_side_rect_window(
                bm, y_curr, 3.95, side,
                half_w=0.20, half_h=0.18,
                frame_border=0.036, mat_frame=mat_frame, mat_glass=mat_glass,
            )
        y_curr -= 0.76

    # C. Smaller Aft Cabin Rows behind the wing (Y ≈ -4.5 to -14.0)
    aft_rows = [
        (5.10, -4.60, -12.60, 0.19, 0.18, 0.78),
        (3.95, -4.45, -14.10, 0.19, 0.18, 0.76),
        (2.75, -4.60, -13.60, 0.18, 0.17, 0.76),
    ]
    for z_c, y_start, y_end, hw, hh, pitch in aft_rows:
        y = y_start
        while y >= y_end:
            for side in (-1, 1):
                _add_side_rect_window(
                    bm, y, z_c, side,
                    half_w=hw, half_h=hh,
                    frame_border=0.036, mat_frame=mat_frame, mat_glass=mat_glass,
                )
            y -= pitch

    # D. Lower 4th Row (Z = 1.95) starting aft of bow flare (Y = 14.8) back to -13.1
    #    Cleanly skipping port boarding doorway (Y in [3.1, 4.9])
    y = 14.70
    while y >= -13.10:
        for side in (-1, 1):
            if side < 0 and 2.85 <= y <= 5.10:
                continue  # Skip port boarding doorway & open door swing clearance
            _add_side_rect_window(
                bm, y, 1.95, side,
                half_w=0.20, half_h=0.17,
                frame_border=0.036, mat_frame=mat_frame, mat_glass=mat_glass,
            )
        y -= 0.78

    # E. Upper Forward Shoulder Portholes (Y ≈ 8.5, 7.0, 5.5, Z = 7.80) + aft tail porthole
    for y_p in (8.50, 7.00, 5.50):
        for side in (-1, 1):
            p, n = common.hull_surface_point_and_normal(y_p, 7.80, side=side)
            _add_circular_porthole(bm, p, n, r_inner=0.13, r_outer=0.18, mat_frame=mat_frame, mat_glass=mat_glass)

    # Small aft circular porthole matching 02_side.jpg (Y ≈ -15.3, Z ≈ 3.15)
    for side in (-1, 1):
        p, n = common.hull_surface_point_and_normal(-15.30, 3.15, side=side)
        _add_circular_porthole(bm, p, n, r_inner=0.12, r_outer=0.16, mat_frame=mat_frame, mat_glass=mat_glass)

    # F. Port Boarding Doorway Frame Trim (around carved pocket at Y=[3.35, 4.65], Z=[0.85, 2.75])
    x_door = -max(
        common.hull_x_at(4.0, 0.85),
        common.hull_x_at(4.0, 1.80),
        common.hull_x_at(4.0, 2.75),
    ) - 0.018
    trim_t = 0.045
    trim_d = 0.14
    # Top lintel, bottom sill, fwd & aft jambs (uniformly proud of curved hull wall around entire frame)
    jamb_boxes = [
        (Vector((x_door + trim_d * 0.5, 4.00, common.DOOR_Z_MAX + trim_t * 0.5)), Vector((trim_d, 1.39, trim_t))),
        (Vector((x_door + trim_d * 0.5, 4.00, common.DOOR_Z_MIN - trim_t * 0.5)), Vector((trim_d, 1.39, trim_t))),
        (Vector((x_door + trim_d * 0.5, common.DOOR_Y_MAX + trim_t * 0.5, 1.80)), Vector((trim_d, trim_t, 1.98))),
        (Vector((x_door + trim_d * 0.5, common.DOOR_Y_MIN - trim_t * 0.5, 1.80)), Vector((trim_d, trim_t, 1.98))),
    ]
    for c, s in jamb_boxes:
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(c) @ Matrix.Diagonal((s.x, s.y, s.z, 1.0)))

    obj = common.finalize_mesh_object(
        "Windows_Main",
        bm,
        col,
        materials=[mats["Mat_WindowFrame"], mats["Mat_WindowGlass"]],
        edge_split=False,
        subdiv_levels=0,
    )
    return obj


# ---------------------------------------------------------------------------
# 2. Port (-X) Flush-Closing Boarding Door (Separate Pivoted Object)
# ---------------------------------------------------------------------------
def build_boarding_door(col, mats):
    """
    Origin on aft vertical hinge line flush with outer skin:
      (-hull_x_at(3.35, 1.80) - 0.012, 3.35, 1.80).
    At rotation_euler = (0, 0, 0) [CLOSED / FLIGHT]: door extends inward X_local in [0, +0.085],
    sealing the doorway flush with the yellow fuselage skin.
    At rotation_euler = (0, 0, +168 deg) [OPEN / DOCKED]: swung outward flat against port hull.
    """
    bm = bmesh.new()
    # Materials: 0=Mat_Yellow (outer), 1=Mat_InteriorFloor (cream inner), 2=Mat_WindowFrame, 3=Mat_WindowGlass, 4=Mat_Chrome

    door_w = (common.DOOR_Y_MAX - common.DOOR_Y_MIN) - 0.01  # 1.29 m (fits trim cleanly)
    door_h = (common.DOOR_Z_MAX - common.DOOR_Z_MIN) - 0.01  # 1.89 m
    thick = 0.085

    def _box(center, size, mat_idx):
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        corners = [
            Vector((center[0] - hx, center[1] - hy, center[2] - hz)),
            Vector((center[0] + hx, center[1] - hy, center[2] - hz)),
            Vector((center[0] + hx, center[1] + hy, center[2] - hz)),
            Vector((center[0] - hx, center[1] + hy, center[2] - hz)),
            Vector((center[0] - hx, center[1] - hy, center[2] + hz)),
            Vector((center[0] + hx, center[1] - hy, center[2] + hz)),
            Vector((center[0] + hx, center[1] + hy, center[2] + hz)),
            Vector((center[0] - hx, center[1] + hy, center[2] + hz)),
        ]
        vs = [bm.verts.new(c) for c in corners]
        for fi in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            f = bm.faces.new([vs[k] for k in fi])
            f.material_index = mat_idx
            f.smooth = False

    # Yellow main door leaf (outer face at X_local=0.0, inner face at X_local=+0.085)
    _box((thick * 0.5, door_w * 0.5 + 0.005, 0.0), (thick, door_w, door_h), mat_idx=0)

    # Cream/tan inner recessed trim panel (facing +X in local space -> outward when open at 168 deg)
    _box((thick + 0.007, door_w * 0.5 + 0.005, 0.0), (0.014, door_w - 0.16, door_h - 0.18), mat_idx=1)

    # Slim chrome hinge barrels along hinge axis (X_local = -0.004, Y_local = 0.0)
    for hz in (-0.65, 0.0, 0.65):
        ret = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=12,
            radius1=0.024,
            radius2=0.024,
            depth=0.12,
            matrix=Matrix.Translation(Vector((-0.004, 0.0, hz))),
        )
        cone_verts = set(ret["verts"])
        for f in bm.faces:
            if all(v in cone_verts for v in f.verts):
                f.material_index = 4

    # Double-sided round porthole in upper half of door (Z_local = +0.42, Y_local = 0.65)
    _add_circular_porthole(
        bm,
        center=Vector((thick + 0.012, door_w * 0.5 + 0.005, 0.42)),
        normal=Vector((1.0, 0.0, 0.0)),
        r_inner=0.14,
        r_outer=0.185,
        mat_frame=2,
        mat_glass=3,
        n_seg=18,
    )
    _add_circular_porthole(
        bm,
        center=Vector((-0.002, door_w * 0.5 + 0.005, 0.42)),
        normal=Vector((-1.0, 0.0, 0.0)),
        r_inner=0.14,
        r_outer=0.185,
        mat_frame=2,
        mat_glass=3,
        n_seg=18,
    )

    # Slim chrome latch handle on inner & outer latch edge
    _box((thick + 0.024, door_w - 0.16, -0.05), (0.024, 0.16, 0.042), mat_idx=4)
    _box((-0.014, door_w - 0.16, -0.05), (0.024, 0.16, 0.042), mat_idx=4)

    origin = (-common.hull_x_at(common.DOOR_Y_MIN, 1.80) - 0.012, common.DOOR_Y_MIN, 1.80)
    obj = common.finalize_mesh_object(
        "Boarding_Door",
        bm,
        col,
        materials=[
            mats["Mat_Yellow"],
            mats["Mat_InteriorFloor"],
            mats["Mat_WindowFrame"],
            mats["Mat_WindowGlass"],
            mats["Mat_Chrome"],
        ],
        edge_split=False,
        subdiv_levels=0,
        location=origin,
    )
    # Default docked pose: swung open +168 deg around +Z; set rotation_euler.z = 0 for CLOSED (Flight)
    obj.rotation_euler = (0.0, 0.0, math.radians(168.0))
    obj["closed_rot_z_deg"] = 0.0
    obj["open_rot_z_deg"] = 168.0
    return obj


# ---------------------------------------------------------------------------
# 3. Port (-X) Retractable Boarding Ladder / Ramp (Separate Pivoted Object)
# ---------------------------------------------------------------------------
def build_boarding_ramp(col, mats):
    """
    Origin inside cabin vestibule behind closed door:
      (-hull_x_at(4.0, DOOR_Z_MIN) + 0.11, 4.0, DOOR_Z_MIN + 0.16).
    At rotation_euler = (0, -90 deg, 0) [STOWED / FLIGHT]: pivots inward along cabin floor
    strictly inside the vestibule behind the closed door (zero protrusion).
    At rotation_euler = (0, +24 deg, 0) [DEPLOYED / DOCKED]: extends cleanly over the sill.
    """
    bm = bmesh.new()
    # Materials: 0=Mat_Chrome (rails & gooseneck arms), 1=Mat_InteriorDark (non-slip treads)

    ladder_len = 1.56
    half_y = 0.44  # 0.88 m wide ladder cleanly fitting 1.30 m doorway
    x_rail = -0.10

    def _box(center, size, mat_idx, rot_y_deg: float = 0.0):
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        corners = [
            Vector((-hx, -hy, -hz)), Vector((hx, -hy, -hz)),
            Vector((hx, hy, -hz)), Vector((-hx, hy, -hz)),
            Vector((-hx, -hy, hz)), Vector((hx, -hy, hz)),
            Vector((hx, hy, hz)), Vector((-hx, hy, hz)),
        ]
        rot = Matrix.Rotation(math.radians(rot_y_deg), 3, "Y")
        c_vec = Vector(center)
        vs = [bm.verts.new(c_vec + (rot @ c)) for c in corners]
        for fi in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            f = bm.faces.new([vs[k] for k in fi])
            f.material_index = mat_idx
            f.smooth = False

    # Pivot axle knuckles + gooseneck hinge arms + side rails extending down local -Z
    for sy in (-half_y, half_y):
        # Pivot knuckle cylinder at (0, sy, 0) oriented along Y
        ret = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=12,
            radius1=0.028,
            radius2=0.028,
            depth=0.08,
            matrix=Matrix.Translation(Vector((0.0, sy, 0.0))) @ Matrix.Rotation(math.radians(90.0), 4, "X"),
        )
        cverts = set(ret["verts"])
        for f in bm.faces:
            if all(v in cverts for v in f.verts):
                f.material_index = 0
        # Gooseneck arm from pivot (0, sy, 0) out to rail (x_rail, sy, 0)
        _box((x_rail * 0.5, sy, 0.0), (abs(x_rail) + 0.04, 0.042, 0.048), mat_idx=0)
        # Main side rail along local -Z
        _box((x_rail, sy, -ladder_len * 0.5), (0.055, 0.042, ladder_len), mat_idx=0)

    # 6 horizontal non-slip treads (counter-pitched -24 deg so horizontal when deployed at +24 deg)
    n_treads = 6
    for i in range(n_treads):
        tz = -0.26 - i * ((ladder_len - 0.38) / (n_treads - 1))
        _box((x_rail, 0.0, tz), (0.12, half_y * 2.0 - 0.04, 0.032), mat_idx=0, rot_y_deg=-24.0)
        _box((x_rail - 0.006, 0.0, tz + 0.020), (0.095, half_y * 2.0 - 0.08, 0.012), mat_idx=1, rot_y_deg=-24.0)

    origin = (-common.hull_x_at(4.0, common.DOOR_Z_MIN) + 0.11, 4.0, common.DOOR_Z_MIN + 0.16)
    obj = common.finalize_mesh_object(
        "Boarding_Ramp",
        bm,
        col,
        materials=[mats["Mat_Chrome"], mats["Mat_InteriorDark"]],
        edge_split=False,
        subdiv_levels=0,
        location=origin,
    )
    # Default docked pose: +24 deg around +Y; set rotation_euler.y = -90 deg for STOWED (Flight)
    obj.rotation_euler = (0.0, math.radians(24.0), 0.0)
    obj["stowed_rot_y_deg"] = -90.0
    obj["deployed_rot_y_deg"] = 24.0
    return obj


def build_all_windows():
    col = common.ensure_collection("03_Windows", clear=True)
    mats = common.ensure_all_materials(refresh=False)

    win_obj = build_windows(col, mats)
    door_obj = build_boarding_door(col, mats)
    ramp_obj = build_boarding_ramp(col, mats)

    print(
        f"[04_windows] Built Windows_Main ({len(win_obj.data.polygons)} polys), "
        f"Boarding_Door ({len(door_obj.data.polygons)} polys), "
        f"Boarding_Ramp ({len(ramp_obj.data.polygons)} polys)."
    )
    return [win_obj, door_obj, ramp_obj]


if __name__ == "__main__":
    build_all_windows()
