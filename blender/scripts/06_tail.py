"""
06_tail.py — Vertical Stabilizer with Dorsal Fillet & Hinged Rudder, plus
Horizontal Stabilizers with Dihedral, Elevators, and Red Tip Caps.

Collection: 05_Tail
"""

import importlib
import math
import bpy
import bmesh
from mathutils import Vector

import common
importlib.reload(common)


def _naca_half_thickness(u: float, max_half_t: float) -> float:
    """Symmetric retro NACA-00xx half-thickness distribution for u in [0, 1]."""
    u = max(0.0, min(1.0, u))
    if u <= 1e-6:
        return 0.0
    # Standard NACA 4-digit thickness scaled so max half-thickness = 1.0 at u ~ 0.30
    yt = 5.0 * (
        0.2969 * math.sqrt(u)
        - 0.1260 * u
        - 0.3516 * (u ** 2)
        + 0.2843 * (u ** 3)
        - 0.1015 * (u ** 4)
    )
    # Normalize peak (~0.1000 * 5 = 0.50) -> 1.0, keep slight rounded trailing edge
    norm_t = min(1.0, yt / 0.495)
    return max_half_t * max(0.035 * (1.0 - 0.35 * u), norm_t) if u < 1.0 else max_half_t * 0.03


def _build_vertical_tail(col, mats):
    """Build large Boeing-314-style oval vertical fin + dorsal fillet + Mat_Red rudder."""
    bm = bmesh.new()

    # Vertical stations s in [0..1] from embedded spine root to rounded oval tip at Z = 16.60
    # Lower stations blend smoothly from dorsal fillet (Y=-7.5) up into the swept leading edge.
    # Format: (s, y_le, y_hinge, y_te, z_le, z_te, max_half_t)
    stations = [
        (0.00, -7.50, -18.95, -20.55, 6.45, 4.65, 0.44),   # Embedded inside dorsal spine
        (0.08, -9.80, -18.92, -20.52, 6.95, 5.20, 0.38),   # Dorsal fillet start emerging
        (0.16, -12.00, -18.89, -20.48, 7.25, 5.95, 0.34),  # Fillet sweep curve
        (0.24, -13.65, -18.85, -20.44, 7.75, 6.90, 0.31),  # Fillet-to-fin transition
        (0.34, -14.65, -18.80, -20.38, 8.85, 8.35, 0.28),
        (0.46, -15.30, -18.75, -20.30, 10.35, 10.05, 0.25),
        (0.58, -15.85, -18.70, -20.20, 11.95, 11.75, 0.22),
        (0.70, -16.40, -18.65, -20.08, 13.55, 13.40, 0.19),
        (0.81, -16.90, -18.60, -19.92, 14.95, 14.85, 0.16),
        (0.90, -17.35, -18.56, -19.68, 15.95, 15.86, 0.125),
        (0.96, -17.78, -18.54, -19.35, 16.46, 16.38, 0.075),
        (1.00, -18.18, -18.54, -19.00, 16.64, 16.58, 0.018),  # Broad Boeing 314 oval tip
    ]

    # Chordwise sampling: 14 intervals LE -> hinge, 6 intervals hinge -> TE
    u_fwd = [0.0, 0.025, 0.065, 0.13, 0.22, 0.34, 0.48, 0.62, 0.76, 0.89, 1.0]
    u_aft = [0.20, 0.45, 0.72, 0.92, 1.0]
    # Total chordwise indices: 0..10 (fwd -> hinge), 11..15 (rudder -> TE)
    hinge_idx = len(u_fwd) - 1  # 10

    # Build closed cross-section ring at each vertical station:
    # Port (+? No, -X is port, +X is starboard):
    # Start at LE (idx 0), go along +X (starboard) to TE (idx N-1), then return along -X (port)
    n_chord = len(u_fwd) + len(u_aft)
    rings = []

    for s_idx, (s, y_le, y_hinge, y_te, z_le, z_te, max_ht) in enumerate(stations):
        pts_stbd = []
        pts_port = []

        # Forward main fin (LE -> hinge)
        for j, uf in enumerate(u_fwd):
            y = y_le + (y_hinge - y_le) * uf
            z = z_le + (z_te - z_le) * (uf * 0.70)
            # Ensure bottom station stays safely embedded inside hull crown
            if s_idx == 0:
                z = min(z, common.hull_z_top(y) - 0.45)

            # Thickness uses effective upper-fin chord ratio so dorsal fillet doesn't bloat
            u_eff = uf * 0.70
            ht = _naca_half_thickness(u_eff, max_ht)
            if j == hinge_idx:
                ht *= 0.90  # subtle hinge crease
            pts_stbd.append(Vector((ht, y, z)))
            pts_port.append(Vector((-ht, y, z)))

        # Rudder (hinge -> TE)
        for k, ua in enumerate(u_aft):
            y = y_hinge + (y_te - y_hinge) * ua
            z = z_le + (z_te - z_le) * (0.70 + 0.30 * ua)
            if s_idx == 0:
                z = min(z, common.hull_z_top(y) - 0.45)
            u_eff = 0.70 + 0.30 * ua
            ht = _naca_half_thickness(u_eff, max_ht)
            if k == 0:
                ht *= 0.92
            pts_stbd.append(Vector((ht, y, z)))
            pts_port.append(Vector((-ht, y, z)))

        # Assemble ring: LE (x=0), stbd [1..n_chord-2], TE (x=0), port reversed [n_chord-2..1]
        ring_verts = []
        # LE vertex
        ring_verts.append(bm.verts.new(Vector((0.0, pts_stbd[0].y, pts_stbd[0].z))))
        # Starboard side (excluding LE and TE)
        for p in pts_stbd[1:-1]:
            ring_verts.append(bm.verts.new(p))
        # TE vertex
        ring_verts.append(bm.verts.new(Vector((0.0, pts_stbd[-1].y, pts_stbd[-1].z))))
        # Port side (TE -> LE, excluding TE and LE)
        for p in reversed(pts_port[1:-1]):
            ring_verts.append(bm.verts.new(p))

        rings.append(ring_verts)

    # Connect rings with quads, assigning Mat_Yellow (slot 0) forward and Mat_Red (slot 1) aft of hinge
    m = len(rings[0])
    te_idx = n_chord - 1
    stbd_hinge_ring_idx = hinge_idx
    port_hinge_ring_idx = m - hinge_idx

    for r_idx in range(len(rings) - 1):
        r0 = rings[r_idx]
        r1 = rings[r_idx + 1]
        for j in range(m):
            jn = (j + 1) % m
            f = bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
            # Rudder zone: between stbd_hinge_ring_idx and port_hinge_ring_idx
            is_rudder = (stbd_hinge_ring_idx <= j < port_hinge_ring_idx)
            f.material_index = 1 if is_rudder else 0

    # Cap bottom (embedded) and top oval tip cleanly
    # Bottom cap
    bm.faces.new(list(reversed(rings[0]))).material_index = 0
    # Top cap: bridge opposite sides across centerline for clean quad tip
    top_r = rings[-1]
    for j in range(te_idx):
        # Connect stbd[j]..stbd[j+1] to port[m-j-1]..port[m-j]
        v_a = top_r[j]
        v_b = top_r[j + 1]
        v_c = top_r[(m - j - 1) % m]
        v_d = top_r[(m - j) % m]
        # Avoid degenerate triangle at LE/TE
        verts_unique = []
        for v in (v_a, v_b, v_c, v_d):
            if v not in verts_unique:
                verts_unique.append(v)
        if len(verts_unique) >= 3:
            f = bm.faces.new(verts_unique)
            f.material_index = 1 if j >= stbd_hinge_ring_idx else 0

    # Mark crisp edges at trailing edge and rudder hinge line
    bm.edges.ensure_lookup_table()
    hinge_verts = set()
    te_verts = set()
    for r in rings:
        hinge_verts.add(r[stbd_hinge_ring_idx])
        hinge_verts.add(r[port_hinge_ring_idx])
        te_verts.add(r[te_idx])
    for e in bm.edges:
        if (e.verts[0] in te_verts and e.verts[1] in te_verts) or (
            e.verts[0] in hinge_verts and e.verts[1] in hinge_verts
        ):
            e.smooth = False

    obj = common.finalize_mesh_object(
        "Tail_Vertical",
        bm,
        col,
        materials=[mats["Mat_Yellow"], mats["Mat_Red"]],
        edge_split=True,
        subdiv_levels=1,
    )
    return obj


