"""
Riyadh Air International Airport — Phase 1 Masterplan Automation Script
=====================================================================
Generates a true-scale (1 Blender unit = 1 meter) organized 3D airport
masterplan in Blender, saves the .blend file, exports lightweight web/iPad
previews (.glb / .stl), and renders inspection screenshots via Cycles CPU.

Coordinate System:
    +Y = North (Airside: Concourses, Aprons, Taxiways, Runways)
    -Y = South (Landside: Viaduct, Forecourt Plaza, Parking, Approach Road)
    -X = West  (Concourse A, Cargo Terminal)
    +X = East  (Concourse C, ATC Tower, Aircraft Hangars)
    +Z = Up    (Z = 0.0 m is airfield/apron ground datum)

Run headless from repo root:
    blender --background --python scripts/phase1_masterplan.py
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
BLEND_DIR = os.path.join(REPO_ROOT, "blender")
EXPORT_DIR = os.path.join(REPO_ROOT, "exports")
RENDER_DIR = os.path.join(REPO_ROOT, "renders")

for d in (BLEND_DIR, EXPORT_DIR, RENDER_DIR):
    os.makedirs(d, exist_ok=True)


# ---------------------------------------------------------------------------
# Utility Helpers
# ---------------------------------------------------------------------------
def hex_to_rgba(hex_str, alpha=1.0):
    """Convert #RRGGBB hex string to linear RGBA tuple for Blender."""
    hex_str = hex_str.lstrip("#")
    r_s, g_s, b_s = [int(hex_str[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]

    def srgb_to_linear(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (srgb_to_linear(r_s), srgb_to_linear(g_s), srgb_to_linear(b_s), alpha)


def clear_scene():
    """Reset the Blender scene completely."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    return scene


def create_collection(name, parent=None):
    """Create a named collection linked under parent (or scene root)."""
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, col):
    """Link object solely to target collection."""
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def make_material(name, hex_color, roughness=0.5, metallic=0.0,
                  transmission=0.0, ior=1.45, alpha=1.0, emission_strength=0.0,
                  emission_hex=None):
    """Create a Principled BSDF material (Blender 4.0 compatible)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    rgba = hex_to_rgba(hex_color, alpha)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    elif "Transmission" in bsdf.inputs:
        bsdf.inputs["Transmission"].default_value = transmission
    if alpha < 1.0 and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission_strength > 0.0 and "Emission Strength" in bsdf.inputs:
        e_hex = emission_hex if emission_hex else hex_color
        bsdf.inputs["Emission Color"].default_value = hex_to_rgba(e_hex, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    # Viewport display color (useful in Solid/Workbench view)
    mat.diffuse_color = rgba
    mat.metallic = metallic
    mat.roughness = roughness
    return mat


def add_box(name, size, location, col, mat, rotation=(0, 0, 0), bevel_width=0.0):
    """Create a clean box mesh with bottom at location.z if desired (centered by default)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel_width > 0.0:
        bmesh.ops.bevel(
            bm, geom=list(bm.edges), offset=bevel_width,
            segments=2, affect='EDGES', clamp_overlap=True
        )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    if mat:
        obj.data.materials.append(mat)
    return link_obj(obj, col)


def add_cylinder(name, radius_bottom, radius_top, depth, segments, location, col, mat,
                 rotation=(0, 0, 0), smooth=True):
    """Create a cone/cylinder frustum."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segments,
        radius1=radius_bottom, radius2=radius_top, depth=depth
    )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    if mat:
        obj.data.materials.append(mat)
    return link_obj(obj, col)


def add_plane(name, width, depth, location, col, mat):
    """Create a horizontal plane centered at location."""
    bm = bmesh.new()
    hw, hd = width / 2.0, depth / 2.0
    v1 = bm.verts.new((-hw, -hd, 0.0))
    v2 = bm.verts.new((hw, -hd, 0.0))
    v3 = bm.verts.new((hw, hd, 0.0))
    v4 = bm.verts.new((-hw, hd, 0.0))
    bm.faces.new((v1, v2, v3, v4))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    if mat:
        obj.data.materials.append(mat)
    return link_obj(obj, col)


def add_arched_roof(name, width, depth, base_z, arch_height, wave_amp,
                    thickness, seg_x, seg_y, location, col, mat,
                    taper_ends=True):
    """Build a monumental dune/wave-inspired double-curved vaulted roof slab."""
    bm = bmesh.new()
    hw, hd = width / 2.0, depth / 2.0
    top_grid = []
    bot_grid = []

    for iy in range(seg_y + 1):
        ty = iy / seg_y  # 0..1
        y = -hd + ty * depth
        # Gentle arching front-to-back + subtle dune undulation
        env_y = math.sin(ty * math.pi)
        wave_y = math.cos(ty * 2.0 * math.pi) * wave_amp * 0.5
        row_t = []
        row_b = []
        for ix in range(seg_x + 1):
            tx = ix / seg_x
            x = -hw + tx * width
            # Multi-vault rhythmic sine wave along X (like Riyadh dunes / modern hubs)
            env_x = math.sin(tx * math.pi) if taper_ends else 1.0
            rib = abs(math.sin(tx * 4.0 * math.pi)) * wave_amp
            z_top = base_z + env_y * arch_height * (0.65 + 0.35 * env_x) + (rib + wave_y) * (0.3 + 0.7 * env_y)
            z_bot = z_top - thickness
            row_t.append(bm.verts.new((x, y, z_top)))
            row_b.append(bm.verts.new((x, y, z_bot)))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    # Top and bottom faces
    for iy in range(seg_y):
        for ix in range(seg_x):
            bm.faces.new((
                top_grid[iy][ix], top_grid[iy][ix + 1],
                top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix]
            ))
            bm.faces.new((
                bot_grid[iy][ix], bot_grid[iy + 1][ix],
                bot_grid[iy + 1][ix + 1], bot_grid[iy][ix + 1]
            ))

    # Perimeter fascia walls
    for ix in range(seg_x):
        bm.faces.new((bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix]))
        bm.faces.new((top_grid[seg_y][ix], top_grid[seg_y][ix + 1], bot_grid[seg_y][ix + 1], bot_grid[seg_y][ix]))
    for iy in range(seg_y):
        bm.faces.new((top_grid[iy][0], top_grid[iy + 1][0], bot_grid[iy + 1][0], bot_grid[iy][0]))
        bm.faces.new((bot_grid[iy][seg_x], bot_grid[iy + 1][seg_x], top_grid[iy + 1][seg_x], top_grid[iy][seg_x]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    if mat:
        obj.data.materials.append(mat)
    return link_obj(obj, col)


def add_rounded_pier(name, width, length, height, z_base, location, col, mat, seg_arc=12):
    """Create a sleek concourse pier hull with rounded semicircular airside tip."""
    bm = bmesh.new()
    hw = width / 2.0
    body_len = length - hw  # straight portion before semicircular tip

    # Build 2D footprint starting at south-west corner (y = 0) going CCW
    pts = [(-hw, 0.0), (hw, 0.0), (hw, body_len)]
    for i in range(1, seg_arc):
        ang = (math.pi * i) / seg_arc
        pts.append((math.cos(ang) * hw, body_len + math.sin(ang) * hw))
    pts.append((-hw, body_len))

    bot_v = [bm.verts.new((px, py, z_base)) for px, py in pts]
    top_v = [bm.verts.new((px, py, z_base + height)) for px, py in pts]

    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot_v[i], bot_v[j], top_v[j], top_v[i]))
    bm.faces.new(list(reversed(bot_v)))
    bm.faces.new(top_v)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    if mat:
        obj.data.materials.append(mat)
    return link_obj(obj, col)


def make_camera(name, location, target, col, lens=35.0, ortho_scale=None):
    """Create a camera aimed smoothly at target."""
    cam_data = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cam_data.type = 'ORTHO'
        cam_data.ortho_scale = ortho_scale
    else:
        cam_data.type = 'PERSP'
        cam_data.lens = lens
    cam_data.clip_start = 1.0
    cam_data.clip_end = 15000.0
    cam = bpy.data.objects.new(name, cam_data)
    cam.location = Vector(location)
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    return link_obj(cam, col)


def setup_world_and_render(scene):
    """Configure Nishita golden-afternoon Riyadh sky and Cycles CPU renderer."""
    world = bpy.data.worlds.new("Riyadh_Desert_Sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = 'NISHITA'
    sky.sun_disc = True
    sky.sun_elevation = math.radians(24.0)  # warm late-afternoon architectural light
    sky.sun_rotation = math.radians(135.0)  # raking side light from SW across terminal & piers
    sky.altitude = 612.0  # Riyadh real elevation ~612 m
    sky.air_density = 1.0
    sky.dust_density = 1.3  # subtle Arabian desert warmth
    sky.ozone_density = 1.0

    bg.inputs["Strength"].default_value = 0.35
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Cycles CPU (reliable headless rendering without GPU/X11)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 48
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.use_denoising = False

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX' if 'AgX' in [
        i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items
    ] else 'Filmic'
    scene.view_settings.exposure = -1.65


# ---------------------------------------------------------------------------
# Main Masterplan Builder
# ---------------------------------------------------------------------------
def build_airport():
    scene = clear_scene()

    # 1. Create exact requested collection hierarchy
    root = create_collection("RIYADH_AIRPORT")
    cols = {}
    col_names = [
        "Airport_Exterior", "Main_Terminal", "Concourse_A", "Concourse_B",
        "Concourse_C", "Cargo_Terminal", "Control_Tower", "Runways",
        "Taxiways", "Aircraft_Apron", "Hangars", "Roads",
        "Landscaping", "Interior_Furniture", "Lighting", "Signage", "_LIBRARY"
    ]
    for name in col_names:
        cols[name] = create_collection(name, parent=root)

    # 2. Consistent Brand & Architectural PBR Materials
    mats = {
        "indigo":    make_material("MAT_Indigo_Deep", "#140A2E", roughness=0.38, metallic=0.18),
        "amethyst":  make_material("MAT_Amethyst_Royal", "#3B1E7A", roughness=0.36, metallic=0.22),
        "gold":      make_material("MAT_Gold_Champagne", "#D4AF37", roughness=0.26, metallic=0.90),
        "gold_soft": make_material("MAT_Gold_Architectural", "#C19B3B", roughness=0.40, metallic=0.60),
        "limestone": make_material("MAT_Limestone_Riyadh", "#CEBEA2", roughness=0.78, metallic=0.0),
        "limestone_dark": make_material("MAT_Limestone_Plinth", "#8E7F69", roughness=0.80, metallic=0.0),
        "glass":     make_material("MAT_Glass_Solar_Blue", "#5A89AD", roughness=0.06, metallic=0.22, transmission=0.58, ior=1.52),
        "glass_cab": make_material("MAT_Glass_ATC_Cab", "#436E8F", roughness=0.05, metallic=0.28, transmission=0.50, ior=1.52),
        "asphalt":   make_material("MAT_Asphalt_Airfield", "#23252B", roughness=0.86, metallic=0.0),
        "shoulder":  make_material("MAT_Asphalt_Shoulder", "#353840", roughness=0.88, metallic=0.0),
        "concrete":  make_material("MAT_Concrete_Apron", "#6C6E6B", roughness=0.82, metallic=0.0),
        "road":      make_material("MAT_Asphalt_Road", "#2D2F35", roughness=0.84, metallic=0.0),
        "sand":      make_material("MAT_Desert_Sand", "#B6986E", roughness=0.95, metallic=0.0),
        "sand_berm": make_material("MAT_Desert_Berm", "#A68860", roughness=0.95, metallic=0.0),
        "mark_white": make_material("MAT_Marking_White", "#EDEDED", roughness=0.65, metallic=0.0),
        "mark_yellow": make_material("MAT_Marking_Yellow", "#F2BE1A", roughness=0.58, metallic=0.0),
        "mark_red":  make_material("MAT_Marking_Red", "#BD2C2C", roughness=0.62, metallic=0.0),
        "water":     make_material("MAT_Pool_Oasis", "#145D78", roughness=0.04, metallic=0.14, transmission=0.40),
        "palm_trunk": make_material("MAT_Palm_Trunk", "#614630", roughness=0.90, metallic=0.0),
        "palm_leaf": make_material("MAT_Palm_Frond", "#31592E", roughness=0.68, metallic=0.0),
        "steel_light": make_material("MAT_Steel_Roof_Light", "#B8BDC6", roughness=0.40, metallic=0.55),
        "beacon":    make_material("MAT_Beacon_Gold", "#FFD86B", roughness=0.2, emission_strength=4.5, emission_hex="#FFD86B"),
    }

    # 3. Airport_Exterior — Desert Base & Perimeter Berms
    add_plane("EXT_Ground_Desert_Base", 5200, 3400, (0, 350, -0.08), cols["Airport_Exterior"], mats["sand"])
    # Outer visual horizon extension
    add_plane("EXT_Ground_Horizon", 14000, 14000, (0, 350, -0.18), cols["Airport_Exterior"], mats["sand_berm"])
    # Subtle perimeter security wall framing the airport boundary
    for name, sz, loc in [
        ("EXT_Perimeter_Fence_W", (3.0, 2900, 4.0), (-2350, 400, 2.0)),
        ("EXT_Perimeter_Fence_E", (3.0, 2900, 4.0), (2350, 400, 2.0)),
        ("EXT_Perimeter_Fence_N", (4700, 3.0, 4.0), (0, 1850, 2.0)),
    ]:
        add_box(name, sz, loc, cols["Airport_Exterior"], mats["limestone_dark"])

    # 4. Runways — Dual Parallel Code F (3,800 m × 60 m + 7.5 m shoulders + blast pads)
    for rwy_tag, ry in [("09L_27R", 930.0), ("09R_27L", 1350.0)]:
        # Shoulders (75 m total paved width)
        add_box(f"RWY_{rwy_tag}_Shoulders", (3920, 75, 0.08), (0, ry, 0.00), cols["Runways"], mats["shoulder"])
        # Main runway surface (60 m wide)
        add_box(f"RWY_{rwy_tag}_Surface", (3800, 60, 0.12), (0, ry, 0.02), cols["Runways"], mats["asphalt"])
        # Blast pads (60 m each end)
        for side, bx in [("W", -1930), ("E", 1930)]:
            add_box(f"RWY_{rwy_tag}_BlastPad_{side}", (60, 60, 0.10), (bx, ry, 0.01), cols["Runways"], mats["shoulder"])
        # Edge lines (white)
        for side, ey in [("S", ry - 28.5), ("N", ry + 28.5)]:
            add_box(f"RWY_{rwy_tag}_Edge_{side}", (3780, 1.0, 0.02), (0, ey, 0.09), cols["Runways"], mats["mark_white"])
        # Centerline dashes (white, clean single batched mesh per runway)
        bm = bmesh.new()
        for dx in range(-1760, 1780, 60):
            m = Matrix.Translation((dx, ry, 0.09)) @ Matrix.Diagonal((30.0, 1.1, 0.02, 1.0))
            bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        # Threshold piano keys (both ends)
        for end_x in (-1870, 1870):
            for offset_y in (-22, -16, -10, -4, 4, 10, 16, 22):
                m = Matrix.Translation((end_x, ry + offset_y, 0.09)) @ Matrix.Diagonal((36.0, 2.2, 0.02, 1.0))
                bmesh.ops.create_cube(bm, size=1.0, matrix=m)
            # Aiming points
            aim_x = end_x + (320 if end_x < 0 else -320)
            for oy in (-12, 12):
                m = Matrix.Translation((aim_x, ry + oy, 0.09)) @ Matrix.Diagonal((45.0, 7.5, 0.02, 1.0))
                bmesh.ops.create_cube(bm, size=1.0, matrix=m)
        mesh = bpy.data.meshes.new(f"RWY_{rwy_tag}_Markings")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(f"RWY_{rwy_tag}_Markings", mesh)
        obj.data.materials.append(mats["mark_white"])
        link_obj(obj, cols["Runways"])

    # 5. Taxiways — Parallel B & C (190 m Code F sep), Apron Taxilane A & Cross Connectors
    def add_taxiway_strip(name, width, length, x, y, horizontal=True):
        sx, sy = (length, width) if horizontal else (width, length)
        # Shoulders
        add_box(f"{name}_Shoulder", (sx + (0 if horizontal else 14), sy + (14 if horizontal else 0), 0.06),
                (x, y, -0.01), cols["Taxiways"], mats["shoulder"])
        # Core pavement
        add_box(name, (sx, sy, 0.09), (x, y, 0.01), cols["Taxiways"], mats["asphalt"])
        # Painted yellow centerline
        cx, cy = (length - 4, 0.7) if horizontal else (0.7, length - 4)
        add_box(f"{name}_CL", (cx, cy, 0.02), (x, y, 0.065), cols["Taxiways"], mats["mark_yellow"])

    add_taxiway_strip("TWY_A_Apron", 25, 2900, 0, 580, horizontal=True)
    add_taxiway_strip("TWY_B_Parallel_Inner", 25, 3920, 0, 740, horizontal=True)
    add_taxiway_strip("TWY_C_Parallel_Outer", 25, 3920, 0, 1160, horizontal=True)

    # Cross-field & runway entry connectors
    for idx, tx in enumerate([-1860, -1350, -760, -240, 240, 760, 1350, 1860]):
        add_taxiway_strip(f"TWY_Conn_B_to_09L_{idx}", 25, 190, tx, 835, horizontal=False)
        add_taxiway_strip(f"TWY_Conn_09L_to_C_{idx}", 25, 230, tx, 1045, horizontal=False)
        add_taxiway_strip(f"TWY_Conn_C_to_09R_{idx}", 25, 190, tx, 1255, horizontal=False)

    # Apron-to-Parallel B feeder connectors (between piers & flanks)
    for idx, tx in enumerate([-900, -450, -150, 150, 450, 900]):
        add_taxiway_strip(f"TWY_Feeder_A_to_B_{idx}", 25, 160, tx, 660, horizontal=False)

    # Cargo & MRO north apron lead-in taxilanes
    add_taxiway_strip("TWY_Cargo_Feeder", 25, 140, -900, 510, horizontal=False)
    add_taxiway_strip("TWY_Hangar_Feeder", 25, 140, 900, 510, horizontal=False)

    # 6. Aircraft_Apron — Central Terminal Apron, Cargo Apron, MRO Apron
    add_box("APRON_Passenger_Main", (1020, 560, 0.08), (0, 300, 0.00), cols["Aircraft_Apron"], mats["concrete"])
    add_box("APRON_Cargo_West", (520, 360, 0.08), (-900, 385, 0.00), cols["Aircraft_Apron"], mats["concrete"])
    add_box("APRON_MRO_East", (520, 370, 0.08), (900, 380, 0.00), cols["Aircraft_Apron"], mats["concrete"])

    # Apron service road ribbon along North edge
    add_box("APRON_Service_Road_N", (2360, 12, 0.03), (0, 535, 0.045), cols["Aircraft_Apron"], mats["road"])

    # 7. Main_Terminal — Monumental Saudi-Inspired Curved Roof + Glazed Spine
    # Plinth & Ground Arrivals Level (Z: 0..7 m)
    add_box("TERM_Plinth_Base", (446, 246, 1.0), (0, -100, 0.5), cols["Main_Terminal"], mats["limestone_dark"])
    add_box("TERM_Level_Arrivals_Core", (426, 224, 6.5), (0, -100, 4.25), cols["Main_Terminal"], mats["limestone"])
    # Glazed Departure Hall Curtain Wall (Z: 7..20 m)
    add_box("TERM_Departures_Glass_Hall", (432, 228, 13.0), (0, -100, 14.0), cols["Main_Terminal"], mats["glass"], bevel_width=1.2)
    # Recessed interior structural amethyst core band (visible through glass)
    add_box("TERM_Interior_Mezzanine_Slab", (390, 175, 1.4), (0, -100, 13.5), cols["Main_Terminal"], mats["limestone"])
    add_box("TERM_Interior_Feature_Band", (386, 165, 3.0), (0, -100, 9.0), cols["Main_Terminal"], mats["amethyst"])

    # Deep indigo architectural vertical mullions (Landside & Airside facades)
    bm_mul = bmesh.new()
    for mx in range(-210, 215, 15):
        for my in (-214.0, 14.0):
            m = Matrix.Translation((mx, my, 14.0)) @ Matrix.Diagonal((1.4, 2.2, 13.5, 1.0))
            bmesh.ops.create_cube(bm_mul, size=1.0, matrix=m)
    mesh_mul = bpy.data.meshes.new("TERM_Facade_Mullions")
    bm_mul.to_mesh(mesh_mul)
    bm_mul.free()
    obj_mul = bpy.data.objects.new("TERM_Facade_Mullions", mesh_mul)
    obj_mul.data.materials.append(mats["indigo"])
    link_obj(obj_mul, cols["Main_Terminal"])

    # Monumental double-curved undulating roof (#140A2E Midnight Indigo)
    add_arched_roof(
        "TERM_Roof_Vault_Main", width=480, depth=290, base_z=20.0,
        arch_height=8.5, wave_amp=2.6, thickness=2.4, seg_x=48, seg_y=28,
        location=(0, -105, 0), col=cols["Main_Terminal"], mat=mats["indigo"]
    )
    # Smooth continuous Champagne Gold structural ribs hugging the roof wave
    bm_rib = bmesh.new()
    for rx in range(-220, 225, 22):
        segs = 28
        hw_r = 0.72
        h_rib = 0.75
        ring_bl, ring_br, ring_tl, ring_tr = [], [], [], []
        tx = (rx + 240.0) / 480.0
        env_x = math.sin(tx * math.pi)
        rib_w = abs(math.sin(tx * 4.0 * math.pi)) * 2.6
        for i in range(segs + 1):
            ty = i / segs
            y = -250.0 + ty * 290.0
            env_y = math.sin(ty * math.pi)
            wave_y = math.cos(ty * 2.0 * math.pi) * 1.3
            z_base_r = 20.0 + env_y * 8.5 * (0.65 + 0.35 * env_x) + (rib_w + wave_y) * (0.3 + 0.7 * env_y)
            ring_bl.append(bm_rib.verts.new((rx - hw_r, y, z_base_r - 0.15)))
            ring_br.append(bm_rib.verts.new((rx + hw_r, y, z_base_r - 0.15)))
            ring_tl.append(bm_rib.verts.new((rx - hw_r, y, z_base_r + h_rib)))
            ring_tr.append(bm_rib.verts.new((rx + hw_r, y, z_base_r + h_rib)))
        for i in range(segs):
            bm_rib.faces.new((ring_tl[i], ring_tr[i], ring_tr[i + 1], ring_tl[i + 1]))
            bm_rib.faces.new((ring_bl[i], ring_tl[i], ring_tl[i + 1], ring_bl[i + 1]))
            bm_rib.faces.new((ring_tr[i], ring_br[i], ring_br[i + 1], ring_tr[i + 1]))
        bm_rib.faces.new((ring_bl[0], ring_br[0], ring_tr[0], ring_tl[0]))
        bm_rib.faces.new((ring_tl[segs], ring_tr[segs], ring_br[segs], ring_bl[segs]))
    bmesh.ops.recalc_face_normals(bm_rib, faces=bm_rib.faces)
    mesh_rib = bpy.data.meshes.new("TERM_Roof_Gold_Ribs")
    bm_rib.to_mesh(mesh_rib)
    bm_rib.free()
    for p in mesh_rib.polygons:
        p.use_smooth = True
    obj_rib = bpy.data.objects.new("TERM_Roof_Gold_Ribs", mesh_rib)
    obj_rib.data.materials.append(mats["gold"])
    link_obj(obj_rib, cols["Main_Terminal"])

    # Front Monumental Departure Drop-off Canopy & Flared Gold Columns (South)
    add_arched_roof(
        "TERM_Entry_Canopy", width=340, depth=68, base_z=12.5,
        arch_height=3.6, wave_amp=1.2, thickness=1.1, seg_x=32, seg_y=12,
        location=(0, -252, 0), col=cols["Main_Terminal"], mat=mats["indigo"]
    )
    add_box("TERM_Entry_Canopy_Gold_Edge", (342, 2.2, 1.4), (0, -286, 13.0), cols["Main_Terminal"], mats["gold"])
    for cx in range(-140, 145, 35):
        add_cylinder(f"TERM_Canopy_Column_{cx}", 0.9, 2.3, 12.6, 12, (cx, -272, 6.3), cols["Main_Terminal"], mats["gold"])

    # Royal Amethyst signature arch portal at center entrance
    add_box("TERM_Grand_Portal_Frame", (92, 14, 19.5), (0, -220, 9.75), cols["Main_Terminal"], mats["amethyst"], bevel_width=1.0)
    add_box("TERM_Grand_Portal_Recess", (78, 15, 16.0), (0, -220, 8.0), cols["Main_Terminal"], mats["glass"])
    add_box("TERM_Grand_Portal_Gold_Trim", (94, 15.2, 1.1), (0, -220, 19.5), cols["Main_Terminal"], mats["gold"])

    # Airside Glazed Spine Connector linking Main Terminal to Concourses A, B & C
    add_box("TERM_Spine_Base", (656, 62, 6.0), (0, 10, 3.0), cols["Main_Terminal"], mats["limestone"])
    add_box("TERM_Spine_Glass", (652, 58, 9.5), (0, 10, 10.75), cols["Main_Terminal"], mats["glass"])
    add_arched_roof(
        "TERM_Spine_Roof", width=676, depth=74, base_z=15.5,
        arch_height=3.2, wave_amp=0.9, thickness=1.4, seg_x=40, seg_y=10,
        location=(0, 10, 0), col=cols["Main_Terminal"], mat=mats["indigo"]
    )
    add_box("TERM_Spine_Gold_Trim_N", (676, 1.5, 0.9), (0, 47, 15.8), cols["Main_Terminal"], mats["gold"])

    # 8. Concourses A, B & C — 8 Gates Each (24 Total Contact Gates)
    # Centerlines: A = -300, B = 0, C = +300 | Length: 380 m | Width: 46 m
    concourses = [
        ("A", -300.0, cols["Concourse_A"]),
        ("B",    0.0, cols["Concourse_B"]),
        ("C",  300.0, cols["Concourse_C"]),
    ]

    bm_stand_lines = bmesh.new()
    bm_stand_safety = bmesh.new()

    for letter, cx, col in concourses:
        pier_y0 = 20.0
        pier_len = 380.0
        pier_w = 46.0

        # Ground apron operations level (Z: 0..6 m)
        add_rounded_pier(
            f"CONC_{letter}_Base_Level", pier_w - 2.0, pier_len - 1.0, 6.0, 0.0,
            (cx, pier_y0, 0.0), col, mats["limestone"]
        )
        # Main departure/gate glazed gallery (Z: 6..13.5 m)
        add_rounded_pier(
            f"CONC_{letter}_Glass_Gallery", pier_w, pier_len, 7.5, 6.0,
            (cx, pier_y0, 0.0), col, mats["glass"]
        )
        # Vaulted indigo roof with gold spine trim
        add_rounded_pier(
            f"CONC_{letter}_Roof_Shell", pier_w + 5.0, pier_len + 3.0, 2.2, 13.5,
            (cx, pier_y0, 0.0), col, mats["indigo"]
        )
        add_box(
            f"CONC_{letter}_Roof_Gold_Spine", (3.5, pier_len - 26, 0.8),
            (cx, pier_y0 + (pier_len - 26) / 2.0, 16.0), col, mats["gold"]
        )
        # Tip Lounge Feature Crown (Amethyst + Gold)
        add_cylinder(
            f"CONC_{letter}_Tip_Lounge_Core", 15.0, 17.5, 4.0, 20,
            (cx, pier_y0 + pier_len - 23.0, 15.5), col, mats["amethyst"]
        )
        add_cylinder(
            f"CONC_{letter}_Tip_Crown_Gold", 18.0, 18.0, 0.8, 20,
            (cx, pier_y0 + pier_len - 23.0, 17.5), col, mats["gold"]
        )

        # 8 Contact Gates per Concourse (4 West: 1-4, 4 East: 5-8) at 75 m pitch
        gate_y_positions = [95.0, 170.0, 245.0, 320.0]
        for side_idx, (side_sign, gate_nums) in enumerate([(-1, [1, 2, 3, 4]), (1, [5, 6, 7, 8])]):
            for gi, gy in enumerate(gate_y_positions):
                g_num = gate_nums[gi]
                # Gate vestibule node protruding from pier
                node_x = cx + side_sign * (pier_w / 2.0 + 4.5)
                add_box(
                    f"CONC_{letter}_Gate_{g_num:02d}_Node", (9.5, 16.0, 6.2),
                    (node_x, gy, 9.2), col, mats["amethyst"], bevel_width=0.4
                )
                # Passenger boarding bridge (jet bridge) arm
                bridge_x = cx + side_sign * (pier_w / 2.0 + 21.0)
                add_box(
                    f"CONC_{letter}_Gate_{g_num:02d}_Bridge", (24.0, 3.8, 3.4),
                    (bridge_x, gy + 5.0, 7.6), col, mats["steel_light"],
                    rotation=(0, 0, side_sign * math.radians(-14.0))
                )
                # Bridge support bogie column
                add_cylinder(
                    f"CONC_{letter}_Gate_{g_num:02d}_Leg", 0.7, 0.7, 6.2, 8,
                    (cx + side_sign * (pier_w / 2.0 + 30.0), gy + 7.2, 3.1), col, mats["indigo"]
                )
                # Apron stand centerline marking (yellow) & safety box (red)
                line_x = cx + side_sign * (pier_w / 2.0 + 50.0)
                m_line = Matrix.Translation((line_x, gy, 0.06)) @ Matrix.Diagonal((52.0, 0.6, 0.02, 1.0))
                bmesh.ops.create_cube(bm_stand_lines, size=1.0, matrix=m_line)
                # Stop bar
                bar_x = cx + side_sign * (pier_w / 2.0 + 38.0)
                m_bar = Matrix.Translation((bar_x, gy, 0.065)) @ Matrix.Diagonal((0.9, 10.0, 0.02, 1.0))
                bmesh.ops.create_cube(bm_stand_safety, size=1.0, matrix=m_bar)

    mesh_sl = bpy.data.meshes.new("APRON_Stand_LeadIn_Lines")
    bm_stand_lines.to_mesh(mesh_sl)
    bm_stand_lines.free()
    obj_sl = bpy.data.objects.new("APRON_Stand_LeadIn_Lines", mesh_sl)
    obj_sl.data.materials.append(mats["mark_yellow"])
    link_obj(obj_sl, cols["Aircraft_Apron"])

    mesh_ss = bpy.data.meshes.new("APRON_Stand_Stop_Bars")
    bm_stand_safety.to_mesh(mesh_ss)
    bm_stand_safety.free()
    obj_ss = bpy.data.objects.new("APRON_Stand_Stop_Bars", mesh_ss)
    obj_ss.data.materials.append(mats["mark_red"])
    link_obj(obj_ss, cols["Aircraft_Apron"])

    # 9. Control_Tower — Iconic 90 m Sculptural Najdi-Inspired ATC Tower (East of Concourse C)
    tx, ty = 500.0, 120.0
    # Technical base building & stepped plinth
    add_box("TOWER_Base_Plinth", (58, 52, 2.0), (tx, ty, 1.0), cols["Control_Tower"], mats["limestone_dark"])
    add_box("TOWER_Tech_Building", (48, 42, 10.0), (tx, ty, 7.0), cols["Control_Tower"], mats["limestone"], bevel_width=0.6)
    add_box("TOWER_Tech_Roof_Band", (50, 44, 1.4), (tx, ty, 12.2), cols["Control_Tower"], mats["indigo"])

    # Smooth lofted sculptural shaft (Z: 12..74 m) with graceful aerodynamic waist
    def tower_radius(t):
        # Smooth hyperboloid waist curving gently from 13.4 m base -> 7.6 m neck -> 11.4 m flare
        return 7.6 + 5.8 * ((1.0 - t) ** 2.0) * 1.0 + 3.8 * (t ** 2.3)

    shaft_rings = 24
    shaft_segs = 24
    bm_sh = bmesh.new()
    rings = []
    for iz in range(shaft_rings + 1):
        t = iz / shaft_rings
        z = 12.0 + t * 62.0
        r = tower_radius(t)
        twist = t * math.radians(18.0)  # subtle sculptural twist
        ring = []
        for iseg in range(shaft_segs):
            ang = (2.0 * math.pi * iseg) / shaft_segs + twist
            # Subtle 6-lobe architectural fluting
            r_flute = r + 0.35 * math.cos(6.0 * (ang - twist))
            ring.append(bm_sh.verts.new((tx + math.cos(ang) * r_flute, ty + math.sin(ang) * r_flute, z)))
        rings.append(ring)
    for iz in range(shaft_rings):
        for iseg in range(shaft_segs):
            jn = (iseg + 1) % shaft_segs
            bm_sh.faces.new((rings[iz][iseg], rings[iz][jn], rings[iz + 1][jn], rings[iz + 1][iseg]))
    bm_sh.faces.new(list(reversed(rings[0])))
    bm_sh.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm_sh, faces=bm_sh.faces)
    m_sh = bpy.data.meshes.new("TOWER_Shaft_Sculpted")
    bm_sh.to_mesh(m_sh)
    bm_sh.free()
    for p in m_sh.polygons:
        p.use_smooth = True
    o_sh = bpy.data.objects.new("TOWER_Shaft_Sculpted", m_sh)
    o_sh.data.materials.append(mats["indigo"])
    link_obj(o_sh, cols["Control_Tower"])

    # 6 smooth curved Champagne Gold ribs hugging the exact twisted shaft profile
    bm_gr = bmesh.new()
    for i in range(6):
        base_ang = i * (2.0 * math.pi / 6.0)
        rib_rings = []
        for iz in range(shaft_rings + 1):
            t = iz / shaft_rings
            z = 12.0 + t * 62.0
            r = tower_radius(t) + 0.35  # hugs outer ridge cleanly
            twist = t * math.radians(18.0)
            ang = base_ang + twist
            nx, ny = math.cos(ang), math.sin(ang)
            tanx, tany = -ny, nx
            cx_r, cy_r = tx + nx * r, ty + ny * r
            hw_g = 0.55
            dp_g = 1.05
            v0 = bm_gr.verts.new((cx_r - tanx * hw_g - nx * 0.4, cy_r - tany * hw_g - ny * 0.4, z))
            v1 = bm_gr.verts.new((cx_r + tanx * hw_g - nx * 0.4, cy_r + tany * hw_g - ny * 0.4, z))
            v2 = bm_gr.verts.new((cx_r + tanx * hw_g + nx * dp_g, cy_r + tany * hw_g + ny * dp_g, z))
            v3 = bm_gr.verts.new((cx_r - tanx * hw_g + nx * dp_g, cy_r - tany * hw_g + ny * dp_g, z))
            rib_rings.append((v0, v1, v2, v3))
        for iz in range(shaft_rings):
            a, b = rib_rings[iz], rib_rings[iz + 1]
            for s in range(4):
                sn = (s + 1) % 4
                bm_gr.faces.new((a[s], a[sn], b[sn], b[s]))
    bmesh.ops.recalc_face_normals(bm_gr, faces=bm_gr.faces)
    m_gr = bpy.data.meshes.new("TOWER_Gold_Ribs")
    bm_gr.to_mesh(m_gr)
    bm_gr.free()
    for p in m_gr.polygons:
        p.use_smooth = True
    o_gr = bpy.data.objects.new("TOWER_Gold_Ribs", m_gr)
    o_gr.data.materials.append(mats["gold"])
    link_obj(o_gr, cols["Control_Tower"])

    # Lower Ground Control Deck + Collar
    add_cylinder("TOWER_Collar_Gold", 11.4, 15.8, 3.0, 24, (tx, ty, 74.5), cols["Control_Tower"], mats["gold"])
    # Cantilevered 360° Sloped Glass Cab (Z: 76..84 m)
    add_cylinder("TOWER_Cab_Glass", 15.2, 18.2, 8.0, 24, (tx, ty, 80.0), cols["Control_Tower"], mats["glass_cab"])
    # Cab vertical indigo mullions
    bm_cm = bmesh.new()
    for mi in range(12):
        ang = mi * (2.0 * math.pi / 12.0)
        mx = tx + math.cos(ang) * 16.8
        my = ty + math.sin(ang) * 16.8
        mat_m = Matrix.Translation((mx, my, 80.0)) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Rotation(math.radians(20.5), 4, 'Y') @ Matrix.Diagonal((0.45, 0.55, 8.6, 1.0))
        bmesh.ops.create_cube(bm_cm, size=1.0, matrix=mat_m)
    m_cm = bpy.data.meshes.new("TOWER_Cab_Mullions")
    bm_cm.to_mesh(m_cm)
    bm_cm.free()
    o_cm = bpy.data.objects.new("TOWER_Cab_Mullions", m_cm)
    o_cm.data.materials.append(mats["indigo"])
    link_obj(o_cm, cols["Control_Tower"])

    # Upper Roof Cap & Beacon Spire (reaching 94 m)
    add_cylinder("TOWER_Cab_Roof", 19.2, 14.0, 2.6, 24, (tx, ty, 85.3), cols["Control_Tower"], mats["indigo"])
    add_cylinder("TOWER_Cab_Crown_Gold", 14.2, 10.5, 1.2, 24, (tx, ty, 87.2), cols["Control_Tower"], mats["gold"])
    add_cylinder("TOWER_Antenna_Spire", 0.9, 0.25, 6.0, 12, (tx, ty, 90.8), cols["Control_Tower"], mats["steel_light"])
    add_cylinder("TOWER_Beacon", 0.65, 0.65, 0.9, 12, (tx, ty, 94.0), cols["Control_Tower"], mats["beacon"])

    # 10. Cargo_Terminal — West Flank (-1120..-680, Y: +60..+260)
    add_box("CARGO_Main_Hall", (280, 110, 16.5), (-900, 155, 8.25), cols["Cargo_Terminal"], mats["steel_light"], bevel_width=0.5)
    add_box("CARGO_Roof_Fascia_Indigo", (284, 114, 2.6), (-900, 155, 17.2), cols["Cargo_Terminal"], mats["indigo"])
    add_box("CARGO_Roof_Gold_Band", (284.5, 114.5, 0.7), (-900, 155, 16.0), cols["Cargo_Terminal"], mats["gold"])
    # Cold Storage Annex (East end of cargo)
    add_box("CARGO_Cold_Storage_Annex", (92, 82, 14.0), (-700, 145, 7.0), cols["Cargo_Terminal"], mats["limestone"])
    add_box("CARGO_Annex_Header", (94, 84, 1.8), (-700, 145, 14.4), cols["Cargo_Terminal"], mats["indigo"])
    # Airside Freight Canopy (North facing cargo apron)
    add_box("CARGO_Airside_Canopy", (250, 18, 1.2), (-900, 219, 11.0), cols["Cargo_Terminal"], mats["indigo"])
    # Landside Truck Docks (South side)
    for dx in range(-1010, -780, 28):
        add_box(f"CARGO_Truck_Dock_{dx}", (10, 8, 5.2), (dx, 96, 2.6), cols["Cargo_Terminal"], mats["indigo"])
    # 4 Freighter Stand lead-in lines on cargo apron
    for sx in (-1040, -945, -850, -755):
        add_box(f"CARGO_Stand_Line_{sx}", (0.7, 72, 0.02), (sx, 355, 0.06), cols["Aircraft_Apron"], mats["mark_yellow"])

    # 11. Hangars — East Flank (MRO Complex, X: +680..+1120)
    hangar_specs = [
        ("HGR_WideBody_01", 95, 85, 28, 760, 155),
        ("HGR_WideBody_02", 95, 85, 28, 885, 155),
        ("HGR_Medium_03",   75, 65, 22, 1000, 145),
    ]
    for h_name, hw, hd, hh, hx, hy in hangar_specs:
        add_box(f"{h_name}_Body", (hw, hd, hh * 0.78), (hx, hy, hh * 0.39), cols["Hangars"], mats["steel_light"])
        # Vaulted arched hangar roof
        add_arched_roof(
            f"{h_name}_Roof", width=hw + 4, depth=hd + 4, base_z=hh * 0.76,
            arch_height=hh * 0.24, wave_amp=0.4, thickness=1.4, seg_x=16, seg_y=10,
            location=(hx, hy, 0), col=cols["Hangars"], mat=mats["indigo"], taper_ends=False
        )
        # Massive sliding hangar doors facing North (apron)
        add_box(f"{h_name}_Doors", (hw - 8, 1.8, hh * 0.68), (hx, hy + hd / 2.0 + 0.5, hh * 0.34),
                cols["Hangars"], mats["indigo"])
        add_box(f"{h_name}_Gold_Header", (hw + 2, 2.6, 1.5), (hx, hy + hd / 2.0 + 0.8, hh * 0.72),
                cols["Hangars"], mats["gold"])
    # MRO Workshop Annex behind hangars
    add_box("HGR_MRO_Workshop", (300, 32, 12.0), (880, 92, 6.0), cols["Hangars"], mats["limestone"])

    # 12. Roads & Parking Garages (Landside South)
    # Approach Highway (dual carriageway heading South)
    add_box("ROAD_Highway_Westbound", (26, 480, 0.14), (-26, -770, 0.04), cols["Roads"], mats["road"])
    add_box("ROAD_Highway_Eastbound", (26, 480, 0.14), (26, -770, 0.04), cols["Roads"], mats["road"])
    # Cross ring connector road linking Cargo, Terminal, and Hangars
    add_box("ROAD_Landside_Loop", (2150, 24, 0.12), (0, -595, 0.03), cols["Roads"], mats["road"])
    add_box("ROAD_Cargo_Access", (22, 710, 0.12), (-900, -240, 0.03), cols["Roads"], mats["road"])
    add_box("ROAD_Hangar_Access", (22, 710, 0.12), (880, -240, 0.03), cols["Roads"], mats["road"])
    # Ground Arrivals Curb Road (Z = 0 m)
    add_box("ROAD_Arrivals_Curb", (560, 28, 0.14), (0, -246, 0.04), cols["Roads"], mats["road"])
    # Elevated Departures Viaduct (Z = +7 m) + Side Ramps
    add_box("ROAD_Departures_Viaduct", (480, 22, 1.2), (0, -244, 6.8), cols["Roads"], mats["concrete"])
    add_box("ROAD_Departures_Deck", (480, 20, 0.15), (0, -244, 7.45), cols["Roads"], mats["road"])
    add_box("ROAD_Viaduct_Parapet_S", (480, 0.8, 1.2), (0, -254.5, 8.0), cols["Roads"], mats["gold_soft"])
    for px in range(-210, 220, 42):
        add_cylinder(f"ROAD_Viaduct_Pier_{px}", 1.4, 1.6, 6.5, 10, (px, -244, 3.25), cols["Roads"], mats["limestone_dark"])
    # Angled approach ramps West & East
    for side, rx in [("W", -310), ("E", 310)]:
        add_box(f"ROAD_Viaduct_Ramp_{side}", (150, 16, 1.0), (rx, -244, 3.5), cols["Roads"], mats["concrete"],
                rotation=(0, math.radians(-2.7 if side == "W" else 2.7), 0))

    # Multi-level Parking Garages (West & East flanking oasis plaza)
    for tag, gx in [("West", -290.0), ("East", 290.0)]:
        add_box(f"PARK_Garage_{tag}_Core", (180, 110, 21.0), (gx, -475, 10.5), cols["Roads"], mats["limestone"])
        for lvl_z in (4.5, 8.8, 13.1, 17.4, 21.2):
            add_box(f"PARK_Garage_{tag}_Louver_{int(lvl_z)}", (184, 114, 1.2), (gx, -475, lvl_z),
                    cols["Roads"], mats["indigo"] if lvl_z < 20 else mats["gold"])

    # 13. Landscaping — Ceremonial Forecourt Oasis Plaza, Pools & Instanced Date Palms
    add_box("LAND_Forecourt_Plaza", (340, 175, 0.25), (0, -372, 0.12), cols["Landscaping"], mats["limestone"])
    # Twin reflecting pools
    for side, px in [("W", -62), ("E", 62)]:
        add_box(f"LAND_Pool_Rim_{side}", (76, 108, 0.55), (px, -378, 0.4), cols["Landscaping"], mats["limestone_dark"])
        add_box(f"LAND_Pool_Water_{side}", (70, 102, 0.35), (px, -378, 0.55), cols["Landscaping"], mats["water"])
    # Central ceremonial promenade carpet leading to Grand Portal
    add_box("LAND_Ceremonial_Walkway", (28, 170, 0.32), (0, -372, 0.18), cols["Landscaping"], mats["indigo"])
    add_box("LAND_Ceremonial_Gold_Strip", (2.2, 168, 0.36), (0, -372, 0.19), cols["Landscaping"], mats["gold"])

    # Build reusable Date Palm prototype in _LIBRARY (instanced cleanly!)
    bm_palm_t = bmesh.new()
    bmesh.ops.create_cone(bm_palm_t, cap_ends=True, segments=8, radius1=0.65, radius2=0.38, depth=9.5,
                          matrix=Matrix.Translation((0, 0, 4.75)))
    m_trunk = bpy.data.meshes.new("LIB_Palm_Trunk")
    bm_palm_t.to_mesh(m_trunk)
    bm_palm_t.free()
    m_trunk.materials.append(mats["palm_trunk"])

    bm_palm_f = bmesh.new()
    for i in range(9):
        ang = i * (2.0 * math.pi / 9.0)
        mat_f = (
            Matrix.Translation((0, 0, 9.4))
            @ Matrix.Rotation(ang, 4, 'Z')
            @ Matrix.Rotation(math.radians(52.0), 4, 'Y')
            @ Matrix.Translation((0, 0, 2.3))
            @ Matrix.Diagonal((0.35, 1.0, 4.6, 1.0))
        )
        bmesh.ops.create_cube(bm_palm_f, size=1.0, matrix=mat_f)
    m_frond = bpy.data.meshes.new("LIB_Palm_Fronds")
    bm_palm_f.to_mesh(m_frond)
    bm_palm_f.free()
    m_frond.materials.append(mats["palm_leaf"])

    # Hide prototypes in _LIBRARY
    proto_t = bpy.data.objects.new("PROTO_Palm_Trunk", m_trunk)
    proto_f = bpy.data.objects.new("PROTO_Palm_Fronds", m_frond)
    link_obj(proto_t, cols["_LIBRARY"])
    link_obj(proto_f, cols["_LIBRARY"])
    cols["_LIBRARY"].hide_render = True
    cols["_LIBRARY"].hide_viewport = True

    palm_coords = []
    # Along central promenade & pools
    for py in range(-450, -305, 22):
        for px in (-22, 22, -112, 112):
            palm_coords.append((px, py, 0.25))
    # Lining main approach highway
    for py in range(-920, -560, 38):
        for px in (-48, 0, 48):
            palm_coords.append((px, py, 0.0))

    for i, (px, py, pz) in enumerate(palm_coords):
        rot_z = (i * 1.13) % (2.0 * math.pi)
        sc = 0.85 + (i % 5) * 0.08
        ot = bpy.data.objects.new(f"LAND_Palm_Trunk_{i:02d}", m_trunk)
        of = bpy.data.objects.new(f"LAND_Palm_Fronds_{i:02d}", m_frond)
        for o in (ot, of):
            o.location = (px, py, pz)
            o.rotation_euler = (0, 0, rot_z)
            o.scale = (sc, sc, sc)
            link_obj(o, cols["Landscaping"])

    # 14. Signage — Monumental Gateway Brand Pylon & Concourse Gate Header Markers
    add_box("SIGN_Approach_Pylon_Body", (4.5, 16.0, 26.0), (0, -530, 13.0), cols["Signage"], mats["indigo"], bevel_width=0.4)
    add_box("SIGN_Approach_Pylon_Gold_Edge", (4.8, 1.4, 26.4), (0, -538, 13.2), cols["Signage"], mats["gold"])
    add_box("SIGN_Approach_Pylon_Crest", (5.0, 10.0, 4.0), (0, -530, 22.0), cols["Signage"], mats["gold"])

    # 15. Lighting & Reference Cameras
    setup_world_and_render(scene)

    cameras = {
        "CAM_TopDown_Masterplan": make_camera(
            "CAM_TopDown_Masterplan", (0, 320, 2800), (0, 320, 0),
            cols["Lighting"], ortho_scale=4300.0
        ),
        "CAM_Aerial_Overview": make_camera(
            "CAM_Aerial_Overview", (-1280, -860, 560), (60, 340, 10),
            cols["Lighting"], lens=30.0
        ),
        "CAM_Terminal_Hero": make_camera(
            "CAM_Terminal_Hero", (-250, -500, 42), (0, -135, 16),
            cols["Lighting"], lens=30.0
        ),
        "CAM_Apron_Concourse": make_camera(
            "CAM_Apron_Concourse", (195, 560, 52), (120, 150, 18),
            cols["Lighting"], lens=28.0
        ),
        "CAM_Tower_Close": make_camera(
            "CAM_Tower_Close", (655, -25, 40), (500, 120, 52),
            cols["Lighting"], lens=35.0
        ),
    }
    scene.camera = cameras["CAM_Aerial_Overview"]

    # 16. Save Master Blender File
    blend_path = os.path.join(BLEND_DIR, "riyadh_air_airport_phase1.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"[SAVED] {blend_path}")

    # 17. Export iPad/Web Friendly 3D Formats (.glb + compact .stl)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in bpy.data.objects:
        if obj.type == 'MESH' and obj.name not in ("EXT_Ground_Horizon",):
            in_lib = any(c.name == "_LIBRARY" for c in obj.users_collection)
            if not in_lib:
                obj.select_set(True)

    glb_path = os.path.join(EXPORT_DIR, "riyadh_air_airport_phase1.glb")
    try:
        bpy.ops.export_scene.gltf(
            filepath=glb_path,
            export_format='GLB',
            use_selection=True,
            export_materials='EXPORT',
            export_yup=True,
            export_apply=True,
        )
        print(f"[EXPORTED] {glb_path}")
    except Exception as e:
        print(f"[WARN] GLB export failed: {e}")

    # Export clean STL (GitHub natively renders interactive 3D STL previews!)
    stl_path = os.path.join(EXPORT_DIR, "riyadh_air_airport_phase1.stl")
    try:
        bpy.ops.object.select_all(action='DESELECT')
        for obj in bpy.data.objects:
            if obj.type == 'MESH' and not any(c.name == "_LIBRARY" for c in obj.users_collection):
                if obj.name not in ("EXT_Ground_Horizon", "EXT_Ground_Desert_Base"):
                    obj.select_set(True)
        import addon_utils
        addon_utils.enable("io_mesh_stl", default_set=False, persistent=False)
        bpy.ops.export_mesh.stl(filepath=stl_path, use_selection=True)
        print(f"[EXPORTED] {stl_path}")
    except Exception as e:
        print(f"[WARN] STL export failed: {e}")

    # 18. Render Inspection Screenshots
    render_jobs = [
        ("phase1_topdown.png",        cameras["CAM_TopDown_Masterplan"], 1280, 900, 24),
        ("phase1_aerial_overview.png", cameras["CAM_Aerial_Overview"],   1280, 720, 40),
        ("phase1_terminal_hero.png",  cameras["CAM_Terminal_Hero"],      1280, 720, 40),
        ("phase1_apron_concourse.png", cameras["CAM_Apron_Concourse"],   1280, 720, 40),
        ("phase1_control_tower.png",  cameras["CAM_Tower_Close"],        1280, 720, 36),
    ]
    for filename, cam, rx, ry, samples in render_jobs:
        scene.camera = cam
        scene.render.resolution_x = rx
        scene.render.resolution_y = ry
        scene.cycles.samples = samples
        out_path = os.path.join(RENDER_DIR, filename)
        scene.render.filepath = out_path
        print(f"[RENDERING] {out_path} ({rx}x{ry} @ {samples} spp)...")
        bpy.ops.render.render(write_still=True)

    # Restore default camera and re-save clean .blend
    scene.camera = cameras["CAM_Aerial_Overview"]
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)

    # Print quick geometry audit
    mesh_objs = [o for o in bpy.data.objects if o.type == 'MESH' and not any(c.name == "_LIBRARY" for c in o.users_collection)]
    total_polys = sum(len(o.data.polygons) for o in mesh_objs)
    print(f"[AUDIT] Mesh objects: {len(mesh_objs)} | Total polygons: {total_polys:,}")
    print("[DONE] Phase 1 masterplan complete.")


if __name__ == "__main__":
    build_airport()
