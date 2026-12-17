"""
05_wings_engines.py — Main Retro Airfoil Wings, Leading-Edge Windows & Landing Lights,
4 Radial Engine Cowlings & Nacelles, 4 Separate Pivoted 3-Blade Propellers,
and 2 Symmetrical Stabilizer Floats with Streamlined V-Struts & X-Bracing.

Collection: 04_Wings_Engines
"""

import importlib
import math
import bpy
import bmesh
from mathutils import Matrix, Vector

import common
importlib.reload(common)


# ---------------------------------------------------------------------------
# Airfoil & Wing Geometry Helpers
# ---------------------------------------------------------------------------
def _airfoil_offsets(s: float, thickness: float):
    """Return (z_upper_off, z_lower_off) relative to z_center for normalized chord s in [0, 1]."""
    s = max(0.0, min(1.0, s))
    # NACA 4-digit thickness distribution with small finite trailing-edge thickness
    yt = 5.0 * thickness * (
        0.2969 * math.sqrt(s)
        - 0.1260 * s
        - 0.3516 * (s ** 2)
        + 0.2843 * (s ** 3)
        - 0.1000 * (s ** 4)
    )
    # Gentle positive camber (0 at LE s=0 and TE s=1 so nav lights & LE windows align cleanly)
    yc = 0.08 * thickness * 4.0 * s * (1.0 - s)
    return yc + yt, yc - yt


def wing_surface_point(x_abs: float, s: float, upper: bool = True):
    """Evaluate (y, z) on the main wing surface at spanwise |X| and chord fraction s."""
    p = common.wing_section_params(max(3.30, x_abs))
    y = p["y_le"] - s * p["chord"]
    zu, zl = _airfoil_offsets(s, p["thickness"])
    return y, p["z_center"] + (zu if upper else zl)


def wing_z_at_xy(x_abs: float, y: float, upper: bool = False) -> float:
    """Evaluate wing upper or lower surface Z at given (|X|, Y)."""
    p = common.wing_section_params(max(3.30, x_abs))
    s = max(0.0, min(1.0, (p["y_le"] - y) / p["chord"]))
    zu, zl = _airfoil_offsets(s, p["thickness"])
    return p["z_center"] + (zu if upper else zl)


def _tip_section_params(x_abs: float):
    """Smooth elliptical rounded wingtip planform for |X| in [25.20, 27.00]."""
    p_base = common.wing_section_params(25.20)
    x_start = 25.20
    x_end = 27.00
    t = max(0.0, min(1.0, (x_abs - x_start) / (x_end - x_start)))
    # Semi-elliptical width taper (x = x_start + R*sin(ang), scale = cos(ang))
    scale = math.sqrt(max(0.0, 1.0 - t * t))
    # Centerline sweeps toward ~36% chord at tip apex (matches 04_top.jpg)
    y_le_252 = p_base["y_le"]
    y_te_252 = p_base["y_te"]
    y_apex = y_le_252 - 0.36 * p_base["chord"]
    y_le = y_apex + (y_le_252 - y_apex) * scale
    y_te = y_apex + (y_te_252 - y_apex) * scale
    chord = max(0.015, y_le - y_te)
    z_center = p_base["z_center"] + 0.045 * (1.0 - scale)
    thickness = p_base["thickness"] * scale
    return {
        "y_le": y_le,
        "y_te": y_te,
        "chord": chord,
        "z_center": z_center,
        "thickness": thickness,
    }