def _build_rudder_hinges(col, mats):
    """Build 4 streamlined horizontal rudder hinge fairings along the vertical fin hinge line."""
    bm = bmesh.new()

    # Exact hinge line interpolation matching _build_vertical_tail
    # Bottom (Z=5.20): Y=-18.92, Top (Z=15.86): Y=-18.56
    hinge_zs = (7.25, 9.75, 12.25, 14.65)
    for z_h in hinge_zs:
        t = (z_h - 5.20) / (15.86 - 5.20)
        y_h = -18.92 + (-18.56 - (-18.92)) * t
        max_ht = 0.36 - 0.23 * t
        ht = _naca_half_thickness(0.70, max_ht)

        # Streamlined horizontal actuator fairing straddling the hinge line
        res = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
        for v in res["verts"]:
            v.co.x = v.co.x * (ht + 0.065)
            v.co.y = (y_h - 0.03) + v.co.y * 0.30
            v.co.z = z_h + v.co.z * 0.058

    for f in bm.faces:
        f.material_index = 0

    return common.finalize_mesh_object(
        "Tail_Rudder_Hinges",
        bm,
        col,
        materials=[mats["Mat_DarkMetal"]],
        subdiv_levels=0,
    )


def _horiz_tail_section(x_abs: float):
    """Parametric planform & dihedral for horizontal stabilizer at |X| in [0, 7.90]."""
    half_span = 7.90

    # Dihedral ~3.0 deg from Z = 4.55 at centerline
    z_c = 4.55 + x_abs * math.tan(math.radians(3.0))

    # Tip rounding beyond |X| = 7.15 -> 7.90
    tip_start = 7.15
    if x_abs <= tip_start:
        ut = x_abs / tip_start
        y_le = -14.80 - 2.55 * (ut ** 1.05)
        y_te = -20.22 + 0.18 * ut
        max_ht = 0.30 * (1.0 - 0.66 * (ut ** 0.90))
    else:
        # Smooth elliptical tip rounding from |X|=7.15 to |X|=7.90
        t_tip = min(1.0, (x_abs - tip_start) / (half_span - tip_start))
        s = math.sqrt(max(0.0, 1.0 - t_tip * t_tip))
        y_le_base = -17.35
        y_te_base = -20.04
        y_mid = 0.5 * (y_le_base + y_te_base)
        half_c = 0.5 * (y_le_base - y_te_base) * s
        y_le = y_mid + half_c
        y_te = y_mid - half_c
        max_ht = 0.102 * max(0.08, s)

    return y_le, y_te, z_c, max_ht


