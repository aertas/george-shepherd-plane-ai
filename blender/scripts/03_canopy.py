"""
03_canopy.py — Curved Translucent Greenhouse Canopy, Structural Framing,
Interior Observation Deck + Twin-Seat Leather Armchairs, and Nose Loop Antenna.

Collection: 02_Canopy
"""

import importlib
import math
import bpy
import bmesh
from mathutils import Vector, Matrix

import common
importlib.reload(common)


# ---------------------------------------------------------------------------
# Canopy Surface Parameterization
# ---------------------------------------------------------------------------
Y_CANOPY_FRONT_TIP = 20.66
Y_CANOPY_REAR_BULKHEAD = 10.22
Y_CANOPY_COLLAR_AFT = 9.75

# Dome profile exponent: slightly fuller side walls curving smoothly over crown
DOME_Z_EXP = 0.78


def _canopy_sill_and_top(y: float):
    """Return (rx, z_sill, z_top) at station Y, strictly flush with the hull shoulder."""
    y_sill_eval = max(Y_CANOPY_REAR_BULKHEAD, min(Y_CANOPY_FRONT_TIP, y))
    z_sill = common.hull_z_top(y_sill_eval) - 0.25

    if y >= Y_CANOPY_FRONT_TIP:
        rx = 0.0
    elif y > 20.22:
        rx_base = max(0.05, common.hull_x_at(20.22, common.hull_z_top(20.22) - 0.25) * 0.99)
        rx_hull = max(0.05, common.hull_x_at(y_sill_eval, z_sill) * 0.99)
        t_tip = (y - 20.22) / (Y_CANOPY_FRONT_TIP - 20.22)
        rx = min(rx_hull, rx_base * math.sqrt(max(0.0, 1.0 - t_tip * t_tip)))
    else:
        rx = max(0.05, common.hull_x_at(y_sill_eval, z_sill) * 0.99)

    if y >= 20.38:
        t = max(0.0, min(1.0, (Y_CANOPY_FRONT_TIP - y) / (Y_CANOPY_FRONT_TIP - 20.38)))
        z_top_ref = common.hull_z_canopy_top(20.38)
        z_top = z_sill + (z_top_ref - z_sill) * (t ** 0.55)
    elif y <= Y_CANOPY_REAR_BULKHEAD:
        z_top = common.hull_z_canopy_top(Y_CANOPY_REAR_BULKHEAD)
    else:
        z_top = common.hull_z_canopy_top(y)
    z_top = max(z_sill + 0.02, z_top)
    return rx, z_sill, z_top


def canopy_point(y: float, u_ang: float, offset_n: float = 0.0) -> Vector:
    """
    Evaluate point on greenhouse canopy surface.
    u_ang in [0.0, 1.0]: 0.0 = port sill (-X), 0.5 = center spine (0), 1.0 = stbd sill (+X).
    """
    rx, z_sill, z_top = _canopy_sill_and_top(y)
    ang = u_ang * math.pi
    x = -rx * math.cos(ang)
    s = max(0.0, math.sin(ang))
    z = z_sill + (z_top - z_sill) * (s ** DOME_Z_EXP)
    pt = Vector((x, y, z))
    if abs(offset_n) > 1e-6:
        n = canopy_normal(y, u_ang)
        pt = pt + n * offset_n
    return pt


def canopy_normal(y: float, u_ang: float) -> Vector:
    """Approximate outward unit normal on the canopy dome."""
    du = 0.015
    u0 = max(0.0, u_ang - du)
    u1 = min(1.0, u_ang + du)
    p0 = canopy_point(y, u0)
    p1 = canopy_point(y, u1)
    tu = p1 - p0

    dy = 0.06
    y0 = max(Y_CANOPY_COLLAR_AFT, y - dy)
    y1 = min(Y_CANOPY_FRONT_TIP, y + dy)
    py0 = canopy_point(y0, u_ang)
    py1 = canopy_point(y1, u_ang)
    ty = py1 - py0

    n = tu.cross(ty)
    if n.length < 1e-6:
        return Vector((0.0, 0.0, 1.0))
    n.normalize()
    # Ensure normal points outward/upward
    if n.z < -0.1:
        n.negate()
    return n