def _build_wing_side(side: int, col, mats):
    """Build Wing_L (side=-1) or Wing_R (side=+1) with red tips, flaps, ailerons & hinge grooves."""
    sign = -1.0 if side < 0 else 1.0
    name = "Wing_L" if side < 0 else "Wing_R"
    mat_list = [mats["Mat_Yellow"], mats["Mat_Red"]]

    # Chordwise s samples: dense near bluff LE (s=0), hinge groove at s=0.76, TE at s=1.0
    s_upper = [
        0.000, 0.008, 0.025, 0.055, 0.100, 0.160, 0.240, 0.340,
        0.460, 0.580, 0.690, 0.750, 0.760, 0.770, 0.850, 0.930, 1.000,
    ]
    # Closed ring around airfoil: LE (0) -> upper TE (1.0) -> lower TE -> LE
    # Keep distinct upper and lower TE vertices for crisp TE bevel
    s_ring = []
    for s in s_upper:
        s_ring.append((s, True))
    for s in reversed(s_upper[1:]):
        s_ring.append((s, False))

    # Spanwise stations |X| including exact boundaries for flaps (3.7..10.4), ailerons (16.0..25.2), tip (25.2..27.0)
    tip_angles_deg = (12.0, 24.0, 36.0, 48.0, 60.0, 70.0, 79.0, 86.0, 90.0)
    tip_xs = [round(25.20 + 1.80 * math.sin(math.radians(a)), 4) for a in tip_angles_deg]
    x_stations = [
        2.85, 3.30, 3.68, 3.70,
        4.60, 5.80, 7.00, 8.20, 9.40,
        10.38, 10.40,
        11.60, 12.80, 14.00, 15.20,
        15.98, 16.00,
        17.40, 19.00, 20.60, 22.20, 23.80,
        25.18, 25.20,
    ] + tip_xs

    bm = bmesh.new()
    rings = []
    n_ring = len(s_ring)

    for x_abs in x_stations:
        if x_abs <= 25.20:
            p = common.wing_section_params(max(3.30, x_abs))
        else:
            p = _tip_section_params(x_abs)

        in_flap = 3.70 <= x_abs <= 10.40
        in_aileron = 16.00 <= x_abs <= 25.20
        has_hinge = (in_flap or in_aileron) and x_abs <= 25.20

        ring_verts = []
        for s, is_upper in s_ring:
            y = p["y_le"] - s * p["chord"]
            zu, zl = _airfoil_offsets(s, p["thickness"])
            z = p["z_center"] + (zu if is_upper else zl)

            # Subtle recessed hinge groove at s == 0.760 along flaps/ailerons
            if has_hinge and abs(s - 0.760) < 1e-4:
                indent = min(0.022, 0.04 * p["thickness"])
                z += (-indent if is_upper else indent)

            v = bm.verts.new(Vector((sign * x_abs, y, z)))
            ring_verts.append((v, s, is_upper))
        rings.append((x_abs, ring_verts))

    bm.verts.ensure_lookup_table()

    # Connect adjacent spanwise rings
    for r_i in range(len(rings) - 1):
        x0, r0 = rings[r_i]
        x1, r1 = rings[r_i + 1]
        x_mid = 0.5 * (x0 + x1)

        is_tip = x_mid > 25.20
        is_flap = 3.70 < x_mid < 10.40
        is_aileron = 16.00 < x_mid < 25.20

        for j in range(n_ring):
            nj = (j + 1) % n_ring
            v00, s0, _ = r0[j]
            v01, s1, _ = r0[nj]
            v11, _, _ = r1[nj]
            v10, _, _ = r1[j]

            s_mid = 0.5 * (s0 + s1)
            verts = [v00, v01, v11, v10] if side > 0 else [v00, v10, v11, v01]
            # Collapse tip apex cleanly
            uniq = []
            for v in verts:
                if not uniq or (v.co - uniq[-1].co).length > 1e-5:
                    uniq.append(v)
            if len(uniq) > 2 and (uniq[0].co - uniq[-1].co).length < 1e-5:
                uniq.pop()
            if len(uniq) < 3:
                continue
            try:
                f = bm.faces.new(uniq)
            except ValueError:
                continue

            f.smooth = True
            if is_tip or ((is_flap or is_aileron) and s_mid > 0.760):
                f.material_index = 1  # Mat_Red
            else:
                f.material_index = 0  # Mat_Yellow

    # Cap root inside fuselage (x = ±2.85) and tip end if non-zero
    for idx_end, flip in ((0, side > 0), (len(rings) - 1, side < 0)):
        _, r_end = rings[idx_end]
        end_verts = [item[0] for item in r_end]
        uniq = []
        for v in end_verts:
            if not uniq or (v.co - uniq[-1].co).length > 1e-4:
                uniq.append(v)
        if len(uniq) >= 3:
            if flip:
                uniq.reverse()
            try:
                f_cap = bm.faces.new(uniq)
                f_cap.material_index = 1 if idx_end > 0 else 0
            except ValueError:
                pass

    bm.edges.ensure_lookup_table()
    # Mark sharp edges on trailing edge and hinge lines
    for e in bm.edges:
        v0, v1 = e.verts
        # Sharp trailing edge
        p_mid = 0.5 * (v0.co + v1.co)
        x_a = abs(p_mid.x)
        if x_a <= 25.25:
            wp = common.wing_section_params(max(3.30, x_a))
            s_approx = (wp["y_le"] - p_mid.y) / wp["chord"]
            if s_approx > 0.98:
                e.smooth = False
            elif (3.70 <= x_a <= 10.40 or 16.00 <= x_a <= 25.20) and abs(s_approx - 0.760) < 0.008:
                e.smooth = False
        # Sharp flap/aileron spanwise seam borders
        for xb in (3.70, 10.40, 16.00, 25.20):
            if abs(abs(v0.co.x) - xb) < 0.005 and abs(abs(v1.co.x) - xb) < 0.005:
                wp = common.wing_section_params(xb)
                if (wp["y_le"] - p_mid.y) / wp["chord"] >= 0.75:
                    e.smooth = False

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    return common.finalize_mesh_object(name, bm, col, materials=mat_list, edge_split=True)


# ---------------------------------------------------------------------------
# Leading-Edge Wing Windows & Landing Lights
# ---------------------------------------------------------------------------
def _add_oriented_box(bm: bmesh.types.BMesh, center: Vector, x_axis: Vector,
                      y_axis: Vector, z_axis: Vector, sx: float, sy: float, sz: float,
                      mat_idx: int):
    """Append an oriented rectangular box with half-extents (sx, sy, sz) / 2."""
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    corners = []
    for dx in (-hx, hx):
        for dy in (-hy, hy):
            for dz in (-hz, hz):
                pt = center + x_axis * dx + y_axis * dy + z_axis * dz
                corners.append(bm.verts.new(pt))
    # Corner indices:
    # 0:(-,-,-) 1:(-,-,+) 2:(-,+,-) 3:(-,+,+)
    # 4:(+,-,-) 5:(+,-,+) 6:(+,+,-) 7:(+,+,+)
    quads = [
        (0, 2, 3, 1),  # -x
        (4, 5, 7, 6),  # +x
        (0, 1, 5, 4),  # -y
        (2, 6, 7, 3),  # +y
        (0, 4, 6, 2),  # -z
        (1, 3, 7, 5),  # +z
    ]
    for q in quads:
        f = bm.faces.new([corners[i] for i in q])
        f.material_index = mat_idx
        f.smooth = False


