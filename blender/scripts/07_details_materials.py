"""
07_details_materials.py — Curved Art Deco Chrome Nose Emblem, Dorsal Astro-Dome,
3 Swept L-Antennas, Flush Dorsal Hatches, Wingtip/Tail Navigation Lights,
and Unified 1946 Lacquered Aluminum PBR Material Polish.

Collection: 06_Details
"""

import importlib
import math
import bpy
import bmesh
from mathutils import Vector

import common
importlib.reload(common)


# ---------------------------------------------------------------------------
# Hull Skin Projection Helpers
# ---------------------------------------------------------------------------
def _nose_skin_point(x_target: float, z: float, offset: float = 0.0):
    """Find exact (point, outward_normal) on blunt nose skin at (x_target, z)."""
    side = -1 if x_target < 0.0 else 1
    x_abs = abs(x_target)
    if x_abs < 1e-4:
        # Centerline front Y where z lies between keel and top
        y_front = common.Y_NOSE
        for step_y in [common.Y_NOSE - i * 0.01 for i in range(400)]:
            if common.hull_z_keel(step_y) <= z <= common.hull_z_top(step_y) + 0.02:
                y_front = step_y
                break
        n = Vector((0.0, 1.0, 0.0))
        return Vector((0.0, y_front, z)) + n * offset, n

    # Bisection on Y in [15.5, Y_NOSE] where hull_x_at(y, z) increases as Y decreases
    y_hi = common.Y_NOSE - 0.002
    y_lo = 15.5
    for _ in range(22):
        y_mid = 0.5 * (y_lo + y_hi)
        if common.hull_x_at(y_mid, z) < x_abs:
            y_hi = y_mid
        else:
            y_lo = y_mid
    y_hit = 0.5 * (y_lo + y_hi)
    pt, n = common.hull_surface_point_and_normal(y_hit, z, side=side)
    return pt + n * offset, n


def _dorsal_roof_point(x: float, y: float, offset: float = 0.0):
    """Query exact crown/shoulder roof point and upward normal at (x, y) on dorsal skin."""
    w = max(0.05, common.hull_half_width(y))
    z_c = common.hull_z_chine(y)
    z_t = common.hull_z_top(y)
    z_sh = min(z_t - 0.48, max(z_c + 0.20, z_c + 0.70 * max(0.20, z_t - z_c)))

    ux = max(-0.98, min(0.98, x / w))
    z_local = z_sh + (z_t - z_sh) * math.sqrt(max(0.0, 1.0 - ux * ux))

    # Approximate upward surface normal on elliptical roof crown
    dz_dx = -(z_t - z_sh) * ux / max(0.08, w * math.sqrt(max(0.02, 1.0 - ux * ux)))
    dy = 0.10
    z_t_p = common.hull_z_top(min(common.Y_NOSE - 0.01, y + dy))
    z_t_m = common.hull_z_top(max(common.Y_TAIL + 0.01, y - dy))
    dz_dy = (z_t_p - z_t_m) / (2.0 * dy)

    n = Vector((-dz_dx, -dz_dy, 1.0)).normalized()
    return Vector((x, y, z_local)) + n * offset, n


