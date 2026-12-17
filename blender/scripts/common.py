"""
Shared parametric geometry, coordinate conventions, and Blender 4.5 PBR helpers
for the George Shepherd 1946 Retro-Futuristic Flying Boat.

Coordinate system:
  +Y : Nose (forward, +21.0 m)
  -Y : Tail (aft, -21.0 m)
  +X : Starboard (right wing, +27.0 m)
  -X : Port (left wing, -27.0 m)
  +Z : Up (waterline Z = 0.0 m)
"""

import math
import bpy
import bmesh
from mathutils import Vector

# ---------------------------------------------------------------------------
# Master Dimensions (Meters)
# ---------------------------------------------------------------------------
LENGTH = 42.0
Y_NOSE = 21.0
Y_TAIL = -21.0

WINGSPAN = 54.0
HALF_SPAN = 27.0

Y_STEP = 1.5
Y_STERN_TUCK = -13.2

Y_CANOPY_FWD = 20.82
Y_CANOPY_AFT = 10.20

ENGINE_XS = (-15.2, -8.9, 8.9, 15.2)
FLOAT_XS = (-19.8, 19.8)

# Port (-X) boarding doorway bounds
DOOR_Y_MIN = 3.35
DOOR_Y_MAX = 4.65
DOOR_Z_MIN = 0.85
DOOR_Z_MAX = 2.75


# ---------------------------------------------------------------------------
# Color & Material Helpers (Blender 4.5 Principled BSDF)
# ---------------------------------------------------------------------------
def hex_to_linear(hex_str: str, alpha: float = 1.0):
    """Convert #RRGGBB hex string to linear RGBA tuple for Blender."""
    s = hex_str.lstrip("#")
    r = int(s[0:2], 16) / 255.0
    g = int(s[2:4], 16) / 255.0
    b = int(s[4:6], 16) / 255.0

    def _lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (_lin(r), _lin(g), _lin(b), alpha)


MATERIAL_SPECS = {
    "Mat_Yellow": {
        "color": "#E8A317",
        "metallic": 0.05,
        "roughness": 0.32,
        "coat_weight": 0.35,
        "coat_roughness": 0.14,
    },
    "Mat_Red": {
        "color": "#C83E1B",
        "metallic": 0.04,
        "roughness": 0.34,
        "coat_weight": 0.30,
        "coat_roughness": 0.16,
    },
    "Mat_CanopyGlass": {
        "color": "#5BA3B8",
        "metallic": 0.0,
        "roughness": 0.08,
        "ior": 1.48,
        "alpha": 0.36,
        "transmission": 0.45,
        "coat_weight": 0.40,
        "coat_roughness": 0.04,
        "blend": True,
    },
    "Mat_WindowGlass": {
        "color": "#0E1F2A",
        "metallic": 0.15,
        "roughness": 0.06,
        "ior": 1.50,
        "coat_weight": 0.60,
        "coat_roughness": 0.04,
    },
    "Mat_WindowFrame": {
        "color": "#22262A",
        "metallic": 0.45,
        "roughness": 0.42,
    },
    "Mat_Chrome": {
        "color": "#E8ECEF",
        "metallic": 0.96,
        "roughness": 0.10,
    },
    "Mat_PropGreen": {
        "color": "#184226",
        "metallic": 0.10,
        "roughness": 0.30,
        "coat_weight": 0.25,
        "coat_roughness": 0.15,
    },
    "Mat_PropTipYellow": {
        "color": "#F2B81B",
        "metallic": 0.05,
        "roughness": 0.30,
    },
    "Mat_DarkMetal": {
        "color": "#1B1D20",
        "metallic": 0.65,
        "roughness": 0.45,
    },
    "Mat_InteriorFloor": {
        "color": "#CBB28A",
        "metallic": 0.0,
        "roughness": 0.72,
    },
    "Mat_SeatLeather": {
        "color": "#8E5A36",
        "metallic": 0.0,
        "roughness": 0.58,
    },
    "Mat_InteriorDark": {
        "color": "#151412",
        "metallic": 0.0,
        "roughness": 0.85,
    },
    "Mat_NavRed": {
        "color": "#FF2418",
        "metallic": 0.0,
        "roughness": 0.12,
        "emission_color": "#FF2418",
        "emission_strength": 5.0,
    },
    "Mat_NavGreen": {
        "color": "#18FF5A",
        "metallic": 0.0,
        "roughness": 0.12,
        "emission_color": "#18FF5A",
        "emission_strength": 5.0,
    },
    "Mat_NavWhite": {
        "color": "#FFF6DF",
        "metallic": 0.0,
        "roughness": 0.12,
        "emission_color": "#FFF6DF",
        "emission_strength": 5.0,
    },
}