def _build_wing_le_windows(col, mats):
    """Build leading-edge recessed dark-glass windows & outboard square landing lights."""
    bm = bmesh.new()
    mat_list = [mats["Mat_WindowFrame"], mats["Mat_WindowGlass"], mats["Mat_NavWhite"]]

    # Sweep tangent along leading edge: dy_le / dx_abs = -2.65 / 23.55 = -0.1125
    slope = -2.65 / (26.85 - 3.30)

    def _add_pane(x_signed: float, win_w: float, win_h: float, glass_mat_idx: int):
        x_abs = abs(x_signed)
        p = common.wing_section_params(x_abs)
        sign = -1.0 if x_signed < 0 else 1.0

        # Spanwise tangent pointing outward along LE, outward normal pointing forward
        tx = Vector((sign, sign * slope, 0.0))
        # Ensure right-handed frame with y_fwd pointing forward (+Y)
        x_ax = Vector((1.0, sign * slope, 0.0)).normalized()
        z_ax = Vector((0.0, 0.0, 1.0))
        y_ax = z_ax.cross(x_ax).normalized()
        if y_ax.y < 0:
            y_ax = -y_ax
            x_ax = -x_ax

        le_pt = Vector((x_signed, p["y_le"], p["z_center"]))
        # Frame seated cleanly into curved LE nose
        _add_oriented_box(
            bm,
            center=le_pt - y_ax * 0.06,
            x_axis=x_ax, y_axis=y_ax, z_axis=z_ax,
            sx=win_w + 0.07, sy=0.22, sz=win_h + 0.07,
            mat_idx=0,
        )
        # Glass / lens slightly proud of frame front face without Z-fighting
        _add_oriented_box(
            bm,
            center=le_pt - y_ax * 0.04,
            x_axis=x_ax, y_axis=y_ax, z_axis=z_ax,
            sx=win_w, sy=0.245, sz=win_h,
            mat_idx=glass_mat_idx,
        )

    for sign in (-1.0, 1.0):
        # Inboard row between fuselage and inner engine: |X| = 4.2..7.3 (6 windows)
        for i in range(6):
            x_abs = 4.35 + i * 0.54
            _add_pane(sign * x_abs, win_w=0.36, win_h=0.24, glass_mat_idx=1)

        # Mid row between inner and outer engine: |X| = 10.6..13.5 (6 windows)
        for i in range(6):
            x_abs = 10.75 + i * 0.52
            _add_pane(sign * x_abs, win_w=0.34, win_h=0.21, glass_mat_idx=1)

        # Outboard square landing light at |X| = 17.55 (just outboard of diagonal strut)
        _add_pane(sign * 17.55, win_w=0.32, win_h=0.20, glass_mat_idx=2)

    return common.finalize_mesh_object("Wing_LE_Windows", bm, col, materials=mat_list, edge_split=True)