def _build_horizontal_tail(col, mats):
    """Build continuous symmetrical 15.8 m horizontal stabilizer with elevators and red tip caps."""
    bm = bmesh.new()

    # Spanwise stations from port tip (-7.90) -> centerline (0.0) -> starboard tip (+7.90)
    half_xs = [
        0.00, 0.55, 1.40, 2.50, 3.60, 4.70, 5.80, 6.65,
        7.14, 7.16, 7.42, 7.66, 7.82, 7.90,
    ]
    xs = [-x for x in reversed(half_xs[1:])] + half_xs

    u_fwd = [0.0, 0.03, 0.08, 0.16, 0.28, 0.44, 0.62, 0.80, 1.0]
    u_aft = [0.22, 0.48, 0.74, 0.93, 1.0]
    hinge_idx = len(u_fwd) - 1  # 8
    u_hinge = 0.68
    n_chord = len(u_fwd) + len(u_aft)
    te_idx = n_chord - 1

    rings = []
    for x in xs:
        x_abs = abs(x)
        y_le, y_te, z_c, max_ht = _horiz_tail_section(x_abs)
        chord = max(0.05, y_le - y_te)
        y_hinge = y_le - chord * u_hinge

        pts_top = []
        pts_bot = []

        for j, uf in enumerate(u_fwd):
            u_c = u_hinge * uf
            y = y_le - chord * u_c
            ht = _naca_half_thickness(u_c, max_ht)
            if j == hinge_idx:
                ht *= 0.90
            pts_top.append(Vector((x, y, z_c + ht)))
            pts_bot.append(Vector((x, y, z_c - ht)))

        for k, ua in enumerate(u_aft):
            u_c = u_hinge + (1.0 - u_hinge) * ua
            y = y_le - chord * u_c
            ht = _naca_half_thickness(u_c, max_ht)
            if k == 0:
                ht *= 0.92
            pts_top.append(Vector((x, y, z_c + ht)))
            pts_bot.append(Vector((x, y, z_c - ht)))

        ring_verts = []
        ring_verts.append(bm.verts.new(Vector((x, y_le, z_c))))
        for p in pts_top[1:-1]:
            ring_verts.append(bm.verts.new(p))
        ring_verts.append(bm.verts.new(Vector((x, y_te, z_c))))
        for p in reversed(pts_bot[1:-1]):
            ring_verts.append(bm.verts.new(p))
        rings.append(ring_verts)

    m = len(rings[0])
    top_hinge_idx = hinge_idx
    bot_hinge_idx = m - hinge_idx

    for i in range(len(xs) - 1):
        x_mid = 0.5 * (abs(xs[i]) + abs(xs[i + 1]))
        is_tip_cap = x_mid > 7.15
        is_inside_fuse = x_mid < 0.50

        r0 = rings[i]
        r1 = rings[i + 1]
        for j in range(m):
            jn = (j + 1) % m
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            is_elevator = (top_hinge_idx <= j < bot_hinge_idx) and not is_inside_fuse
            f.material_index = 1 if (is_tip_cap or is_elevator) else 0

    # Cap extreme port & starboard tips cleanly
    for end_ring, flip in ((rings[0], True), (rings[-1], False)):
        for j in range(te_idx):
            v_a = end_ring[j]
            v_b = end_ring[j + 1]
            v_c = end_ring[(m - j - 1) % m]
            v_d = end_ring[(m - j) % m]
            verts = []
            for v in ((v_d, v_c, v_b, v_a) if flip else (v_a, v_b, v_c, v_d)):
                if v not in verts:
                    verts.append(v)
            if len(verts) >= 3:
                f = bm.faces.new(verts)
                f.material_index = 1

    # Sharp edges along trailing edge and elevator hinge outside fuselage
    bm.edges.ensure_lookup_table()
    hinge_verts = set()
    te_verts = set()
    for x, r in zip(xs, rings):
        te_verts.add(r[te_idx])
        if 0.50 <= abs(x) <= 7.16:
            hinge_verts.add(r[top_hinge_idx])
            hinge_verts.add(r[bot_hinge_idx])
    for e in bm.edges:
        if (e.verts[0] in te_verts and e.verts[1] in te_verts) or (
            e.verts[0] in hinge_verts and e.verts[1] in hinge_verts
        ):
            e.smooth = False

    return common.finalize_mesh_object(
        "Tail_Horizontal",
        bm,
        col,
        materials=[mats["Mat_Yellow"], mats["Mat_Red"]],
        edge_split=True,
        subdiv_levels=1,
    )


def build():
    mats = common.ensure_all_materials(refresh=False)
    col = common.ensure_collection("05_Tail", clear=True)

    _build_vertical_tail(col, mats)
    _build_rudder_hinges(col, mats)
    _build_horizontal_tail(col, mats)
    print("[06_tail] Built Tail_Vertical, Tail_Rudder_Hinges, and Tail_Horizontal.")


if __name__ == "__main__":
    build()