def get_or_create_material(name: str, refresh: bool = False):
    """Return an existing Blender 4.5 Principled BSDF material or build it."""
    mat = bpy.data.materials.get(name)
    if mat is not None and not refresh:
        return mat

    spec = MATERIAL_SPECS.get(name, {"color": "#CCCCCC", "roughness": 0.5})
    if mat is None:
        mat = bpy.data.materials.new(name=name)

    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (300, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    alpha = spec.get("alpha", 1.0)
    bsdf.inputs["Base Color"].default_value = hex_to_linear(spec["color"], 1.0)
    bsdf.inputs["Metallic"].default_value = spec.get("metallic", 0.0)
    bsdf.inputs["Roughness"].default_value = spec.get("roughness", 0.4)
    bsdf.inputs["IOR"].default_value = spec.get("ior", 1.45)
    bsdf.inputs["Alpha"].default_value = alpha
    bsdf.inputs["Transmission Weight"].default_value = spec.get("transmission", 0.0)
    bsdf.inputs["Coat Weight"].default_value = spec.get("coat_weight", 0.0)
    bsdf.inputs["Coat Roughness"].default_value = spec.get("coat_roughness", 0.1)
    bsdf.inputs["Specular IOR Level"].default_value = spec.get("specular", 0.5)

    if "emission_color" in spec:
        bsdf.inputs["Emission Color"].default_value = hex_to_linear(spec["emission_color"], 1.0)
        bsdf.inputs["Emission Strength"].default_value = spec.get("emission_strength", 1.0)

    if spec.get("blend", False):
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
        if hasattr(mat, "use_backface_culling"):
            mat.use_backface_culling = False

    return mat


def ensure_all_materials(refresh: bool = False):
    """Create or refresh every shared material."""
    return {name: get_or_create_material(name, refresh=refresh) for name in MATERIAL_SPECS}


# ---------------------------------------------------------------------------
# Collection & Mesh Utilities
# ---------------------------------------------------------------------------
def ensure_collection(name: str, clear: bool = False):
    """Get or create collection linked under scene root; optionally purge its objects."""
    scene = bpy.context.scene
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        scene.collection.children.link(col)
    elif col.name not in [c.name for c in scene.collection.children]:
        scene.collection.children.link(col)

    if clear:
        for obj in list(col.objects):
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)
    return col