# ---------------------------------------------------------------------------
# Radial Engine Nacelles
# ---------------------------------------------------------------------------
def _build_engine_nacelle(name: str, x_pos: float, col, mats):
    """Build one retro cylindrical radial cowling + dark intake + cylinder bank + rear fairing."""
    bm = bmesh.new()
    mat_list = [
        mats["Mat_Red"],           # 0: main cowling & teardrop rear fairing
        mats["Mat_InteriorDark"],  # 1: dark intake tunnel
        mats["Mat_DarkMetal"],     # 2: radial cylinders, louver band, prop shaft
    ]

    x_abs = abs(x_pos)
    p = common.wing_section_params(x_abs)
    y_le = p["y_le"]
    z_c = p["z_center"]

    # Inner engines slightly larger than outer engines (matches 04_top.jpg)
    is_inner = x_abs < 12.0
    r_cowl = 1.12 if is_inner else 1.05
    y_front = y_le + 3.00
    tail_len = 5.05 if is_inner else 4.35
    n_seg = 36

    # Longitudinal stations (y, radius_x, radius_z_top, radius_z_bot, mat_idx, sharp_edge)
    # Build continuously from inner intake baffle -> front lip -> cowl -> thin louver seam -> teardrop tail
    stations = [
        # Inner dark tunnel (baffle wall -> lip)
        (y_front - 0.85, 0.01, 0.01, 0.01, 1, False),
        (y_front - 0.85, 0.66 * r_cowl, 0.66 * r_cowl, 0.66 * r_cowl, 1, True),
        (y_front - 0.30, 0.68 * r_cowl, 0.68 * r_cowl, 0.68 * r_cowl, 1, False),
        (y_front - 0.08, 0.72 * r_cowl, 0.72 * r_cowl, 0.72 * r_cowl, 1, False),
        # Rounded cowl lip (Mat_Red starts at very front highlight)
        (y_front,        0.79 * r_cowl, 0.79 * r_cowl, 0.79 * r_cowl, 0, False),
        (y_front - 0.06, 0.89 * r_cowl, 0.89 * r_cowl, 0.89 * r_cowl, 0, False),
        (y_front - 0.22, 0.97 * r_cowl, 0.97 * r_cowl, 0.97 * r_cowl, 0, False),
        (y_front - 0.55, 1.00 * r_cowl, 1.00 * r_cowl, 1.00 * r_cowl, 0, False),
        (y_front - 1.15, 1.00 * r_cowl, 1.00 * r_cowl, 1.00 * r_cowl, 0, True),
        (y_front - 1.60, 0.985 * r_cowl, 0.985 * r_cowl, 0.985 * r_cowl, 0, True),
        # Crisp narrow cooling-flap slot (keeps cowl red-dominant like 01_iso_3q & 04_top)
        (y_front - 2.10, 0.97 * r_cowl, 0.97 * r_cowl, 0.97 * r_cowl, 0, True),
        (y_front - 2.13, 0.92 * r_cowl, 0.92 * r_cowl, 0.92 * r_cowl, 2, True),
        (y_front - 2.18, 0.92 * r_cowl, 0.92 * r_cowl, 0.92 * r_cowl, 2, True),
        (y_front - 2.20, 0.96 * r_cowl, 0.96 * r_cowl, 0.96 * r_cowl, 0, True),
        # Streamlined teardrop rear fairing blending atop & under the wing
        (y_le + 0.15,           0.94 * r_cowl, 0.93 * r_cowl, 0.93 * r_cowl, 0, False),
        (y_le - 0.14 * tail_len, 0.87 * r_cowl, 0.88 * r_cowl, 0.85 * r_cowl, 0, False),
        (y_le - 0.34 * tail_len, 0.74 * r_cowl, 0.78 * r_cowl, 0.72 * r_cowl, 0, False),
        (y_le - 0.56 * tail_len, 0.55 * r_cowl, 0.64 * r_cowl, 0.54 * r_cowl, 0, False),
        (y_le - 0.76 * tail_len, 0.34 * r_cowl, 0.45 * r_cowl, 0.34 * r_cowl, 0, False),
        (y_le - 0.91 * tail_len, 0.15 * r_cowl, 0.22 * r_cowl, 0.16 * r_cowl, 0, False),
        (y_le - tail_len,        0.01,          0.01,          0.01,          0, False),
    ]

    rings = []
    for y_s, rx, rzt, rzb, m_idx, is_sharp in stations:
        ring = []
        for i in range(n_seg):
            ang = (2.0 * math.pi * i) / n_seg
            ca = math.cos(ang)
            sa = math.sin(ang)
            rz = rzt if sa >= 0.0 else rzb
            v = bm.verts.new(Vector((x_pos + rx * ca, y_s, z_c + rz * sa)))
            ring.append(v)
        rings.append((ring, m_idx, is_sharp))

    bm.verts.ensure_lookup_table()

    for idx in range(len(rings) - 1):
        r0, m0, sharp0 = rings[idx]
        r1, m1, _ = rings[idx + 1]
        mat_i = m1 if m0 == 2 or m1 == 2 else m0
        # Use m0 for tunnel/cowl, or m1 when entering louver band
        if m0 == 1 and m1 == 0:
            mat_i = 0
        elif m0 == 2 and m1 == 2:
            mat_i = 2
        elif m0 == 0 and m1 == 2:
            mat_i = 0
        else:
            mat_i = m1

        for i in range(n_seg):
            ni = (i + 1) % n_seg
            verts = [r0[i], r0[ni], r1[ni], r1[i]]
            uniq = []
            for v in verts:
                if not uniq or (v.co - uniq[-1].co).length > 1e-5:
                    uniq.append(v)
            if len(uniq) > 2 and (uniq[0].co - uniq[-1].co).length < 1e-5:
                uniq.pop()
            if len(uniq) >= 3:
                try:
                    f = bm.faces.new(uniq)
                    f.material_index = mat_i
                    f.smooth = True
                except ValueError:
                    pass

        if sharp0:
            for i in range(n_seg):
                e = bm.edges.get((r0[i], r0[(i + 1) % n_seg]))
                if e:
                    e.smooth = False

    # Add radial engine crankcase & 9 radial cylinders inside the intake
    y_bank = y_front - 0.56
    res_hub = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=20,
        radius1=0.34,
        radius2=0.30,
        depth=0.45,
        matrix=Matrix.Translation(Vector((x_pos, y_bank, z_c))) @ Matrix.Rotation(math.radians(90.0), 4, "X"),
    )
    for v in res_hub["verts"]:
        for f in v.link_faces:
            f.material_index = 2
            f.smooth = True

    n_cyl = 9
    for k in range(n_cyl):
        ang = (2.0 * math.pi * k) / n_cyl + 0.15
        dir_r = Vector((math.cos(ang), 0.0, math.sin(ang)))
        cyl_center = Vector((x_pos, y_bank, z_c)) + dir_r * (0.48 * r_cowl)
        rot = dir_r.to_track_quat("Z", "Y").to_matrix().to_4x4()
        res_c = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=12,
            radius1=0.125,
            radius2=0.115,
            depth=0.38 * r_cowl,
            matrix=Matrix.Translation(cyl_center) @ rot,
        )
        for v in res_c["verts"]:
            for f in v.link_faces:
                f.material_index = 2
                f.smooth = True

    # Subtle vertical louver strakes around cooling slot (16 strakes)
    y_louver = y_front - 2.155
    for k in range(16):
        ang = (2.0 * math.pi * k) / 16.0
        dir_r = Vector((math.cos(ang), 0.0, math.sin(ang)))
        pt = Vector((x_pos, y_louver, z_c)) + dir_r * (0.94 * r_cowl)
        rot = dir_r.to_track_quat("Z", "Y").to_matrix().to_4x4()
        res_l = bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation(pt) @ rot @ Matrix.Diagonal((0.025, 0.07, 0.035, 1.0)),
        )
        for v in res_l["verts"]:
            for f in v.link_faces:
                f.material_index = 2
                f.smooth = False

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    return common.finalize_mesh_object(name, bm, col, materials=mat_list, edge_split=True)