def _add_curved_nose_bar(
    bm: bmesh.types.BMesh,
    xs,
    z_bot_fn,
    z_top_fn,
    off_back: float,
    off_front: float,
    mat_idx: int,
):
    """Build a solid curved 3D strip projected onto the nose skin across xs."""
    n_x = len(xs)
    rings = []
    for x in xs:
        zb = z_bot_fn(x)
        zt = z_top_fn(x)
        p_bf, _ = _nose_skin_point(x, zb, off_front)
        p_tf, _ = _nose_skin_point(x, zt, off_front)
        p_tb, _ = _nose_skin_point(x, zt, off_back)
        p_bb, _ = _nose_skin_point(x, zb, off_back)
        rings.append([bm.verts.new(p) for p in (p_bf, p_tf, p_tb, p_bb)])

    for i in range(n_x - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        for j in range(4):
            jn = (j + 1) % 4
            f = bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
            f.material_index = mat_idx

    # Cap ends
    f_l = bm.faces.new(list(reversed(rings[0])))
    f_l.material_index = mat_idx
    f_r = bm.faces.new(rings[-1])
    f_r.material_index = mat_idx


# ---------------------------------------------------------------------------
# 1) Curved Art Deco Winged Chrome Nose Emblem
# ---------------------------------------------------------------------------
def _build_nose_emblem(col, mats):
    """Build curved Art Deco winged chrome emblem wrapped cleanly on blunt nose."""
    bm = bmesh.new()

    # Central shield dark backing (mat 1 = Mat_DarkMetal)
    shield_xs = [-0.50 + 1.00 * i / 12 for i in range(13)]

    def _shield_z_bot(x):
        # Classic Art Deco V-chevron bottom kissing the bow flare apex at Z ~ 2.66
        return 2.64 + 0.16 * (abs(x) / 0.50) ** 1.35

    def _shield_z_top(x):
        return 3.28 - 0.03 * (abs(x) / 0.50) ** 2

    _add_curved_nose_bar(bm, shield_xs, _shield_z_bot, _shield_z_top, -0.025, 0.036, mat_idx=1)

    # Outer chrome shield bezel strips (mat 0 = Mat_Chrome)
    _add_curved_nose_bar(
        bm,
        [-0.53 + 1.06 * i / 12 for i in range(13)],
        lambda x: _shield_z_top(x) - 0.050,
        lambda x: _shield_z_top(x) + 0.025,
        0.010,
        0.068,
        mat_idx=0,
    )
    _add_curved_nose_bar(
        bm,
        [-0.53 + 1.06 * i / 12 for i in range(13)],
        lambda x: _shield_z_bot(x) - 0.025,
        lambda x: _shield_z_bot(x) + 0.050,
        0.010,
        0.068,
        mat_idx=0,
    )
    for x_edge in (-0.49, 0.49):
        _add_curved_nose_bar(
            bm,
            [x_edge - 0.035, x_edge + 0.035],
            lambda x: _shield_z_bot(x) + 0.01,
            lambda x: _shield_z_top(x) - 0.01,
            0.010,
            0.066,
            mat_idx=0,
        )

    # 3 vertical fluted Art Deco center ribs inside shield (Mat_Chrome)
    for x_rib, w_rib in ((-0.22, 0.034), (0.0, 0.042), (0.22, 0.034)):
        _add_curved_nose_bar(
            bm,
            [x_rib - w_rib, x_rib + w_rib],
            lambda x: _shield_z_bot(x) + 0.06,
            lambda x: _shield_z_top(x) - 0.06,
            0.020,
            0.066,
            mat_idx=0,
        )

    # Symmetrical fluted Art Deco wings wrapping closely above bow flare apex
    for sign in (-1.0, 1.0):
        wing_back_xs = [sign * (0.48 + (1.76 - 0.48) * i / 14) for i in range(15)]
        if sign < 0:
            wing_back_xs.reverse()

        def _wb_bot(x):
            u = max(0.0, (abs(x) - 0.48) / 1.28)
            return 2.74 + 0.36 * (u ** 1.15)

        def _wb_top(x):
            u = max(0.0, (abs(x) - 0.48) / 1.28)
            return 3.24 - 0.06 * u

        _add_curved_nose_bar(bm, wing_back_xs, _wb_bot, _wb_top, -0.020, 0.032, mat_idx=1)

        # 4 stepped horizontal fluted chrome wing bars
        wing_bars = [
            (0.46, 1.84, 3.14, 3.23),
            (0.46, 1.56, 3.01, 3.09),
            (0.46, 1.28, 2.88, 2.96),
            (0.46, 1.00, 2.75, 2.83),
        ]
        for x_in, x_out, zb, zt in wing_bars:
            n_seg = 12
            xs = [sign * (x_in + (x_out - x_in) * i / n_seg) for i in range(n_seg + 1)]
            if sign < 0:
                xs.reverse()

            def _bar_bot(x, zb=zb, zt=zt, xo=x_out, xi=x_in):
                u = max(0.0, min(1.0, (abs(x) - xi) / max(0.01, xo - xi)))
                return zb + 0.35 * (zt - zb) * (u ** 2.2)

            def _bar_top(x, zb=zb, zt=zt, xo=x_out, xi=x_in):
                u = max(0.0, min(1.0, (abs(x) - xi) / max(0.01, xo - xi)))
                return zt - 0.25 * (zt - zb) * (u ** 2.2)

            _add_curved_nose_bar(bm, xs, _bar_bot, _bar_top, 0.012, 0.064, mat_idx=0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return common.finalize_mesh_object(
        "Nose_Emblem",
        bm,
        col,
        materials=[mats["Mat_Chrome"], mats["Mat_DarkMetal"]],
        subdiv_levels=0,
    )


# ---------------------------------------------------------------------------
# 2) Dorsal Details: Astro-Dome, 3 Swept L-Antennas, Flush Dorsal Hatches
# ---------------------------------------------------------------------------
def _build_astro_dome(col, mats):
    """Build small chrome-rimmed translucent astro-dome on the dorsal brow."""
    bm = bmesh.new()
    y_c = 9.15
    p_base, n_up = _dorsal_roof_point(0.0, y_c, offset=-0.04)

    # Chrome bezel ring (mat 0)
    n_seg = 24
    r_in = 0.32
    r_out = 0.40
    elong_y = 1.22
    ring_bot_out, ring_top_out, ring_top_in = [], [], []
    for i in range(n_seg):
        ang = 2.0 * math.pi * i / n_seg
        dx = math.cos(ang)
        dy = math.sin(ang) * elong_y
        pt_o, _ = _dorsal_roof_point(dx * r_out, y_c + dy * r_out, offset=-0.06)
        pt_to, _ = _dorsal_roof_point(dx * r_out, y_c + dy * r_out, offset=0.045)
        pt_ti, _ = _dorsal_roof_point(dx * r_in, y_c + dy * r_in, offset=0.056)
        ring_bot_out.append(bm.verts.new(pt_o))
        ring_top_out.append(bm.verts.new(pt_to))
        ring_top_in.append(bm.verts.new(pt_ti))

    for i in range(n_seg):
        inext = (i + 1) % n_seg
        f1 = bm.faces.new((ring_bot_out[i], ring_bot_out[inext], ring_top_out[inext], ring_top_out[i]))
        f2 = bm.faces.new((ring_top_out[i], ring_top_out[inext], ring_top_in[inext], ring_top_in[i]))
        f1.material_index = 0
        f2.material_index = 0

    # Translucent glass blister dome (mat 1 = Mat_CanopyGlass)
    dome_rings = [ring_top_in]
    v_levels = 5
    for lv in range(1, v_levels):
        phi = (math.pi * 0.5) * (lv / v_levels)
        rad = r_in * math.cos(phi)
        h_up = 0.19 * math.sin(phi)
        row = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            dx = math.cos(ang) * rad
            dy = math.sin(ang) * rad * elong_y
            pt, n = _dorsal_roof_point(dx, y_c + dy, offset=0.056 + h_up)
            row.append(bm.verts.new(pt))
        dome_rings.append(row)

    for r_i in range(len(dome_rings) - 1):
        r0 = dome_rings[r_i]
        r1 = dome_rings[r_i + 1]
        for i in range(n_seg):
            inext = (i + 1) % n_seg
            f = bm.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
            f.material_index = 1

    # Apex vertex
    pt_apex, _ = _dorsal_roof_point(0.0, y_c, offset=0.056 + 0.19)
    v_apex = bm.verts.new(pt_apex)
    top_row = dome_rings[-1]
    for i in range(n_seg):
        inext = (i + 1) % n_seg
        f = bm.faces.new((top_row[i], top_row[inext], v_apex))
        f.material_index = 1

    return common.finalize_mesh_object(
        "Dorsal_Astro_Dome",
        bm,
        col,
        materials=[mats["Mat_Chrome"], mats["Mat_CanopyGlass"]],
        subdiv_levels=0,
    )


def _build_dorsal_antennas(col, mats):
    """Build 3 small swept L-shaped dorsal spine antennas matching 02_side.jpg."""
    bm = bmesh.new()

    antenna_ys = (7.25, 1.60, -3.20)
    for y_ant in antenna_ys:
        p0, _ = _dorsal_roof_point(0.0, y_ant, offset=-0.10)
        p_base, _ = _dorsal_roof_point(0.0, y_ant, offset=0.025)
        p_knee = p_base + Vector((0.0, -0.18, 0.37))
        p_tip = p_knee + Vector((0.0, -0.38, 0.03))

        # Build clean tapered swept mast + aft L-whip
        segments = [
            (p0, 0.045, 0.095, 0),
            (p_base, 0.038, 0.080, 0),
            (p_base + Vector((0.0, -0.04, 0.10)), 0.026, 0.055, 1),
            (p_knee, 0.018, 0.036, 1),
            (p_knee + Vector((0.0, -0.05, 0.03)), 0.015, 0.026, 1),
            (p_tip, 0.008, 0.012, 1),
        ]

        n_sides = 8
        rings = []
        for idx, (pt, rx, ry, _) in enumerate(segments):
            ring = []
            for s in range(n_sides):
                ang = 2.0 * math.pi * s / n_sides
                # Keep upper L-whip circular around Y-axis; mast around Z-axis
                if idx >= 4:
                    v_off = Vector((math.cos(ang) * rx, 0.0, math.sin(ang) * rx))
                else:
                    v_off = Vector((math.cos(ang) * rx, math.sin(ang) * ry, 0.0))
                ring.append(bm.verts.new(pt + v_off))
            rings.append(ring)

        for r_i in range(len(rings) - 1):
            r0 = rings[r_i]
            r1 = rings[r_i + 1]
            mat_i = segments[r_i][3]
            for s in range(n_sides):
                sn = (s + 1) % n_sides
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_i

        f_cap = bm.faces.new(rings[-1])
        f_cap.material_index = 1

    return common.finalize_mesh_object(
        "Dorsal_Antennas",
        bm,
        col,
        materials=[mats["Mat_Chrome"], mats["Mat_DarkMetal"]],
        subdiv_levels=0,
    )


def _add_dorsal_hatch_patch(bm: bmesh.types.BMesh, x0: float, x1: float, y0: float, y1: float):
    """Add a flush curved dorsal hatch panel (Mat_Yellow) + thin recessed dark seam border."""
    border = 0.045
    # Outer dark border loop (inset slightly less) & inner yellow panel raised slightly
    nx = 6
    ny = 6

    def _add_curved_sheet(xa, xb, ya, yb, off, mat_i):
        grid = []
        for iy in range(ny + 1):
            v_y = ya + (yb - ya) * (iy / ny)
            row = []
            for ix in range(nx + 1):
                v_x = xa + (xb - xa) * (ix / nx)
                pt, _ = _dorsal_roof_point(v_x, v_y, offset=off)
                row.append(bm.verts.new(pt))
            grid.append(row)
        for iy in range(ny):
            for ix in range(nx):
                f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
                f.material_index = mat_i

    # Dark border outline frame slightly proud of skin
    _add_curved_sheet(x0 - border, x1 + border, y0 - border, y1 + border, 0.008, mat_i=0)
    # Inner yellow hatch cover slightly prouder so only crisp border line shows
    _add_curved_sheet(x0, x1, y0, y1, 0.013, mat_i=1)

    # Two small aft hinge knuckles matching 04_top.jpg
    for hx in (x0 + 0.25 * (x1 - x0), x0 + 0.75 * (x1 - x0)):
        _add_curved_sheet(hx - 0.06, hx + 0.06, y0 - 0.11, y0 + 0.02, 0.024, mat_i=0)


def _build_dorsal_hatches(col, mats):
    """Build subtle flush dorsal hatch outlines matching 04_top.jpg."""
    bm = bmesh.new()

    # Forward twin cargo/service hatches (Y = 4.10..6.45, |X| = 0.55..1.70)
    _add_dorsal_hatch_patch(bm, -1.70, -0.55, 4.10, 6.45)
    _add_dorsal_hatch_patch(bm, 0.55, 1.70, 4.10, 6.45)

    # Aft twin inspection hatches (Y = -5.30..-3.85, |X| = 0.48..1.22)
    _add_dorsal_hatch_patch(bm, -1.22, -0.48, -5.30, -3.85)
    _add_dorsal_hatch_patch(bm, 0.48, 1.22, -5.30, -3.85)

    return common.finalize_mesh_object(
        "Dorsal_Hatches",
        bm,
        col,
        materials=[mats["Mat_DarkMetal"], mats["Mat_Yellow"]],
        subdiv_levels=0,
    )


# ---------------------------------------------------------------------------
# 3) Navigation Lights (Wingtips + Tailcone)
# ---------------------------------------------------------------------------
def _add_nav_light_unit(
    bm: bmesh.types.BMesh,
    center: Vector,
    forward_dir: Vector,
    rad: float,
    length: float,
    mat_lens_idx: int,
    mat_bezel_idx: int,
):
    """Build a streamlined teardrop nav light housing (chrome bezel + glowing lens)."""
    fwd = forward_dir.normalized()
    up = Vector((0.0, 0.0, 1.0))
    if abs(fwd.dot(up)) > 0.95:
        up = Vector((1.0, 0.0, 0.0))
    right = fwd.cross(up).normalized()
    up = right.cross(fwd).normalized()

    # Teardrop stations along fwd axis: aft bezel (-0.65*length .. +0.05*length), lens dome (+0.05 .. +0.45)
    stations = [
        (-0.65 * length, 0.25 * rad, mat_bezel_idx),
        (-0.35 * length, 0.85 * rad, mat_bezel_idx),
        (0.02 * length, 1.00 * rad, mat_bezel_idx),
        (0.05 * length, 0.94 * rad, mat_lens_idx),
        (0.22 * length, 0.80 * rad, mat_lens_idx),
        (0.36 * length, 0.52 * rad, mat_lens_idx),
        (0.45 * length, 0.18 * rad, mat_lens_idx),
    ]
    n_seg = 14
    rings = []
    for d, r, _ in stations:
        ring = []
        for s in range(n_seg):
            ang = 2.0 * math.pi * s / n_seg
            p = center + fwd * d + right * (math.cos(ang) * r) + up * (math.sin(ang) * r * 0.72)
            ring.append(bm.verts.new(p))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        m_idx = stations[i + 1][2]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = m_idx

    bm.faces.new(list(reversed(rings[0]))).material_index = mat_bezel_idx
    bm.faces.new(rings[-1]).material_index = mat_lens_idx


def _build_nav_lights(col, mats):
    """Build port red, starboard green wingtip lights + white tailcone light."""
    bm = bmesh.new()

    tip = common.wing_section_params(26.85)
    # Match elliptical rounded wingtip leading-edge corner at |X| ~ 26.95 (Y ~ 1.24, Z ~ 5.85)
    p_252 = common.wing_section_params(25.20)
    y_apex = p_252["y_le"] - 0.38 * p_252["chord"]
    y_wing_tip = y_apex + 0.22 * (tip["y_le"] - y_apex)
    z_wing_tip = tip["z_center"]

    # Port (-X) red nav light (slots: 0=Mat_Chrome, 1=Mat_NavRed, 2=Mat_NavGreen, 3=Mat_NavWhite)
    _add_nav_light_unit(
        bm,
        center=Vector((-26.96, y_wing_tip, z_wing_tip)),
        forward_dir=Vector((-0.78, 0.625, 0.0)),
        rad=0.105,
        length=0.38,
        mat_lens_idx=1,
        mat_bezel_idx=0,
    )

    # Starboard (+X) green nav light
    _add_nav_light_unit(
        bm,
        center=Vector((26.96, y_wing_tip, z_wing_tip)),
        forward_dir=Vector((0.78, 0.625, 0.0)),
        rad=0.105,
        length=0.38,
        mat_lens_idx=2,
        mat_bezel_idx=0,
    )

    # Tailcone white nav light at (0, -21.02, 4.92)
    _add_nav_light_unit(
        bm,
        center=Vector((0.0, -20.96, 4.92)),
        forward_dir=Vector((0.0, -1.0, 0.0)),
        rad=0.105,
        length=0.38,
        mat_lens_idx=3,
        mat_bezel_idx=0,
    )

    return common.finalize_mesh_object(
        "Nav_Lights",
        bm,
        col,
        materials=[
            mats["Mat_Chrome"],
            mats["Mat_NavRed"],
            mats["Mat_NavGreen"],
            mats["Mat_NavWhite"],
        ],
        subdiv_levels=0,
    )


# ---------------------------------------------------------------------------
# 4) Unified 1946 Lacquered Aluminum Material Polish Pass
# ---------------------------------------------------------------------------
def _polish_materials():
    """Refresh all shared materials and tune 1946 lacquered aluminum sheen (glTF-safe)."""
    mats = common.ensure_all_materials(refresh=True)

    # Pure Principled BSDF scalar tuning ensures identical look in EEVEE Next and Three.js .glb
    lacquer_tweaks = {
        "Mat_Yellow": {
            "Metallic": 0.08,
            "Roughness": 0.27,
            "Coat Weight": 0.45,
            "Coat Roughness": 0.11,
            "Specular IOR Level": 0.58,
        },
        "Mat_Red": {
            "Metallic": 0.06,
            "Roughness": 0.29,
            "Coat Weight": 0.40,
            "Coat Roughness": 0.13,
            "Specular IOR Level": 0.56,
        },
        "Mat_Chrome": {
            "Metallic": 0.98,
            "Roughness": 0.08,
            "Coat Weight": 0.15,
            "Coat Roughness": 0.04,
        },
    }

    for mat_name, props in lacquer_tweaks.items():
        mat = mats.get(mat_name)
        if not mat or not mat.use_nodes:
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        for k, v in props.items():
            if k in bsdf.inputs:
                bsdf.inputs[k].default_value = v

    return mats


def build():
    mats = _polish_materials()
    col = common.ensure_collection("06_Details", clear=True)

    _build_nose_emblem(col, mats)
    _build_astro_dome(col, mats)
    _build_dorsal_antennas(col, mats)
    _build_dorsal_hatches(col, mats)
    _build_nav_lights(col, mats)
    print("[07_details_materials] Built Nose_Emblem, Dorsal details, Nav_Lights, and polished PBR materials.")


if __name__ == "__main__":
    build()