def finalize_mesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    collection,
    materials=None,
    edge_split: bool = False,
    subdiv_levels: int = 0,
    location=(0.0, 0.0, 0.0),
):
    """Convert bmesh into a clean scene object with recalculated normals and Blender 4.5 shading."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(location)
    collection.objects.link(obj)

    if materials:
        for m in materials:
            obj.data.materials.append(m)

    if subdiv_levels > 0:
        sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        sub.levels = subdiv_levels
        sub.render_levels = subdiv_levels

    if edge_split:
        es = obj.modifiers.new(name="EdgeSplit", type="EDGE_SPLIT")
        es.use_edge_angle = False
        es.use_edge_sharp = True

    return obj


# ---------------------------------------------------------------------------
# Smooth Piecewise Interpolation Helpers
# ---------------------------------------------------------------------------
def _smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _eval_table(y: float, pts, smooth: bool = True) -> float:
    """Evaluate descending-Y control table [(y0, v0), (y1, v1), ...] using smooth Catmull-Rom."""
    if y >= pts[0][0]:
        return pts[0][1]
    if y <= pts[-1][0]:
        return pts[-1][1]

    n = len(pts)
    for i in range(n - 1):
        y1, v1 = pts[i]
        y2, v2 = pts[i + 1]
        if y1 >= y >= y2:
            if abs(y1 - y2) < 1e-8:
                return v1
            t = (y1 - y) / (y1 - y2)
            if not smooth or n < 3:
                return v1 + (v2 - v1) * t

            # Catmull-Rom tangents weighted by interval lengths (prevents overshoot/ripples)
            if i > 0:
                y0, v0 = pts[i - 1]
                m1 = (v2 - v0) / max(1e-5, y0 - y2) * (y1 - y2)
            else:
                m1 = v2 - v1

            if i + 2 < n:
                y3, v3 = pts[i + 2]
                m2 = (v3 - v1) / max(1e-5, y1 - y3) * (y1 - y2)
            else:
                m2 = v2 - v1

            t2 = t * t
            t3 = t2 * t
            h00 = 2 * t3 - 3 * t2 + 1
            h10 = t3 - 2 * t2 + t
            h01 = -2 * t3 + 3 * t2
            h11 = t3 - t2
            return h00 * v1 + h10 * m1 + h01 * v2 + h11 * m2
    return pts[-1][1]


# ---------------------------------------------------------------------------
# Parametric Hull Surface Functions
# ---------------------------------------------------------------------------
_WIDTH_TABLE = [
    (21.00, 0.00),
    (20.85, 0.95),
    (20.50, 1.85),
    (19.70, 2.65),
    (18.20, 3.22),
    (16.00, 3.52),
    (13.00, 3.60),
    (1.50, 3.60),
    (-2.00, 3.45),
    (-6.00, 3.05),
    (-10.00, 2.45),
    (-14.00, 1.75),
    (-18.00, 1.02),
    (-20.40, 0.42),
    (-21.00, 0.00),
]

_Z_TOP_TABLE = [
    (21.00, 7.22),
    (20.65, 7.36),
    (20.20, 7.46),
    (18.00, 7.52),
    (10.22, 7.62),
    (10.05, 8.45),
    (9.65, 9.18),
    (8.95, 9.56),
    (7.80, 9.68),
    (5.50, 9.48),
    (1.50, 8.85),
    (-3.00, 7.90),
    (-7.50, 6.95),
    (-11.50, 6.32),
    (-15.50, 5.88),
    (-19.00, 5.42),
    (-21.00, 4.90),
]

_Z_CANOPY_TOP_TABLE = [
    (20.72, 7.38),
    (20.45, 8.18),
    (19.70, 8.82),
    (18.30, 9.20),
    (15.50, 9.32),
    (12.50, 9.22),
    (10.20, 9.02),
]

_Z_CHINE_FWD_TABLE = [
    (21.00, 2.75),
    (20.65, 2.62),
    (19.90, 2.22),
    (18.60, 1.55),
    (16.80, 0.85),
    (14.80, 0.30),
    (12.50, -0.15),
    (1.50, -0.22),
]

_Z_CHINE_AFT_TABLE = [
    (1.50, 0.28),
    (-3.00, 0.62),
    (-8.00, 1.05),
    (-13.20, 1.52),
    (-16.50, 2.35),
    (-19.50, 3.50),
    (-21.00, 4.35),
]

_Z_KEEL_FWD_TABLE = [
    (21.00, 2.65),
    (20.65, 1.92),
    (19.90, 0.95),
    (18.60, 0.00),
    (16.80, -0.82),
    (14.50, -1.42),
    (11.50, -1.68),
    (1.50, -1.72),
]

_Z_KEEL_AFT_TABLE = [
    (1.50, -0.85),
    (-3.00, -0.40),
    (-8.00, 0.20),
    (-13.20, 0.90),
    (-16.50, 1.95),
    (-19.50, 3.30),
    (-21.00, 4.30),
]

_Z_REDLINE_TABLE = [
    (21.00, 0.34),
    (19.00, 0.36),
    (15.00, 0.42),
    (10.00, 0.52),
    (4.00, 0.68),
    (1.50, 0.72),
    (-4.00, 0.96),
    (-9.00, 1.24),
    (-13.20, 1.52),
    (-14.60, 1.48),
    (-21.00, 1.48),
]


def hull_half_width(y: float) -> float:
    """Maximum half-beam width at station Y."""
    if y >= Y_NOSE or y <= Y_TAIL:
        return 0.0
    if y >= 13.0:
        # Super-elliptical blunt nose fairing for clean front curvature
        t = (Y_NOSE - y) / (Y_NOSE - 13.0)
        return 3.60 * (1.0 - (1.0 - t) ** 2.35) ** 0.52
    return _eval_table(y, _WIDTH_TABLE, smooth=True)


def hull_z_top(y: float) -> float:
    """Outer hull crown height (behind canopy: dorsal spine; forward: canopy sill level)."""
    return _eval_table(y, _Z_TOP_TABLE, smooth=True)


def hull_z_canopy_sill(y: float) -> float:
    """Canopy base sill height along nose-to-cockpit deck."""
    return _eval_table(y, [(21.0, 7.25), (20.6, 7.42), (18.0, 7.52), (10.2, 7.62)], smooth=True)


def hull_z_canopy_top(y: float) -> float:
    """Greenhouse canopy dome top height for Y in [10.20, 20.82]."""
    return _eval_table(y, _Z_CANOPY_TOP_TABLE, smooth=True)


def hull_z_chine(y: float) -> float:
    """Spray chine Z height (with crisp step at Y = 1.50)."""
    if y >= Y_STEP:
        return _eval_table(y, _Z_CHINE_FWD_TABLE, smooth=True)
    return _eval_table(y, _Z_CHINE_AFT_TABLE, smooth=True)


def hull_z_keel(y: float) -> float:
    """V-hull bottom keel Z height (with crisp step at Y = 1.50)."""
    if y >= Y_STEP:
        return _eval_table(y, _Z_KEEL_FWD_TABLE, smooth=True)
    return _eval_table(y, _Z_KEEL_AFT_TABLE, smooth=True)


def hull_z_redline(y: float) -> float:
    """Lower brick-red / upper yellow paint seam height."""
    return _eval_table(y, _Z_REDLINE_TABLE, smooth=True)


def hull_bottom_flare_exponent(y: float) -> float:
    """Exponent p in z = z_keel + (z_chine - z_keel) * u^p.
    p < 1 creates concave bow flare arching upward toward the chine;
    near mid-body p approaches ~0.90 for a clean V-hull."""
    if y >= 15.0:
        return 0.62
    if y >= 8.0:
        t = (15.0 - y) / 7.0
        return 0.62 + 0.26 * _smoothstep(t)
    return 0.88


def hull_z_shoulder(y: float) -> float:
    """Smooth aerodynamic upper cabin wall shoulder height:
    stays around ~7.0 m along the canopy (Y >= 10.22) and blends
    gently downward (never spiking upward) into the aft dorsal arch."""
    z_c = hull_z_chine(y)
    z_t = hull_z_top(y)
    if y >= 10.22:
        return max(z_c + 0.20, z_t - 0.50)
    z_sh_canopy_end = 7.12
    z_sh_aft = max(z_c + 0.20, z_c + 0.68 * max(0.20, z_t - z_c))
    if y <= 5.50:
        return min(z_t - 0.45, z_sh_aft)
    t = _smoothstep((y - 5.50) / (10.22 - 5.50))
    return min(z_t - 0.45, z_sh_aft + (z_sh_canopy_end - z_sh_aft) * t)


def hull_x_at(y: float, z: float) -> float:
    """Return half-width |X| on the outer hull skin at station (y, z)."""
    w = hull_half_width(y)
    if w <= 1e-6:
        return 0.0

    z_k = hull_z_keel(y)
    z_c = hull_z_chine(y)
    z_t = hull_z_top(y)

    # Below keel
    if z <= z_k:
        return 0.0

    # V-hull / bow flare region (keel -> chine)
    if z <= z_c:
        dz = max(1e-5, z_c - z_k)
        frac = max(0.0, min(1.0, (z - z_k) / dz))
        p = hull_bottom_flare_exponent(y)
        u = frac ** (1.0 / p)
        return w * u

    z_sh = hull_z_shoulder(y)

    if z <= z_sh:
        # Very slight tumblehome / fullness along cabin walls
        t = (z - z_c) / max(1e-5, z_sh - z_c)
        bulge = 1.0 + 0.018 * math.sin(math.pi * t)
        return w * bulge

    # Rounded roof shoulder -> centerline
    if z >= z_t:
        return 0.0
    t = max(0.0, min(1.0, (z - z_sh) / max(1e-5, z_t - z_sh)))
    return w * math.sqrt(max(0.0, 1.0 - t * t))


def hull_surface_point_and_normal(y: float, z: float, side: int = -1):
    """Query exact skin point and outward unit normal at (y, z) on side (-1 port, +1 stbd)."""
    sign = -1.0 if side < 0 else 1.0
    x = sign * hull_x_at(y, z)

    dy = 0.08
    dz = 0.08
    dx_dy = (hull_x_at(min(Y_NOSE - 0.01, y + dy), z) - hull_x_at(max(Y_TAIL + 0.01, y - dy), z)) / (2.0 * dy)
    dx_dz = (hull_x_at(y, z + dz) - hull_x_at(y, z - dz)) / (2.0 * dz)

    # Tangent along Y: (sign * dx_dy, 1, 0), Tangent along Z: (sign * dx_dz, 0, 1)
    ty = Vector((sign * dx_dy, 1.0, 0.0))
    tz = Vector((sign * dx_dz, 0.0, 1.0))
    n = tz.cross(ty) if side < 0 else ty.cross(tz)
    if n.length < 1e-6:
        n = Vector((sign, 0.0, 0.0))
    else:
        n.normalize()
    return Vector((x, y, z)), n


def hull_nose_wrap_points(z: float, y_aft: float = 16.5, num_half: int = 12):
    """Return ordered (point, normal) tuples wrapping around the blunt nose at height z
    from port (-X, y_aft) -> front (0, y_nose_at_z) -> starboard (+X, y_aft)."""
    # Find front-most Y at height z along centerline
    y_front = Y_NOSE
    for step_y in [Y_NOSE - i * 0.05 for i in range(120)]:
        if hull_z_keel(step_y) <= z <= hull_z_top(step_y) + 0.02:
            y_front = step_y
            break

    # Build dense port side from y_aft to y_front, then mirror to starboard
    samples = []
    for i in range(num_half):
        t = i / max(1, num_half - 1)
        # Cluster samples toward the curved nose corner
        y = y_aft + (y_front - y_aft) * (1.0 - (1.0 - t) ** 1.35)
        x = hull_x_at(y, z)
        samples.append((x, y))

    ring = []
    # Port side: y_aft -> y_front
    for x, y in samples[:-1]:
        pt, n = hull_surface_point_and_normal(y, z, side=-1)
        ring.append((pt, n))
    # Center front
    ring.append((Vector((0.0, y_front, z)), Vector((0.0, 1.0, 0.0))))
    # Starboard side: y_front -> y_aft
    for x, y in reversed(samples[:-1]):
        pt, n = hull_surface_point_and_normal(y, z, side=+1)
        ring.append((pt, n))
    return ring


# ---------------------------------------------------------------------------
# Shared Wing Geometry Queries (used by wings & details modules)
# ---------------------------------------------------------------------------
def wing_section_params(x_abs: float):
    """Return dict(y_le, y_te, chord, z_center, thickness) for spanwise |X| in [0, 27.0]."""
    x_root = 3.30
    x_tip = 26.85
    u = max(0.0, min(1.0, (x_abs - x_root) / (x_tip - x_root)))

    y_le = 5.05 - 2.65 * u
    y_te = -4.05 + 2.75 * (u ** 1.08)
    chord = max(1.2, y_le - y_te)

    # Very subtle 1.6 deg dihedral along center thickness line, top nearly level
    z_center = 5.20 + 0.65 * u
    thickness = 1.75 * (1.0 - 0.68 * (u ** 0.92))
    return {
        "y_le": y_le,
        "y_te": y_te,
        "chord": chord,
        "z_center": z_center,
        "thickness": thickness,
        "u": u,
    }