# ---------------------------------------------------------------------------
# 3-Blade Pivoted Propellers
# ---------------------------------------------------------------------------
def _build_propeller(name: str, x_pos: float, init_deg: float, col, mats):
    """
    Build a strictly 3-blade propeller as an independent object whose origin is
    at its exact hub center (x_pos, y_hub, z_hub), so rotating around local Y spins it cleanly.
    """
    p = common.wing_section_params(abs(x_pos))
    y_hub = p["y_le"] + 2.95
    z_hub = p["z_center"]

    bm = bmesh.new()
    mat_list = [
        mats["Mat_Red"],           # 0: bullet spinner cone
        mats["Mat_PropGreen"],     # 1: main blade body
        mats["Mat_PropTipYellow"], # 2: outer 12% blade tips
        mats["Mat_DarkMetal"],     # 3: blade root collars
    ]

    # 1) Bullet spinner cone centered at local (0, 0, 0), pointing along +Y
    n_spin_seg = 28
    spin_prof = [
        (-0.22, 0.36),
        (-0.08, 0.37),
        (0.08,  0.35),
        (0.26,  0.305),
        (0.44,  0.23),
        (0.58,  0.145),
        (0.68,  0.070),
        (0.74,  0.015),
    ]
    spin_rings = []
    for y_l, rad in spin_prof:
        ring = []
        for i in range(n_spin_seg):
            ang = (2.0 * math.pi * i) / n_spin_seg
            ring.append(bm.verts.new(Vector((rad * math.cos(ang), y_l, rad * math.sin(ang)))))
        spin_rings.append(ring)

    for idx in range(len(spin_rings) - 1):
        r0 = spin_rings[idx]
        r1 = spin_rings[idx + 1]
        for i in range(n_spin_seg):
            ni = (i + 1) % n_seg if False else (i + 1) % n_spin_seg
            f = bm.faces.new([r0[i], r0[ni], r1[ni], r1[i]])
            f.material_index = 0
            f.smooth = True

    # Cap spinner back and tip
    f_back = bm.faces.new(list(reversed(spin_rings[0])))
    f_back.material_index = 0
    f_tip = bm.faces.new(spin_rings[-1])
    f_tip.material_index = 0

    # 2) Strictly 3 twisted airfoil blades (120 degrees apart)
    r_prop = 2.80  # 5.60 m total diameter
    r_tip_split = 0.88 * r_prop  # outer 12% yellow tip = 2.464 m

    # Radial stations (r, chord, thickness, pitch_deg, mat_idx)
    blade_stations = [
        (0.24,        0.14, 0.115, 46.0, 3),
        (0.42,        0.16, 0.105, 44.0, 3),
        (0.44,        0.21, 0.090, 42.0, 1),
        (0.75,        0.35, 0.072, 36.0, 1),
        (1.15,        0.45, 0.056, 30.0, 1),
        (1.55,        0.48, 0.044, 25.0, 1),
        (1.95,        0.43, 0.035, 21.0, 1),
        (2.30,        0.34, 0.027, 18.0, 1),
        (r_tip_split, 0.28, 0.022, 16.8, 2),
        (2.65,        0.20, 0.018, 15.8, 2),
        (2.76,        0.12, 0.013, 15.2, 2),
        (r_prop,      0.04, 0.008, 15.0, 2),
    ]

    # Airfoil cross-section loop around local blade axis (u_chord in [-0.5..+0.5], v_thick)
    n_af = 12
    af_coords = []
    for i in range(n_af):
        ang = (2.0 * math.pi * i) / n_af
        # Slight airfoil asymmetry (teardrop/camber)
        cx = 0.5 * math.cos(ang)
        # Sharper trailing edge at cx < 0, fuller leading edge at cx > 0
        taper = 0.72 + 0.28 * cx
        cz = 0.5 * math.sin(ang) * taper
        af_coords.append((cx, cz))

    for b_idx in range(3):
        azimuth = math.radians(b_idx * 120.0)
        rot_az = Matrix.Rotation(azimuth, 4, "Y")

        b_rings = []
        for r_val, ch, th, pitch_deg, m_idx in blade_stations:
            pitch = math.radians(pitch_deg)
            cp = math.cos(pitch)
            sp = math.sin(pitch)
            ring = []
            for cx, cz in af_coords:
                # Local blade frame before azimuth rotation:
                # radial along +Z, chord along X, thickness along Y
                lx = cx * ch
                ly = cz * th
                # Twist around radial Z axis
                rx = lx * cp - ly * sp
                ry = lx * sp + ly * cp
                pt = rot_az @ Vector((rx, ry, r_val))
                ring.append(bm.verts.new(pt))
            b_rings.append((ring, m_idx))

        for idx in range(len(b_rings) - 1):
            r0, m0 = b_rings[idx]
            r1, m1 = b_rings[idx + 1]
            # Tip region starts at r_tip_split (m0 == 2 or m1 == 2 where m0 != 1)
            mat_i = m0 if m0 == m1 else (2 if m0 == 2 else (1 if m1 == 1 else m0))
            if idx == 1:
                mat_i = 1
            for i in range(n_af):
                ni = (i + 1) % n_af
                f = bm.faces.new([r0[i], r0[ni], r1[ni], r1[i]])
                f.material_index = mat_i
                f.smooth = True

        # Cap blade tip cleanly
        f_btip = bm.faces.new(b_rings[-1][0])
        f_btip.material_index = 2
        f_btip.smooth = True

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    obj = common.finalize_mesh_object(
        name,
        bm,
        col,
        materials=mat_list,
        edge_split=False,
        location=(x_pos, y_hub, z_hub),
    )
    obj.rotation_euler = (0.0, math.radians(init_deg), 0.0)
    return obj