# ---------------------------------------------------------------------------
# Rib & Tube Sweep Helper
# ---------------------------------------------------------------------------
def _sweep_rectangular_rib(
    bm: bmesh.types.BMesh,
    pts_normals,
    half_w: float,
    half_h: float,
    mat_idx: int = 0,
    cap_ends: bool = True,
):
    """Sweep a 4-corner chamfered/crisp rectangular cross-section along (point, normal) list."""
    n_pts = len(pts_normals)
    if n_pts < 2:
        return

    rings = []
    for i, (pt, n_out) in enumerate(pts_normals):
        if i == 0:
            tan = pts_normals[1][0] - pt
        elif i == n_pts - 1:
            tan = pt - pts_normals[-2][0]
        else:
            tan = pts_normals[i + 1][0] - pts_normals[i - 1][0]

        if tan.length < 1e-6:
            tan = Vector((0.0, 1.0, 0.0))
        else:
            tan.normalize()

        n_vec = n_out.normalized()
        side = tan.cross(n_vec)
        if side.length < 1e-6:
            side = Vector((1.0, 0.0, 0.0))
        else:
            side.normalize()
        n_vec = side.cross(tan).normalized()

        # 4 corners: outer-left, outer-right, inner-right, inner-left
        offsets = [
            -side * half_w + n_vec * half_h,
            side * half_w + n_vec * half_h,
            side * half_w - n_vec * half_h,
            -side * half_w - n_vec * half_h,
        ]
        v_ring = [bm.verts.new(pt + off) for off in offsets]
        rings.append(v_ring)

    for i in range(len(rings) - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            f = bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
            f.material_index = mat_idx
            f.smooth = False

    if cap_ends:
        f_start = bm.faces.new(tuple(reversed(rings[0])))
        f_start.material_index = mat_idx
        f_start.smooth = False
        f_end = bm.faces.new(tuple(rings[-1]))
        f_end.material_index = mat_idx
        f_end.smooth = False


# ---------------------------------------------------------------------------
# 1. Greenhouse Glass Dome
# ---------------------------------------------------------------------------
def build_canopy_glass(col, mats):
    bm = bmesh.new()

    ys = [
        20.66, 20.60, 20.52, 20.42, 20.24, 19.95, 19.60, 19.20,
        18.70, 18.00, 17.25, 16.40, 15.50, 14.60, 13.70, 12.80, 11.90,
        11.05, 10.35, 10.10, 9.82,
    ]
    n_u = 32
    us = [i / n_u for i in range(n_u + 1)]

    grid = []
    for y in ys:
        row = []
        for u in us:
            pt = canopy_point(y, u, offset_n=0.0)
            if u == 0.0 or u == 1.0:
                pt.z -= 0.04
            row.append(bm.verts.new(pt))
        grid.append(row)

    for iy in range(len(grid) - 1):
        for iu in range(n_u):
            v00 = grid[iy][iu]
            v01 = grid[iy][iu + 1]
            v11 = grid[iy + 1][iu + 1]
            v10 = grid[iy + 1][iu]
            # Collapse tiny nose-tip slivers cleanly
            verts = []
            for v in (v00, v01, v11, v10):
                if not verts or (v.co - verts[-1].co).length > 1e-5:
                    verts.append(v)
            if len(verts) > 2 and (verts[0].co - verts[-1].co).length < 1e-5:
                verts.pop()
            if len(verts) >= 3:
                try:
                    f = bm.faces.new(verts)
                    f.material_index = 0
                    f.smooth = True
                except ValueError:
                    pass

    obj = common.finalize_mesh_object(
        "Canopy_Glass",
        bm,
        col,
        materials=[mats["Mat_CanopyGlass"]],
        edge_split=False,
        subdiv_levels=0,
    )
    return obj


# ---------------------------------------------------------------------------
# 2. Yellow Structural Canopy Framing
# ---------------------------------------------------------------------------
def build_canopy_frame(col, mats):
    bm = bmesh.new()

    # A. Perimeter sill trim (port aft -> nose tip -> stbd aft), strictly flush on hull rim
    sill_ys_port = [
        10.18, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 18.9,
        19.6, 20.08, 20.34, 20.52, 20.66,
    ]
    sill_pts = []
    for y in sill_ys_port:
        pt = canopy_point(y, 0.0, offset_n=0.005)
        sill_pts.append((pt, Vector((-1.0, 0.0, 0.45)).normalized()))
    # Nose tip center
    sill_pts.append((canopy_point(Y_CANOPY_FRONT_TIP, 0.5, offset_n=0.005), Vector((0.0, 1.0, 0.45)).normalized()))
    for y in reversed(sill_ys_port):
        pt = canopy_point(y, 1.0, offset_n=0.005)
        sill_pts.append((pt, Vector((1.0, 0.0, 0.45)).normalized()))
    _sweep_rectangular_rib(bm, sill_pts, half_w=0.085, half_h=0.075, mat_idx=0, cap_ends=True)

    # A2. Closed solid yellow coaming skirt sealing canopy sill cleanly into fuselage skin
    skirt_rings = []
    for pt, _ in sill_pts:
        sx = -1.0 if pt.x < -0.05 else (1.0 if pt.x > 0.05 else 0.0)
        sy = 1.0 if pt.y > 20.15 else 0.0
        v_to = bm.verts.new(Vector((pt.x + sx * 0.03, pt.y + sy * 0.03, pt.z + 0.01)))
        v_ti = bm.verts.new(Vector((pt.x - sx * 0.16, pt.y - sy * 0.16, pt.z + 0.01)))
        v_bo = bm.verts.new(Vector((pt.x - sx * 0.08, pt.y - sy * 0.08, pt.z - 0.34)))
        v_bi = bm.verts.new(Vector((pt.x - sx * 0.24, pt.y - sy * 0.24, pt.z - 0.34)))
        skirt_rings.append((v_to, v_bo, v_bi, v_ti))
    for i in range(len(skirt_rings) - 1):
        r0 = skirt_rings[i]
        r1 = skirt_rings[i + 1]
        for k in range(4):
            nk = (k + 1) % 4
            f_sk = bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
            f_sk.material_index = 0
            f_sk.smooth = True
    f_c0 = bm.faces.new(tuple(reversed(skirt_rings[0])))
    f_c0.material_index = 0
    f_c1 = bm.faces.new(tuple(skirt_rings[-1]))
    f_c1.material_index = 0

    # B. Central spine rib (X = 0) from front nose sill up over dome to rear brow
    spine_ys = [
        20.66, 20.58, 20.48, 20.32, 20.10, 19.78, 19.35, 18.85, 18.15,
        17.20, 16.05, 14.90, 13.70, 12.50, 11.35, 10.22, 9.78,
    ]
    spine_pts = [(canopy_point(y, 0.5, offset_n=0.018), canopy_normal(y, 0.5)) for y in spine_ys]
    _sweep_rectangular_rib(bm, spine_pts, half_w=0.055, half_h=0.042, mat_idx=0)

    # C. Two continuous lateral longitudinal ribs (port & starboard):
    # Run from Y=9.80 at u=0.27/0.73 to front arch Y=19.35, then curve smoothly down to sill u=0.0/1.0 at Y=20.42
    lat_ys_aft = [
        9.80, 10.22, 11.10, 12.30, 13.60, 14.90, 16.20, 17.50, 18.60, 19.35,
    ]
    for side_sign, u_lat, u_sill in ((-1, 0.27, 0.0), (1, 0.73, 1.0)):
        lat_pts = [(canopy_point(y, u_lat, offset_n=0.016), canopy_normal(y, u_lat)) for y in lat_ys_aft]
        n_fwd = 10
        for i in range(1, n_fwd + 1):
            t = i / n_fwd
            y_f = 19.35 + t * (20.42 - 19.35)
            u_f = u_lat + (u_sill - u_lat) * (t ** 1.15)
            lat_pts.append((canopy_point(y_f, u_f, offset_n=0.014), canopy_normal(y_f, u_f)))
        _sweep_rectangular_rib(bm, lat_pts, half_w=0.048, half_h=0.038, mat_idx=0)

    # E. 5 Transverse arched ribs (spaced cleanly like 04_top.jpg & 02_side.jpg)
    arch_ys = [19.35, 17.55, 15.75, 13.95, 10.22]
    n_arch = 24
    for idx_a, y_a in enumerate(arch_ys):
        # Rearmost arch at Y=10.22 is slightly thicker to blend into dorsal brow
        hw = 0.085 if idx_a == len(arch_ys) - 1 else 0.052
        hh = 0.058 if idx_a == len(arch_ys) - 1 else 0.042
        arch_pts = []
        for i in range(n_arch + 1):
            u = i / n_arch
            arch_pts.append((canopy_point(y_a, u, offset_n=0.018), canopy_normal(y_a, u)))
        _sweep_rectangular_rib(bm, arch_pts, half_w=hw, half_h=hh, mat_idx=0)

    # F. Subtle rear dorsal collar transition (Y=10.22 -> Y=9.75) to seal aft canopy seam into hull brow
    collar_ys = [10.24, 10.02, 9.75]
    n_col = 22
    collar_grid = []
    for y_c in collar_ys:
        row = []
        for i in range(n_col + 1):
            u = i / n_col
            row.append(bm.verts.new(canopy_point(y_c, u, offset_n=0.005)))
        collar_grid.append(row)
    for iy in range(len(collar_grid) - 1):
        for iu in range(n_col):
            f = bm.faces.new((
                collar_grid[iy][iu],
                collar_grid[iy][iu + 1],
                collar_grid[iy + 1][iu + 1],
                collar_grid[iy + 1][iu],
            ))
            f.material_index = 0
            f.smooth = True

    obj = common.finalize_mesh_object(
        "Canopy_Frame",
        bm,
        col,
        materials=[mats["Mat_Yellow"]],
        edge_split=False,
        subdiv_levels=0,
    )
    return obj


# ---------------------------------------------------------------------------
# 3. Interior Observation Deck, Cockpit Console, Pilot & Passenger Armchairs
# ---------------------------------------------------------------------------
def _add_box(bm: bmesh.types.BMesh, center: Vector, size: Vector, mat_idx: int, rot_x_deg: float = 0.0):
    """Add an oriented box into bmesh."""
    hx, hy, hz = size.x * 0.5, size.y * 0.5, size.z * 0.5
    local_corners = [
        Vector((-hx, -hy, -hz)), Vector((hx, -hy, -hz)),
        Vector((hx, hy, -hz)), Vector((-hx, hy, -hz)),
        Vector((-hx, -hy, hz)), Vector((hx, -hy, hz)),
        Vector((hx, hy, hz)), Vector((-hx, hy, hz)),
    ]
    rot = Matrix.Rotation(math.radians(rot_x_deg), 3, "X")
    verts = [bm.verts.new(center + (rot @ c)) for c in local_corners]
    faces_idx = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5),
        (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    for fi in faces_idx:
        f = bm.faces.new([verts[k] for k in fi])
        f.material_index = mat_idx
        f.smooth = False


def _add_armchair(bm: bmesh.types.BMesh, pos: Vector, width: float, depth: float, mat_leather: int, mat_dark: int):
    """Build a crisp 1946 observation armchair facing +Y at floor height pos.z."""
    z0 = pos.z
    # Pedestal base
    _add_box(bm, Vector((pos.x, pos.y, z0 + 0.11)), Vector((width * 0.72, depth * 0.72, 0.22)), mat_dark)
    # Seat cushion
    _add_box(bm, Vector((pos.x, pos.y + 0.03, z0 + 0.29)), Vector((width, depth * 0.88, 0.16)), mat_leather)
    # Reclined backrest
    _add_box(
        bm,
        Vector((pos.x, pos.y - depth * 0.34, z0 + 0.62)),
        Vector((width * 0.96, 0.18, 0.62)),
        mat_leather,
        rot_x_deg=12.0,
    )
    # Headrest bolster
    _add_box(
        bm,
        Vector((pos.x, pos.y - depth * 0.40, z0 + 0.92)),
        Vector((width * 0.68, 0.14, 0.16)),
        mat_leather,
        rot_x_deg=10.0,
    )
    # Left & right armrests
    arm_w = 0.09
    for sx in (-1.0, 1.0):
        _add_box(
            bm,
            Vector((pos.x + sx * (width * 0.5 - arm_w * 0.4), pos.y - 0.02, z0 + 0.44)),
            Vector((arm_w, depth * 0.78, 0.14)),
            mat_leather,
        )


def build_canopy_interior(col, mats):
    bm = bmesh.new()
    # Materials: 0 = Mat_InteriorFloor, 1 = Mat_SeatLeather, 2 = Mat_InteriorDark, 3 = Mat_Chrome
    z_deck = 7.24

    # A. Fitted observation deck floor slab (clamped strictly inside canopy sill)
    floor_ys = [20.15, 19.60, 18.60, 17.20, 15.60, 14.00, 12.40, 10.35]
    floor_rings = []
    for y in floor_ys:
        rx_y, _, _ = _canopy_sill_and_top(y)
        hw = max(0.20, rx_y - 0.14)
        v_l = bm.verts.new(Vector((-hw, y, z_deck)))
        v_r = bm.verts.new(Vector((hw, y, z_deck)))
        floor_rings.append((v_l, v_r))
    for i in range(len(floor_rings) - 1):
        f = bm.faces.new((
            floor_rings[i][0], floor_rings[i][1],
            floor_rings[i + 1][1], floor_rings[i + 1][0],
        ))
        f.material_index = 0
        f.smooth = False

    # Central aisle carpet runner (slightly raised 1.5 cm so no Z-fighting)
    _add_box(bm, Vector((0.0, 15.05, z_deck + 0.012)), Vector((0.86, 9.2, 0.02)), mat_idx=2)

    # Rear observation bulkhead wall at Y = 10.28, arched to fit strictly INSIDE canopy dome
    n_bh = 20
    bh_pts = []
    for i in range(n_bh + 1):
        u = i / n_bh
        p = canopy_point(10.28, u, offset_n=-0.06)
        p.z = max(z_deck, p.z)
        bh_pts.append(p)
    # Extrude curved bulkhead profile 0.14 m backward in Y
    bh_front = [bm.verts.new(p) for p in bh_pts]
    bh_back = [bm.verts.new(p + Vector((0.0, -0.14, 0.0))) for p in bh_pts]
    bh_bot_f = [bm.verts.new(Vector((p.x, p.y, z_deck))) for p in bh_pts]
    bh_bot_b = [bm.verts.new(Vector((p.x, p.y - 0.14, z_deck))) for p in bh_pts]
    for i in range(n_bh):
        # Front face (visible from inside cabin)
        f1 = bm.faces.new((bh_bot_f[i], bh_bot_f[i + 1], bh_front[i + 1], bh_front[i]))
        f1.material_index = 2
        # Back face
        f2 = bm.faces.new((bh_back[i], bh_back[i + 1], bh_bot_b[i + 1], bh_bot_b[i]))
        f2.material_index = 2
        # Top arch cap
        f3 = bm.faces.new((bh_front[i], bh_front[i + 1], bh_back[i + 1], bh_back[i]))
        f3.material_index = 2

    # B. Forward Cockpit Instrument Console & Control Yokes (Y ≈ 19.6..20.0)
    _add_box(bm, Vector((0.0, 19.60, z_deck + 0.36)), Vector((2.00, 0.58, 0.72)), mat_idx=2)
    _add_box(bm, Vector((0.0, 19.82, z_deck + 0.66)), Vector((1.65, 0.40, 0.22)), mat_idx=2, rot_x_deg=-15.0)
    # Chrome control yokes for Pilot & Co-pilot
    for sx in (-0.72, 0.72):
        _add_box(bm, Vector((sx, 19.25, z_deck + 0.38)), Vector((0.06, 0.06, 0.56)), mat_idx=3)
        _add_box(bm, Vector((sx, 19.21, z_deck + 0.66)), Vector((0.34, 0.05, 0.06)), mat_idx=3)
        # Dial gauge cluster bezels
        _add_box(bm, Vector((sx, 19.34, z_deck + 0.62)), Vector((0.44, 0.04, 0.18)), mat_idx=3)

    # C. 2 Pilot Seats at Y = 18.45 (centered in bay 19.40..17.60)
    for sx in (-0.72, 0.72):
        _add_armchair(bm, Vector((sx, 18.45, z_deck)), width=0.66, depth=0.68, mat_leather=1, mat_dark=2)

    # Cockpit divider console / low partition behind pilots (Y = 17.62)
    for sx in (-1.20, 1.20):
        _add_box(bm, Vector((sx, 17.62, z_deck + 0.36)), Vector((1.15, 0.12, 0.72)), mat_idx=2)

    # D. 4 Rows of Twin-Seat Tan Leather Passenger Armchairs (centered inside bays, matching 04_top.jpg)
    row_ys = [16.65, 14.85, 12.85, 11.35]
    for ry in row_ys:
        for side_sign in (-1.0, 1.0):
            # Inner & outer seat of each twin-seat pair flanking the central aisle
            for x_off in (0.85, 1.65):
                _add_armchair(
                    bm,
                    Vector((side_sign * x_off, ry, z_deck)),
                    width=0.68,
                    depth=0.72,
                    mat_leather=1,
                    mat_dark=2,
                )

    obj = common.finalize_mesh_object(
        "Canopy_Interior",
        bm,
        col,
        materials=[
            mats["Mat_InteriorFloor"],
            mats["Mat_SeatLeather"],
            mats["Mat_InteriorDark"],
            mats["Mat_Chrome"],
        ],
        edge_split=False,
        subdiv_levels=0,
    )
    return obj


# ---------------------------------------------------------------------------
# 4. Chrome Circular Loop Antenna (Nose Canopy Apex)
# ---------------------------------------------------------------------------
def build_loop_antenna(col, mats):
    """Build circular torus ring in X-Z plane (facing forward in Front, edge-on in Side)."""
    bm = bmesh.new()

    y_ant = 19.35
    pt_base = canopy_point(y_ant, 0.5, offset_n=0.02)
    z_ring_center = max(9.28, pt_base.z + 0.38)
    r_major = 0.28
    r_minor = 0.042

    # Base pedestal & vertical mast
    mast_h = (z_ring_center - r_major) - (pt_base.z - 0.05)
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.09,
        radius2=0.06,
        depth=0.10,
        matrix=Matrix.Translation(Vector((0.0, y_ant, pt_base.z + 0.01))),
    )
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.045,
        radius2=0.040,
        depth=max(0.12, mast_h + 0.06),
        matrix=Matrix.Translation(Vector((0.0, y_ant, pt_base.z + mast_h * 0.5))),
    )

    # Torus ring in X-Z plane centered at (0, y_ant, z_ring_center)
    n_maj = 36
    n_min = 12
    torus_rings = []
    for i in range(n_maj):
        phi = 2.0 * math.pi * i / n_maj
        dir_r = Vector((math.cos(phi), 0.0, math.sin(phi)))
        center_r = Vector((0.0, y_ant, z_ring_center)) + dir_r * r_major
        v_ring = []
        for j in range(n_min):
            psi = 2.0 * math.pi * j / n_min
            off = dir_r * (r_minor * math.cos(psi)) + Vector((0.0, r_minor * math.sin(psi), 0.0))
            v_ring.append(bm.verts.new(center_r + off))
        torus_rings.append(v_ring)

    for i in range(n_maj):
        ni = (i + 1) % n_maj
        for j in range(n_min):
            nj = (j + 1) % n_min
            f = bm.faces.new((
                torus_rings[i][j],
                torus_rings[ni][j],
                torus_rings[ni][nj],
                torus_rings[i][nj],
            ))
            f.smooth = True

    obj = common.finalize_mesh_object(
        "Loop_Antenna",
        bm,
        col,
        materials=[mats["Mat_Chrome"]],
        edge_split=False,
        subdiv_levels=0,
    )
    return obj


def build_canopy():
    col = common.ensure_collection("02_Canopy", clear=True)
    mats = common.ensure_all_materials(refresh=False)

    glass = build_canopy_glass(col, mats)
    frame = build_canopy_frame(col, mats)
    interior = build_canopy_interior(col, mats)
    antenna = build_loop_antenna(col, mats)

    print(
        f"[03_canopy] Built Canopy_Glass ({len(glass.data.polygons)} polys), "
        f"Canopy_Frame ({len(frame.data.polygons)} polys), "
        f"Canopy_Interior ({len(interior.data.polygons)} polys), "
        f"Loop_Antenna ({len(antenna.data.polygons)} polys)."
    )
    return [glass, frame, interior, antenna]


if __name__ == "__main__":
    build_canopy()