# ---------------------------------------------------------------------------
# Symmetrical Stabilizer Floats & V-Struts
# ---------------------------------------------------------------------------
_FLOAT_Y_NOSE = 4.55
_FLOAT_Y_STEP = 0.25
_FLOAT_Y_TAIL = -3.15


def _float_profile(y: float, is_fwd_step: bool = True):
    """Return (half_width, z_keel, z_chine, z_top, z_redline) for pontoon at Y."""
    y_eval = (_FLOAT_Y_STEP + 0.005) if (abs(y - _FLOAT_Y_STEP) < 0.01 and is_fwd_step) else (
        (_FLOAT_Y_STEP - 0.005) if (abs(y - _FLOAT_Y_STEP) < 0.01 and not is_fwd_step) else y
    )

    # Half-width teardrop (max 0.80 m around Y = +1.55)
    if y_eval >= _FLOAT_Y_NOSE or y_eval <= _FLOAT_Y_TAIL:
        w = 0.0
    elif y_eval >= 1.55:
        t = (_FLOAT_Y_NOSE - y_eval) / (_FLOAT_Y_NOSE - 1.55)
        w = 0.80 * (1.0 - (1.0 - t) ** 2.05) ** 0.52
    else:
        t = (y_eval - _FLOAT_Y_TAIL) / (1.55 - _FLOAT_Y_TAIL)
        w = 0.80 * (t ** 0.72)

    # Upper deck height
    z_top = common._eval_table(
        y_eval,
        [
            (4.55, 1.44),
            (4.00, 1.68),
            (2.80, 1.85),
            (1.50, 1.88),
            (-0.20, 1.83),
            (-1.60, 1.68),
            (-3.15, 1.40),
        ],
        smooth=True,
    )

    if y_eval >= _FLOAT_Y_STEP:
        z_keel = common._eval_table(
            y_eval,
            [
                (4.55, 1.40),
                (4.10, 0.96),
                (3.30, 0.62),
                (2.10, 0.46),
                (0.25, 0.45),
            ],
            smooth=True,
        )
        z_chine = common._eval_table(
            y_eval,
            [
                (4.55, 1.42),
                (4.00, 1.15),
                (2.85, 0.88),
                (1.50, 0.78),
                (0.25, 0.78),
            ],
            smooth=True,
        )
    else:
        z_keel = common._eval_table(
            y_eval,
            [
                (0.25, 0.62),
                (-0.80, 0.75),
                (-1.90, 0.97),
                (-3.15, 1.36),
            ],
            smooth=True,
        )
        z_chine = common._eval_table(
            y_eval,
            [
                (0.25, 0.90),
                (-0.80, 0.99),
                (-1.90, 1.13),
                (-3.15, 1.38),
            ],
            smooth=True,
        )

    z_red = z_chine + 0.05
    return w, z_keel, z_chine, z_top, z_red


def _float_z_top(y: float) -> float:
    return _float_profile(y)[3]


def _build_float(side: int, col, mats):
    """Build Float_L (side=-1) or Float_R (side=+1) at X = ±19.8 m."""
    sign = -1.0 if side < 0 else 1.0
    x_c = sign * 19.80
    name = "Float_L" if side < 0 else "Float_R"
    mat_list = [mats["Mat_Yellow"], mats["Mat_Red"]]

    ys = [
        4.55, 4.44, 4.24, 3.95, 3.55, 3.05, 2.45, 1.75, 1.05, 0.55,
        0.2501, 0.2499,
        0.00, -0.55, -1.15, -1.75, -2.35, -2.85, -3.08, -3.15,
    ]

    bm = bmesh.new()
    rings = []
    n_half = 12  # keel -> chine(4) -> deck side(7) -> top(12)

    for y in ys:
        is_fwd = y >= _FLOAT_Y_STEP
        w, z_k, z_c, z_t, z_r = _float_profile(y, is_fwd_step=is_fwd)

        # Build half-section from keel -> chine -> redline -> top center
        half = []
        # 0..4: keel -> chine (V-bottom)
        for i in range(5):
            u = i / 4.0
            half.append((w * u, z_k + (z_c - z_k) * (u ** 0.85), i == 0 or i == 4))
        # 5..12: chine -> top center (smooth arch through redline)
        z_sh = z_c + 0.42 * max(0.08, z_t - z_c)
        for i in range(1, 4):
            t = i / 3.0
            z = z_c + (z_sh - z_c) * t
            x = w * (1.0 + 0.02 * math.sin(math.pi * t))
            half.append((x, z, False))
        for i in range(1, 6):
            ang = (i / 5.0) * (math.pi * 0.5)
            x = w * math.cos(ang)
            z = z_sh + (z_t - z_sh) * math.sin(ang)
            half.append((x, z, False))

        # Mirror to full closed ring (24 verts)
        full = []
        for idx, (hx, hz, is_sharp) in enumerate(half):
            full.append((Vector((x_c + hx, y, hz)), is_sharp))
        for idx in range(len(half) - 2, 0, -1):
            hx, hz, is_sharp = half[idx]
            full.append((Vector((x_c - hx, y, hz)), is_sharp))

        v_ring = [(bm.verts.new(pt), sh) for pt, sh in full]
        rings.append((y, z_r, v_ring))

    bm.verts.ensure_lookup_table()
    n_ring = len(rings[0][2])

    for r_idx in range(len(rings) - 1):
        y0, zr0, r0 = rings[r_idx]
        y1, zr1, r1 = rings[r_idx + 1]
        is_step = abs(y0 - 0.2501) < 0.002 and abs(y1 - 0.2499) < 0.002
        zr_mid = 0.5 * (zr0 + zr1)

        for i in range(n_ring):
            ni = (i + 1) % n_ring
            v00, _ = r0[i]
            v01, _ = r0[ni]
            v11, _ = r1[ni]
            v10, _ = r1[i]
            verts = [v00, v01, v11, v10]
            uniq = []
            for v in verts:
                if not uniq or (v.co - uniq[-1].co).length > 1e-5:
                    uniq.append(v)
            if len(uniq) > 2 and (uniq[0].co - uniq[-1].co).length < 1e-5:
                uniq.pop()
            if len(uniq) < 3:
                continue
            try:
                f = bm.faces.new(uniq)
            except ValueError:
                continue
            f.smooth = True
            c = f.calc_center_median()
            f.material_index = 1 if (c.y >= -2.95 and c.z < zr_mid) else 0

        if is_step:
            for i in range(n_ring):
                for r_s in (r0, r1):
                    e = bm.edges.get((r_s[i][0], r_s[(i + 1) % n_ring][0]))
                    if e:
                        e.smooth = False

    # Mark chine & keel edges sharp
    bm.edges.ensure_lookup_table()
    for r_idx in range(len(rings) - 1):
        _, _, r0 = rings[r_idx]
        _, _, r1 = rings[r_idx + 1]
        for idx, (_, sh) in enumerate(r0):
            if sh:
                e = bm.edges.get((r0[idx][0], r1[idx][0]))
                if e:
                    e.smooth = False

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    return common.finalize_mesh_object(name, bm, col, materials=mat_list, edge_split=True)


def _add_airfoil_strut(bm: bmesh.types.BMesh, p_bot: Vector, p_top: Vector,
                       chord_y: float, thick_x: float, mat_idx: int):
    """Build a streamlined airfoil strut tube running from p_bot to p_top."""
    axis = p_top - p_bot
    length = axis.length
    if length < 1e-4:
        return
    u_ax = axis / length

    # Keep chord aligned fore-aft along Y, thickness perpendicular in XZ
    y_dir = Vector((0.0, 1.0, 0.0))
    # Orthogonalize y_dir against strut axis
    y_orth = (y_dir - u_ax * y_dir.dot(u_ax)).normalized()
    x_orth = y_orth.cross(u_ax).normalized()

    n_seg = 12
    profile = []
    for i in range(n_seg):
        ang = (2.0 * math.pi * i) / n_seg
        cy = 0.5 * chord_y * math.cos(ang)
        cx = 0.5 * thick_x * math.sin(ang) * (0.85 + 0.15 * math.cos(ang))
        profile.append((cx, cy))

    n_len = 5
    rings = []
    for k in range(n_len):
        t = k / (n_len - 1)
        center = p_bot.lerp(p_top, t)
        # Slight root/tip flare for sturdy visual transition
        flare = 1.0 + 0.12 * (1.0 - math.sin(math.pi * t))
        ring = []
        for cx, cy in profile:
            pt = center + x_orth * (cx * flare) + y_orth * (cy * flare)
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for k in range(n_len - 1):
        r0 = rings[k]
        r1 = rings[k + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new([r0[i], r0[ni], r1[ni], r1[i]])
            f.material_index = mat_idx
            f.smooth = True

    f0 = bm.faces.new(list(reversed(rings[0])))
    f0.material_index = mat_idx
    f1 = bm.faces.new(rings[-1])
    f1.material_index = mat_idx


def _add_wire_brace(bm: bmesh.types.BMesh, p0: Vector, p1: Vector, radius: float, mat_idx: int):
    """Build a thin cylindrical cross-bracing wire between p0 and p1."""
    vec = p1 - p0
    length = vec.length
    if length < 1e-4:
        return
    mid = 0.5 * (p0 + p1)
    rot = vec.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=8,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=Matrix.Translation(mid) @ rot,
    )
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx
            f.smooth = True


def _build_float_struts(side: int, col, mats):
    """Build Float_Struts_L / Float_Struts_R: outer vertical-ish pair + inward diagonal pair + X-wires."""
    sign = -1.0 if side < 0 else 1.0
    name = "Float_Struts_L" if side < 0 else "Float_Struts_R"
    mat_list = [mats["Mat_Yellow"], mats["Mat_DarkMetal"]]

    bm = bmesh.new()

    y_fwd = 1.55
    y_aft = -0.55

    # Float top deck at attachment stations
    zf_fwd = _float_z_top(y_fwd)
    zf_aft = _float_z_top(y_aft)

    # Wing underside at outer (19.90) & inner diagonal (16.95) attachment stations
    zw_out_f = wing_z_at_xy(19.90, y_fwd, upper=False)
    zw_out_a = wing_z_at_xy(19.90, y_aft, upper=False)
    zw_in_f = wing_z_at_xy(16.95, 1.70, upper=False)
    zw_in_a = wing_z_at_xy(16.95, -0.45, upper=False)

    embed = 0.24  # Embed >= 0.24 m deep into BOTH wing underside and float deck

    # Outer nearly-vertical V-strut pair
    p_out_f_bot = Vector((sign * 19.82, y_fwd, zf_fwd - embed))
    p_out_f_top = Vector((sign * 19.90, y_fwd, zw_out_f + embed))

    p_out_a_bot = Vector((sign * 19.82, y_aft, zf_aft - embed))
    p_out_a_top = Vector((sign * 19.90, y_aft, zw_out_a + embed))

    # Inward-angled diagonal V-strut pair
    p_in_f_bot = Vector((sign * 19.52, y_fwd, zf_fwd - embed))
    p_in_f_top = Vector((sign * 16.95, 1.70, zw_in_f + embed))

    p_in_a_bot = Vector((sign * 19.52, y_aft, zf_aft - embed))
    p_in_a_top = Vector((sign * 16.95, -0.45, zw_in_a + embed))

    for pb, pt in (
        (p_out_f_bot, p_out_f_top),
        (p_out_a_bot, p_out_a_top),
        (p_in_f_bot, p_in_f_top),
        (p_in_a_bot, p_in_a_top),
    ):
        _add_airfoil_strut(bm, pb, pt, chord_y=0.28, thick_x=0.11, mat_idx=0)

    # Thin X-bracing wires between fore and aft struts (anchored right at exposed skins)
    w_out_f_bot = Vector((sign * 19.82, y_fwd, zf_fwd + 0.08))
    w_out_f_top = Vector((sign * 19.90, y_fwd, zw_out_f - 0.08))
    w_out_a_bot = Vector((sign * 19.82, y_aft, zf_aft + 0.08))
    w_out_a_top = Vector((sign * 19.90, y_aft, zw_out_a - 0.08))

    w_in_f_bot = Vector((sign * 19.52, y_fwd, zf_fwd + 0.08))
    w_in_f_top = Vector((sign * 16.95, 1.70, zw_in_f - 0.08))
    w_in_a_bot = Vector((sign * 19.52, y_aft, zf_aft + 0.08))
    w_in_a_top = Vector((sign * 16.95, -0.45, zw_in_a - 0.08))

    for w0, w1 in (
        (w_out_f_bot, w_out_a_top),
        (w_out_a_bot, w_out_f_top),
        (w_in_f_bot, w_in_a_top),
        (w_in_a_bot, w_in_f_top),
    ):
        _add_wire_brace(bm, w0, w1, radius=0.015, mat_idx=1)

    return common.finalize_mesh_object(name, bm, col, materials=mat_list, edge_split=False)


# ---------------------------------------------------------------------------
# Master Entrypoint
# ---------------------------------------------------------------------------
def build_wings_engines():
    col = common.ensure_collection("04_Wings_Engines", clear=True)
    mats = common.ensure_all_materials(refresh=False)

    _build_wing_side(-1, col, mats)
    _build_wing_side(+1, col, mats)
    _build_wing_le_windows(col, mats)

    engine_specs = [
        ("Engine_L2", "Prop_L2", -15.2, 15.0),
        ("Engine_L1", "Prop_L1", -8.9,  48.0),
        ("Engine_R1", "Prop_R1",  8.9,  82.0),
        ("Engine_R2", "Prop_R2",  15.2, 25.0),
    ]
    for eng_name, prop_name, x_pos, init_deg in engine_specs:
        _build_engine_nacelle(eng_name, x_pos, col, mats)
        _build_propeller(prop_name, x_pos, init_deg, col, mats)

    _build_float(-1, col, mats)
    _build_float(+1, col, mats)
    _build_float_struts(-1, col, mats)
    _build_float_struts(+1, col, mats)

    print(
        "[05_wings_engines] Built Wing_L/R, Wing_LE_Windows, 4 Engine nacelles, "
        "4 pivoted 3-blade Propellers, Float_L/R, and Float_Struts_L/R."
    )


if __name__ == "__main__":
    build_wings_engines()
