"""
build_bench_store.py
====================
BENCH/ - Multichannel 3D Store Layout (Retail Management - Module 3, Part 2)

Builds a complete 12 m x 10 m (120 m2) BENCH/-inspired multichannel store in
Blender 3.6 LTS using only the Python API (bpy + bmesh), then:
  * saves   output/bench_multichannel_store.blend
  * exports output/bench_multichannel_store.glb
  * renders output/render_isometric.png, render_topview.png, render_closeup.png
  * writes  output/zone_coords.json   (2D pixel positions used by add_annotations.py)

Run (headless):
    blender --background --python build_bench_store.py
Optional args after "--":
    --engine CYCLES     force Cycles CPU instead of EEVEE
    --preview           fast low-res renders for layout checks
    --no-render         only build + save .blend/.glb

Coordinate system (metres):
    X = store width  0 .. 12   (left -> right when standing at the entrance)
    Y = store depth  0 .. 10   (facade/entrance at Y=0, back wall at Y=10)
    Z = height       0 .. 3.2

Written for Blender 3.6 syntax (Principled BSDF inputs "Specular",
"Emission", "Emission Strength", "Transmission"; mesh.use_auto_smooth; EEVEE legacy).
"""

import bpy
import bmesh
import json
import math
import os
import random
import sys
import time
from mathutils import Vector, Matrix, Euler
from bpy_extras.object_utils import world_to_camera_view

# --------------------------------------------------------------------------------------
# 0. CONFIG
# --------------------------------------------------------------------------------------
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(PROJECT_DIR, "output")
os.makedirs(OUT_DIR, exist_ok=True)

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FORCE_CYCLES = "--engine" in ARGV and "CYCLES" in [a.upper() for a in ARGV]
PREVIEW = "--preview" in ARGV
NO_RENDER = "--no-render" in ARGV

STORE_W, STORE_D = 12.0, 10.0          # 120 m2
WALL_H = 3.2                            # full wall height (back + right walls)
CUT_H = 1.2                             # cut-away height (front-left corner walls)
PARTITION_Y = 7.6                       # sales floor / stockroom partition
PARTITION_H = 2.4
SPINE_X = 9.8                           # start of the right "service spine"

FONT_BOLD = r"C:\Windows\Fonts\arialbd.ttf"
FONT_REG = r"C:\Windows\Fonts\arial.ttf"

random.seed(7)


def log(msg):
    print(f"[BENCH] {msg}", flush=True)


# --------------------------------------------------------------------------------------
# 1. SCENE RESET + COLLECTIONS
# --------------------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.curves,
                  bpy.data.lights, bpy.data.cameras, bpy.data.images):
        for item in list(block):
            block.remove(item)


COLL = {}
COLLECTION_NAMES = [
    "00_Architecture",
    "01_Entrance_Promo",
    "02_Merchandise",
    "03_POS_Cashier",
    "04_Click_And_Collect",
    "05_Digital_Kiosk",
    "06_Returns_Service",
    "07_Stockroom_Fulfillment",
    "08_Customer_Path",
    "09_Callouts_Iso",
    "09_Callouts_Top",
    "10_Lighting",
    "11_Cameras",
]


def make_collections():
    root = bpy.context.scene.collection
    for name in COLLECTION_NAMES:
        c = bpy.data.collections.new(name)
        root.children.link(c)
        COLL[name] = c


def link(obj, coll):
    for c in obj.users_collection:
        c.objects.unlink(obj)
    COLL[coll].objects.link(obj)
    return obj


# --------------------------------------------------------------------------------------
# 2. MATERIALS (PBR, Blender 3.6 Principled BSDF)
# --------------------------------------------------------------------------------------
MATS = {}


def _principled(mat):
    return mat.node_tree.nodes.get("Principled BSDF")


def mat_basic(name, color, rough=0.5, metal=0.0, spec=0.5, emit=None, emit_str=0.0, alpha=1.0):
    """Simple PBR material. color = (r, g, b) linear 0..1."""
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = _principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Specular"].default_value = spec
    if emit is not None:
        p.inputs["Emission"].default_value = (*emit, 1.0)
        p.inputs["Emission Strength"].default_value = emit_str
    if alpha < 1.0:
        p.inputs["Alpha"].default_value = alpha
        m.blend_method = 'BLEND'
        m.shadow_method = 'NONE'
        m.show_transparent_back = False
        m.use_backface_culling = False
    m.diffuse_color = (*color, alpha)  # viewport solid colour
    MATS[name] = m
    return m


def hex2lin(h):
    """'#RRGGBB' (sRGB) -> linear tuple."""
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def mat_wood():
    """Warm oak planks: Wave texture + noise, object-space coords."""
    m = bpy.data.materials.new("M_Floor_Wood_Oak")
    m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    p = _principled(m)
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 6.0, 1.0)
    brick = n.new("ShaderNodeTexBrick")       # planks layout
    brick.inputs["Scale"].default_value = 1.2
    brick.inputs["Mortar Size"].default_value = 0.004
    brick.inputs["Brick Width"].default_value = 1.6
    brick.inputs["Row Height"].default_value = 0.18
    brick.offset = 0.37
    brick.inputs["Color1"].default_value = (*hex2lin("#B9824F"), 1)
    brick.inputs["Color2"].default_value = (*hex2lin("#A36B3C"), 1)
    brick.inputs["Mortar"].default_value = (*hex2lin("#5C3B20"), 1)
    wave = n.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 3.0
    wave.inputs["Distortion"].default_value = 6.0
    wave.inputs["Detail"].default_value = 4.0
    mix = n.new("ShaderNodeMixRGB")
    mix.blend_type = 'MULTIPLY'
    mix.inputs["Fac"].default_value = 0.25
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], brick.inputs["Vector"])
    l.new(tc.outputs["Object"], wave.inputs["Vector"])
    l.new(brick.outputs["Color"], mix.inputs["Color1"])
    l.new(wave.outputs["Color"], mix.inputs["Color2"])
    l.new(mix.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.38
    m.diffuse_color = (*hex2lin("#B07A48"), 1)
    MATS["wood"] = m
    return m


def mat_terrazzo():
    """Light terrazzo: real Voronoi stone chips over warm off-white base."""
    m = bpy.data.materials.new("M_Floor_Terrazzo")
    m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    p = _principled(m)
    tc = n.new("ShaderNodeTexCoord")
    vor = n.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 34.0
    vor.inputs["Randomness"].default_value = 1.0
    # Distance ramp separates discrete chips (<0.26) from warm terrazzo base
    ramp_mask = n.new("ShaderNodeValToRGB")
    ramp_mask.color_ramp.elements[0].position = 0.22
    ramp_mask.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp_mask.color_ramp.elements[1].position = 0.26
    ramp_mask.color_ramp.elements[1].color = (1, 1, 1, 1)
    # Color ramp turns Voronoi cell Color into natural aggregate chip shades
    ramp_chips = n.new("ShaderNodeValToRGB")
    ramp_chips.color_ramp.elements[0].position = 0.15
    ramp_chips.color_ramp.elements[0].color = (*hex2lin("#5B5751"), 1)
    e1 = ramp_chips.color_ramp.elements.new(0.48)
    e1.color = (*hex2lin("#9E988F"), 1)
    e2 = ramp_chips.color_ramp.elements.new(0.75)
    e2.color = (*hex2lin("#B8584C"), 1)
    ramp_chips.color_ramp.elements[3].position = 0.92
    ramp_chips.color_ramp.elements[3].color = (*hex2lin("#C9B9A6"), 1)
    mix = n.new("ShaderNodeMixRGB")
    mix.blend_type = 'MIX'
    mix.inputs["Color2"].default_value = (*hex2lin("#D6D0C6"), 1)
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    l.new(vor.outputs["Distance"], ramp_mask.inputs["Fac"])
    l.new(vor.outputs["Color"], ramp_chips.inputs["Fac"])
    l.new(ramp_mask.outputs["Color"], mix.inputs["Fac"])
    l.new(ramp_chips.outputs["Color"], mix.inputs["Color1"])
    l.new(mix.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.22
    p.inputs["Specular"].default_value = 0.6
    m.diffuse_color = (*hex2lin("#E2DED7"), 1)
    MATS["terrazzo"] = m
    return m


def mat_red_tile():
    """Glossy red vertical subway tiles (back accent wall, as in the BENCH/ reference)."""
    m = bpy.data.materials.new("M_Wall_RedTile")
    m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    p = _principled(m)
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (math.radians(90), 0, 0)   # map X-Z plane
    brick = n.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Brick Width"].default_value = 0.075
    brick.inputs["Row Height"].default_value = 0.30
    brick.inputs["Mortar Size"].default_value = 0.004
    brick.offset = 0.5
    brick.inputs["Color1"].default_value = (*hex2lin("#B3122B"), 1)
    brick.inputs["Color2"].default_value = (*hex2lin("#C41A33"), 1)
    brick.inputs["Mortar"].default_value = (*hex2lin("#7A0A1A"), 1)
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], brick.inputs["Vector"])
    l.new(brick.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.18
    p.inputs["Specular"].default_value = 0.7
    m.diffuse_color = (*hex2lin("#B3122B"), 1)
    MATS["redtile"] = m
    return m


def mat_image(name, img, emit_str=1.5):
    """Emissive screen / printed graphic using a generated image."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = _principled(m)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = 'Closest' if "QR" in name else 'Linear'
    nt.nodes.active = tex
    nt.links.new(tex.outputs["Color"], p.inputs["Base Color"])
    if emit_str > 0:
        nt.links.new(tex.outputs["Color"], p.inputs["Emission"])
        p.inputs["Emission Strength"].default_value = emit_str
    p.inputs["Roughness"].default_value = 0.25
    m.diffuse_color = (0.2, 0.2, 0.25, 1)
    MATS[name] = m
    return m


def build_materials():
    C = {}
    C["white"] = mat_basic("M_White_Matte", hex2lin("#F2F2F0"), rough=0.45)
    C["offwhite"] = mat_basic("M_Wall_OffWhite", hex2lin("#E8E4DE"), rough=0.8)
    C["wall_grey"] = mat_basic("M_Wall_Grey", hex2lin("#C9C7C3"), rough=0.85)
    C["cutcap"] = mat_basic("M_Cut_Section_Cap", hex2lin("#2B2B2B"), rough=0.9)
    C["bench_red"] = mat_basic("M_BENCH_Red_Gloss", hex2lin("#C8102E"), rough=0.22, spec=0.6)
    C["red_dark"] = mat_basic("M_Red_Dark", hex2lin("#8E0C20"), rough=0.4)
    C["black_metal"] = mat_basic("M_Black_Metal_Industrial", hex2lin("#1A1A1A"), rough=0.35, metal=0.85)
    C["chrome"] = mat_basic("M_Chrome", hex2lin("#D8D8D8"), rough=0.12, metal=1.0)
    C["galv"] = mat_basic("M_Galvanized_Steel", hex2lin("#9DA3A8"), rough=0.4, metal=0.9)
    C["glass"] = mat_basic("M_Glass_Vitrine", hex2lin("#CFE8EE"), rough=0.03, spec=0.9, alpha=0.12)
    C["acrylic"] = mat_basic("M_Acrylic_Sensor", hex2lin("#E6F2F5"), rough=0.05, alpha=0.45)
    C["concrete"] = mat_basic("M_Floor_Concrete_Polished", hex2lin("#A9A7A2"), rough=0.35)
    C["spine_tile"] = mat_basic("M_Floor_ServiceTile", hex2lin("#D6D3CE"), rough=0.3)
    C["cyan_neon"] = mat_basic("M_Neon_Cyan_BENCH", hex2lin("#5FF3FF"), rough=0.3,
                               emit=hex2lin("#47E9FF"), emit_str=9.0)
    C["white_neon"] = mat_basic("M_Neon_White", (1, 1, 1), emit=(1, 1, 1), emit_str=6.0)
    C["pink_neon"] = mat_basic("M_Neon_Pink", hex2lin("#FF4FA3"), emit=hex2lin("#FF4FA3"), emit_str=8.0)
    C["teal"] = mat_basic("M_ClickCollect_Teal", hex2lin("#00A6A6"), rough=0.3)
    C["teal_floor"] = mat_basic("M_ClickCollect_FloorGraphic", hex2lin("#36C5C5"), rough=0.4)
    C["navy"] = mat_basic("M_Returns_Navy", hex2lin("#1F2A44"), rough=0.35)
    C["kraft"] = mat_basic("M_Parcel_Kraft", hex2lin("#C49A6C"), rough=0.85)
    C["label"] = mat_basic("M_Parcel_Label", hex2lin("#FAFAFA"), rough=0.6)
    C["path"] = mat_basic("M_Customer_Path_Yellow", hex2lin("#F5A800"), rough=0.45,
                          emit=hex2lin("#E09600"), emit_str=0.25)
    C["staff_path"] = mat_basic("M_Staff_Fulfillment_Path_Cyan", hex2lin("#009FE3"), rough=0.45,
                                emit=hex2lin("#0088CC"), emit_str=0.25)
    C["callout"] = mat_basic("M_Callout_Disc_Red", hex2lin("#D90B28"), rough=0.35,
                             emit=hex2lin("#B80820"), emit_str=0.15)
    C["callout_ring"] = mat_basic("M_Callout_Ring_White", (0.96, 0.96, 0.96), rough=0.35, emit=(1, 1, 1), emit_str=0.2)
    C["callout_txt"] = mat_basic("M_Callout_Number", (1, 1, 1), emit=(1, 1, 1), emit_str=1.2)
    C["screen_off"] = mat_basic("M_Screen_Black", hex2lin("#0B0B0E"), rough=0.1, spec=0.8)
    C["plant"] = mat_basic("M_Plant_Leaves", hex2lin("#3E7D3A"), rough=0.7)
    C["pot"] = mat_basic("M_Planter_Black", hex2lin("#222222"), rough=0.6)
    C["mannequin"] = mat_basic("M_Mannequin_White", hex2lin("#EDEDED"), rough=0.35)
    C["tote_cyan"] = mat_basic("M_Tote_Online_Cyan", hex2lin("#1BA7C9"), rough=0.5)
    C["tote_red"] = mat_basic("M_Tote_Store_Red", hex2lin("#C8102E"), rough=0.5)
    C["rubber"] = mat_basic("M_Rubber_Dark", hex2lin("#303030"), rough=0.9)
    C["text_black"] = mat_basic("M_Text_Black", hex2lin("#111111"), rough=0.5)
    C["text_white"] = mat_basic("M_Text_White", (0.95, 0.95, 0.95), rough=0.5, emit=(1, 1, 1), emit_str=0.6)
    C["wood"] = mat_wood()
    C["terrazzo"] = mat_terrazzo()
    C["redtile"] = mat_red_tile()
    # Garment palette (inspired by the colourful folded stacks in the reference photo)
    palette = ["#2F6F6A", "#7FB8A4", "#E9A7A0", "#F2C9B3", "#3B4F7A", "#8DA9D4",
               "#E8E2D0", "#C94D4D", "#4E7D4F", "#D9B44A", "#2B2B2B", "#F5F5F5",
               "#E86F8E", "#9A7FB8", "#6FA8DC", "#B8C99A"]
    C["garments"] = [mat_basic(f"M_Garment_{i:02d}", hex2lin(h), rough=0.9, spec=0.2)
                     for i, h in enumerate(palette)]
    return C


# --------------------------------------------------------------------------------------
# 3. GENERATED IMAGES (QR code, kiosk UI, POS UI, promo screens) - packed into the .blend
# --------------------------------------------------------------------------------------
def make_image(name, w, h, painter):
    import numpy as np
    img = bpy.data.images.new(name, w, h, alpha=False)
    px = np.ones((h, w, 4), dtype=np.float32)
    painter(px, np)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def paint_qr(px, np):
    """25x25 module pseudo-QR (finder patterns + random modules). Row 0 = bottom in Blender."""
    h, w = px.shape[:2]
    n = 25
    rnd = np.random.RandomState(3)
    grid = rnd.rand(n, n) > 0.52

    def finder(r, c):
        grid[r:r + 7, c:c + 7] = True
        grid[r + 1:r + 6, c + 1:c + 6] = False
        grid[r + 2:r + 5, c + 2:c + 5] = True
    finder(0, 0); finder(0, n - 7); finder(n - 7, 0)
    grid[7, :8] = grid[:8, 7] = False
    grid[7, n - 8:] = grid[:8, n - 8] = False
    grid[n - 8, :8] = grid[n - 8:, 7] = False
    quiet = 2
    tot = n + 2 * quiet
    for y in range(h):
        for x in range(w):
            gy = int(y / h * tot) - quiet
            gx = int(x / w * tot) - quiet
            on = 0 <= gy < n and 0 <= gx < n and grid[n - 1 - gy, gx]
            px[y, x, :3] = 0.02 if on else 1.0


def paint_kiosk(px, np):
    """Portrait kiosk UI: red header, product grid, cyan 'order out-of-stock' bar, QR."""
    h, w = px.shape[:2]
    px[:, :, :3] = np.array(hex2lin("#F4F4F4"))
    px[int(h * 0.88):, :, :3] = np.array(hex2lin("#C8102E"))            # header
    px[int(h * 0.90):int(h * 0.96), int(w * 0.08):int(w * 0.55), :3] = 1.0  # logo block
    cols = [hex2lin(c) for c in ["#7FB8A4", "#E9A7A0", "#3B4F7A", "#D9B44A", "#8DA9D4", "#E86F8E"]]
    k = 0
    for r in range(3):
        for c in range(2):
            x0 = int(w * (0.07 + c * 0.45)); x1 = x0 + int(w * 0.40)
            y1 = int(h * (0.84 - r * 0.20)); y0 = y1 - int(h * 0.17)
            px[y0:y1, x0:x1, :3] = np.array(cols[k % len(cols)]); k += 1
            px[y0:y0 + int(h * 0.03), x0:x1, :3] = 1.0
    px[int(h * 0.17):int(h * 0.23), int(w * 0.07):int(w * 0.93), :3] = np.array(hex2lin("#00A6A6"))
    # mini QR block bottom-right
    q0x, q0y, qs = int(w * 0.62), int(h * 0.02), int(w * 0.30)
    rnd = np.random.RandomState(5)
    cell = max(1, qs // 12)
    for i in range(12):
        for j in range(12):
            if rnd.rand() > 0.5 or (i < 3 and j < 3) or (i < 3 and j > 8) or (i > 8 and j < 3):
                px[q0y + i * cell:q0y + (i + 1) * cell, q0x + j * cell:q0x + (j + 1) * cell, :3] = 0.02
    px[int(h * 0.04):int(h * 0.12), int(w * 0.07):int(w * 0.55), :3] = np.array(hex2lin("#1F2A44"))


def paint_pos(px, np):
    """Landscape POS / service monitor UI."""
    h, w = px.shape[:2]
    px[:, :, :3] = np.array(hex2lin("#EEF1F5"))
    px[int(h * 0.82):, :, :3] = np.array(hex2lin("#1F2A44"))
    for i in range(5):
        y1 = int(h * (0.74 - i * 0.13)); y0 = y1 - int(h * 0.08)
        px[y0:y1, int(w * 0.05):int(w * 0.60), :3] = np.array(hex2lin("#C9D3E0"))
    px[int(h * 0.08):int(h * 0.74), int(w * 0.66):int(w * 0.95), :3] = np.array(hex2lin("#00A6A6"))


def paint_promo(px, np):
    """Lifestyle promo screen: soft gradient + figure silhouette + red band."""
    h, w = px.shape[:2]
    yy = np.linspace(0, 1, h)[:, None]
    xx = np.linspace(0, 1, w)[None, :]
    a = np.array(hex2lin("#F7C6D0")); b = np.array(hex2lin("#8EC5E8"))
    grad = a * (1 - yy[..., None]) + b * yy[..., None]
    px[:, :, :3] = grad * np.ones_like(xx)[..., None]
    cx, cy = 0.62, 0.45
    mask = ((xx - cx) / 0.12) ** 2 + ((yy - cy) / 0.38) ** 2 < 1
    px[mask, :3] = np.array(hex2lin("#2F6F6A"))
    mask2 = ((xx - cx) / 0.06) ** 2 + ((yy - 0.88) / 0.08) ** 2 < 1
    px[mask2, :3] = np.array(hex2lin("#E8C4A0"))
    px[:int(h * 0.16), :, :3] = np.array(hex2lin("#C8102E"))


# --------------------------------------------------------------------------------------
# 4. GEOMETRY HELPERS
# --------------------------------------------------------------------------------------
def _new_obj(name, bm, coll, mat, bevel=0.0, seg=2):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    COLL[coll].objects.link(obj)
    if mat is not None:
        me.materials.append(mat)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", 'BEVEL')
        mod.width = bevel
        mod.segments = seg
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(40)
        mod.use_clamp_overlap = True
    return obj


def box(name, x0, y0, z0, x1, y1, z1, coll, mat, bevel=0.012, seg=2):
    """Axis-aligned box from min corner to max corner (metres)."""
    sx, sy, sz = abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * sx + (x0 + x1) / 2
        v.co.y = v.co.y * sy + (y0 + y1) / 2
        v.co.z = v.co.z * sz + (z0 + z1) / 2
    b = min(bevel, sx * 0.45, sy * 0.45, sz * 0.45) if bevel > 0 else 0
    return _new_obj(name, bm, coll, mat, bevel=b, seg=seg)


def boxc(name, cx, cy, cz, sx, sy, sz, coll, mat, bevel=0.012, rot_z=0.0):
    """Centred box with optional Z rotation (radians)."""
    o = box(name, -sx / 2, -sy / 2, -sz / 2, sx / 2, sy / 2, sz / 2, coll, mat, bevel)
    o.location = (cx, cy, cz)
    o.rotation_euler = (0, 0, rot_z)
    return o


def cyl(name, cx, cy, z0, z1, r, coll, mat, seg=24, r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                          radius1=r, radius2=r if r2 is None else r2, depth=abs(z1 - z0))
    o = _new_obj(name, bm, coll, mat)
    o.location = (cx, cy, (z0 + z1) / 2)
    for f in o.data.polygons:
        f.use_smooth = True
    o.data.use_auto_smooth = True
    o.data.auto_smooth_angle = math.radians(35)
    return o


def cyl_between(name, p0, p1, r, coll, mat, seg=12):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    o = cyl(name, 0, 0, -d.length / 2, d.length / 2, r, coll, mat, seg)
    o.location = (p0 + p1) / 2
    o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    return o


def sphere(name, c, r, coll, mat, seg=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(8, seg // 2), radius=r)
    o = _new_obj(name, bm, coll, mat)
    o.location = c
    for f in o.data.polygons:
        f.use_smooth = True
    return o


def plane_xz(name, cx, y, cz, w, h, coll, mat, facing=-1):
    """Vertical rectangle in the X-Z plane (facing -Y by default) with UVs 0..1."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((cx - w / 2, y, cz - h / 2)), bm.verts.new((cx + w / 2, y, cz - h / 2)),
          bm.verts.new((cx + w / 2, y, cz + h / 2)), bm.verts.new((cx - w / 2, y, cz + h / 2))]
    if facing > 0:
        vs = [vs[1], vs[0], vs[3], vs[2]]
    f = bm.faces.new(vs)
    for loop, (u, v) in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop[uv].uv = (u, v)
    return _new_obj(name, bm, coll, mat)


def plane_yz(name, x, cy, cz, w, h, coll, mat, facing=-1):
    """Vertical rectangle in the Y-Z plane, facing -X (facing=-1) or +X (facing=+1)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    if facing < 0:
        pts = [(x, cy + w / 2, cz - h / 2), (x, cy - w / 2, cz - h / 2),
               (x, cy - w / 2, cz + h / 2), (x, cy + w / 2, cz + h / 2)]
    else:
        pts = [(x, cy - w / 2, cz - h / 2), (x, cy + w / 2, cz - h / 2),
               (x, cy + w / 2, cz + h / 2), (x, cy - w / 2, cz + h / 2)]
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    for loop, (u, v) in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop[uv].uv = (u, v)
    return _new_obj(name, bm, coll, mat)


def plane_xy(name, x0, y0, x1, y1, z, coll, mat):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    f = bm.faces.new([bm.verts.new((x0, y0, z)), bm.verts.new((x1, y0, z)),
                      bm.verts.new((x1, y1, z)), bm.verts.new((x0, y1, z))])
    for loop, (u, v) in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop[uv].uv = (u, v)
    return _new_obj(name, bm, coll, mat)


_FONTS = {}


def font(bold=True):
    key = "b" if bold else "r"
    if key not in _FONTS:
        path = FONT_BOLD if bold else FONT_REG
        try:
            f = bpy.data.fonts.load(path, check_existing=True)
            f.pack()
        except Exception:
            f = None
        _FONTS[key] = f
    return _FONTS[key]


def text(name, body, loc, size, coll, mat, rot=(math.radians(90), 0, 0), extrude=0.004,
         align='CENTER', valign='CENTER', bold=True):
    """3D text. Default rotation stands the text up facing -Y (towards the entrance)."""
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = valign
    f = font(bold)
    if f:
        cu.font = f
    o = bpy.data.objects.new(name, cu)
    o.location = loc
    o.rotation_euler = rot
    COLL[coll].objects.link(o)
    cu.materials.append(mat)
    return o


ROT_FACE_NEG_Y = (math.radians(90), 0, 0)              # readable from the front (-Y)
ROT_FACE_NEG_X = (math.radians(90), 0, math.radians(-90))  # readable from the left (-X)
ROT_FLAT = (0, 0, 0)                                   # readable from the top


# --------------------------------------------------------------------------------------
# 5. REUSABLE FURNITURE
# --------------------------------------------------------------------------------------
def folded_stack(prefix, cx, cy, z, coll, M, n=None, w=0.30, d=0.24, rot=0.0):
    """A stack of folded garments built as a single bevelled bmesh object for speed."""
    n = n or random.randint(4, 7)
    m = random.choice(M["garments"])
    bm = bmesh.new()
    for i in range(n):
        jx, jy = random.uniform(-0.008, 0.008), random.uniform(-0.008, 0.008)
        res = bmesh.ops.create_cube(bm, size=1.0)
        z_off = 0.022 + i * 0.044
        for v in res["verts"]:
            v.co.x = v.co.x * w + jx
            v.co.y = v.co.y * d + jy
            v.co.z = v.co.z * 0.04 + z_off
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.008, segments=1,
                    affect='EDGES', clamp_overlap=True)
    obj = _new_obj(prefix, bm, coll, m, bevel=0.0)
    obj.location = (cx, cy, z)
    obj.rotation_euler = (0, 0, rot)
    return z + n * 0.044


def shelving_unit(prefix, x0, y0, length, depth, height, coll, M, axis='X', levels=5,
                  fill='fold', facing=-1, qr_mat=None):
    """Black industrial shelving (uprights + shelves) filled with folded stacks / boxes.
    axis='X': runs along X, depth in +Y from y0.  axis='Y': runs along Y, depth in +X from x0."""
    bays = max(1, int(round(length / 0.9)))
    bay = length / bays
    t = 0.03
    for b in range(bays + 1):
        for side in (0, 1):
            if axis == 'X':
                px, py = x0 + b * bay, y0 + side * (depth - t)
                box(f"{prefix}_post{b}{side}", px - t / 2, py, 0, px + t / 2, py + t, height, coll,
                    M["black_metal"], bevel=0.004)
            else:
                px, py = x0 + side * (depth - t), y0 + b * bay
                box(f"{prefix}_post{b}{side}", px, py - t / 2, 0, px + t, py + t / 2, height, coll,
                    M["black_metal"], bevel=0.004)
    for lv in range(levels):
        z = 0.12 + lv * (height - 0.2) / (levels - 1)
        if axis == 'X':
            box(f"{prefix}_shelf{lv}", x0, y0, z - 0.015, x0 + length, y0 + depth, z + 0.015, coll,
                M["black_metal"], bevel=0.005)
        else:
            box(f"{prefix}_shelf{lv}", x0, y0, z - 0.015, x0 + depth, y0 + length, z + 0.015, coll,
                M["black_metal"], bevel=0.005)
        if lv == levels - 1 and height > 2.0:
            continue
        for b in range(bays):
            for k in range(2):
                off = b * bay + bay * (0.27 + 0.46 * k)
                if fill == 'fold':
                    if axis == 'X':
                        folded_stack(f"{prefix}_L{lv}B{b}K{k}", x0 + off, y0 + depth / 2, z + 0.015,
                                     coll, M, n=random.randint(3, 6), w=0.32, d=depth * 0.7)
                    else:
                        folded_stack(f"{prefix}_L{lv}B{b}K{k}", x0 + depth / 2, y0 + off, z + 0.015,
                                     coll, M, n=random.randint(3, 6), w=depth * 0.7, d=0.32)
                elif fill == 'boxes':
                    sz = random.uniform(0.22, 0.34)
                    hh = random.uniform(0.18, 0.30)
                    mat = M["kraft"] if random.random() > 0.25 else random.choice(
                        [M["tote_cyan"], M["tote_red"]])
                    if axis == 'X':
                        boxc(f"{prefix}_box{lv}{b}{k}", x0 + off, y0 + depth / 2, z + 0.015 + hh / 2,
                             sz, depth * 0.75, hh, coll, mat, bevel=0.008)
                    else:
                        boxc(f"{prefix}_box{lv}{b}{k}", x0 + depth / 2, y0 + off, z + 0.015 + hh / 2,
                             depth * 0.75, sz, hh, coll, mat, bevel=0.008)
    # QR price tags on shelf lips (channel link: shelf -> mobile app)
    if qr_mat is not None:
        for b in range(bays):
            z = 0.12 + 1 * (height - 0.2) / (levels - 1)
            if axis == 'Y':
                xq = x0 + depth + 0.002
                plane_yz(f"{prefix}_QRtag{b}", xq, y0 + b * bay + bay / 2, z + 0.07, 0.10, 0.10, coll,
                         qr_mat, facing=+1)
            else:
                yq = y0 - 0.002
                plane_xz(f"{prefix}_QRtag{b}", x0 + b * bay + bay / 2, yq, z + 0.07, 0.10, 0.10, coll,
                         qr_mat)


def clothing_rack(prefix, cx, cy, length, coll, M, axis='X', n=10):
    """Black pipe garment rack with hanging shirts."""
    h = 1.45
    t = 0.022
    if axis == 'X':
        ends = [(cx - length / 2, cy), (cx + length / 2, cy)]
    else:
        ends = [(cx, cy - length / 2), (cx, cy + length / 2)]
    for i, (ex, ey) in enumerate(ends):
        cyl(f"{prefix}_leg{i}", ex, ey, 0, h, t, coll, M["black_metal"], seg=12)
        if axis == 'X':
            box(f"{prefix}_foot{i}", ex - 0.02, ey - 0.25, 0, ex + 0.02, ey + 0.25, 0.03, coll,
                M["black_metal"], bevel=0.005)
        else:
            box(f"{prefix}_foot{i}", ex - 0.25, ey - 0.02, 0, ex + 0.25, ey + 0.02, 0.03, coll,
                M["black_metal"], bevel=0.005)
    cyl_between(f"{prefix}_bar", (*ends[0], h), (*ends[1], h), t, coll, M["chrome"])
    for i in range(n):
        f = (i + 0.5) / n
        gx = ends[0][0] + (ends[1][0] - ends[0][0]) * f
        gy = ends[0][1] + (ends[1][1] - ends[0][1]) * f
        m = random.choice(M["garments"])
        L = random.uniform(0.62, 0.85)
        if axis == 'X':
            boxc(f"{prefix}_shirt{i}", gx, gy, h - 0.06 - L / 2, 0.035, 0.48, L, coll, m, bevel=0.015)
        else:
            boxc(f"{prefix}_shirt{i}", gx, gy, h - 0.06 - L / 2, 0.48, 0.035, L, coll, m, bevel=0.015)
        cyl(f"{prefix}_hook{i}", gx, gy, h - 0.06, h + 0.02, 0.006, coll, M["chrome"], seg=6)


def white_table(prefix, cx, cy, sx, sy, h, coll, M, stacks=True, mat=None):
    mat = mat or M["white"]
    box(f"{prefix}_top", cx - sx / 2, cy - sy / 2, h - 0.05, cx + sx / 2, cy + sy / 2, h, coll, mat, bevel=0.012)
    box(f"{prefix}_plinth", cx - sx / 2 + 0.08, cy - sy / 2 + 0.08, 0, cx + sx / 2 - 0.08, cy + sy / 2 - 0.08,
        h - 0.05, coll, mat, bevel=0.01)
    if stacks:
        nx = max(1, int(sx / 0.42))
        ny = max(1, int(sy / 0.36))
        for i in range(nx):
            for j in range(ny):
                px = cx - sx / 2 + (i + 0.5) * sx / nx
                py = cy - sy / 2 + (j + 0.5) * sy / ny
                folded_stack(f"{prefix}_st{i}{j}", px, py, h, coll, M, n=random.randint(3, 6))


def monitor(prefix, cx, cy, z, coll, M, scr_mat, facing='-X', w=0.42, h=0.27):
    """Desk monitor on a stand. facing = side the screen faces."""
    if facing == '-X':
        boxc(f"{prefix}_body", cx, cy, z + 0.12 + h / 2, 0.03, w, h, coll, M["black_metal"], bevel=0.005)
        plane_yz(f"{prefix}_screen", cx - 0.017, cy, z + 0.12 + h / 2, w * 0.92, h * 0.88, coll, scr_mat, facing=-1)
    elif facing == '+Y':
        boxc(f"{prefix}_body", cx, cy, z + 0.12 + h / 2, w, 0.03, h, coll, M["black_metal"], bevel=0.005)
        plane_xz(f"{prefix}_screen", cx, cy + 0.017, z + 0.12 + h / 2, w * 0.92, h * 0.88, coll, scr_mat, facing=+1)
    cyl(f"{prefix}_stand", cx, cy, z, z + 0.13, 0.015, coll, M["black_metal"], seg=8)
    cyl(f"{prefix}_base", cx, cy, z, z + 0.01, 0.08, coll, M["black_metal"], seg=16)


def plant(prefix, cx, cy, z, coll, M, s=1.0):
    cyl(f"{prefix}_pot", cx, cy, z, z + 0.22 * s, 0.13 * s, coll, M["pot"], seg=16, r2=0.11 * s)
    for i in range(6):
        a = i / 6 * math.tau
        sphere(f"{prefix}_leaf{i}", (cx + math.cos(a) * 0.12 * s, cy + math.sin(a) * 0.12 * s,
                                     z + (0.32 + 0.08 * (i % 2)) * s), 0.13 * s, coll, M["plant"], seg=10)
    sphere(f"{prefix}_leafT", (cx, cy, z + 0.45 * s), 0.15 * s, coll, M["plant"], seg=10)


def mannequin(prefix, cx, cy, z, coll, M, shirt):
    cyl(f"{prefix}_base", cx, cy, z, z + 0.03, 0.18, coll, M["black_metal"], seg=20)
    cyl(f"{prefix}_rod", cx, cy, z, z + 0.85, 0.015, coll, M["chrome"], seg=8)
    cyl(f"{prefix}_legs", cx, cy, z + 0.85, z + 1.05, 0.14, coll, M["garments"][4], seg=20, r2=0.16)
    cyl(f"{prefix}_torso", cx, cy, z + 1.05, z + 1.55, 0.16, coll, shirt, seg=20, r2=0.19)
    sphere(f"{prefix}_shoulders", (cx, cy, z + 1.55), 0.19, coll, shirt, seg=16)
    cyl(f"{prefix}_neck", cx, cy, z + 1.6, z + 1.72, 0.05, coll, M["mannequin"], seg=12)
    sphere(f"{prefix}_head", (cx, cy, z + 1.84), 0.11, coll, M["mannequin"], seg=16)


def parcel(prefix, cx, cy, z, sx, sy, sz, coll, M, label_face='-X'):
    boxc(f"{prefix}", cx, cy, z + sz / 2, sx, sy, sz, coll, M["kraft"], bevel=0.006)
    if label_face == '-X':
        plane_yz(f"{prefix}_lbl", cx - sx / 2 - 0.002, cy, z + sz / 2, min(0.12, sy * 0.6), min(0.08, sz * 0.5),
                 coll, M["label"], facing=-1)
    else:
        plane_xz(f"{prefix}_lbl", cx, cy - sy / 2 - 0.002, z + sz / 2, min(0.12, sx * 0.6), min(0.08, sz * 0.5),
                 coll, M["label"])


def shopping_bag(prefix, cx, cy, z, coll, M, mat=None, rot=0.0):
    mat = mat or M["bench_red"]
    boxc(f"{prefix}", cx, cy, z + 0.17, 0.30, 0.12, 0.34, coll, mat, bevel=0.006, rot_z=rot)


# --------------------------------------------------------------------------------------
# 6. ARCHITECTURE (floors, walls with cut-away, partition)
# --------------------------------------------------------------------------------------
def build_architecture(M):
    A = "00_Architecture"
    # Base slab (slightly larger than the store so the cut-away reads like a model)
    box("Arch_Slab", -0.35, -1.6, -0.25, STORE_W + 0.35, STORE_D + 0.35, -0.02, A, M["wall_grey"], bevel=0.02)
    # Mall corridor in front of the store (light tile)
    box("Arch_MallCorridor", -0.35, -1.6, -0.02, STORE_W + 0.35, -0.15, 0.0, A, M["white"], bevel=0.0)
    # Floors -------------------------------------------------------------------
    # Warm wood: entrance + merchandise left half (as in the facade reference photo)
    box("Floor_Wood_Merch", 0, 0, -0.02, 4.7, PARTITION_Y - 0.12, 0.0, A, M["wood"], bevel=0)
    # Light terrazzo: central race-track + promo area
    box("Floor_Terrazzo_Central", 4.7, 0, -0.02, SPINE_X, PARTITION_Y - 0.12, 0.0, A, M["terrazzo"], bevel=0)
    # Service spine floor (POS / Returns / Click & Collect)
    box("Floor_ServiceSpine", SPINE_X, 0, -0.02, STORE_W, PARTITION_Y - 0.12, 0.0, A, M["spine_tile"], bevel=0)
    # Stockroom polished concrete
    box("Floor_Stockroom_Concrete", 0, PARTITION_Y - 0.12, -0.02, STORE_W, STORE_D, 0.0, A, M["concrete"], bevel=0)

    # Walls --------------------------------------------------------------------
    t = 0.15
    # Back wall (full height)
    box("Wall_Back", -t, STORE_D, 0, STORE_W + t, STORE_D + t, WALL_H, A, M["wall_grey"], bevel=0.0)
    # Right wall (full height) - backdrop for the service spine
    box("Wall_Right", STORE_W, -0.05, 0, STORE_W + t, STORE_D, WALL_H, A, M["offwhite"], bevel=0.0)
    # Left wall = CUT-AWAY (half height) with dark section cap, like an architectural model
    box("Wall_Left_Cutaway", -t, -0.05, 0, 0, STORE_D, CUT_H, A, M["offwhite"], bevel=0.0)
    box("Wall_Left_CutCap", -t - 0.005, -0.055, CUT_H, 0.005, STORE_D + 0.005, CUT_H + 0.02, A, M["cutcap"], bevel=0)
    # Partition sales floor / stockroom (stepped cutaway so stockroom is unobstructed)
    py0, py1 = PARTITION_Y - 0.12, PARTITION_Y
    door_x0, door_x1 = 10.65, 11.55   # staff door: stockroom <-> Click & Collect back counter
    part_cut_h = 1.45
    part_mid_h = 2.25
    # Left cutaway section (X = 0 .. 3.8)
    box("Wall_Partition_LeftCut", 0, py0, 0, 3.8, py1, part_cut_h, A, M["wall_grey"], bevel=0.0)
    box("Wall_Partition_LeftCap", 0, py0 - 0.005, part_cut_h, 3.8, py1 + 0.005, part_cut_h + 0.02, A,
        M["cutcap"], bevel=0)
    # Central feature wall (X = 3.8 .. 9.6) with glossy red vertical subway tile skin
    box("Wall_Partition_Center", 3.8, py0, 0, 9.6, py1, part_mid_h, A, M["wall_grey"], bevel=0.0)
    box("Wall_Partition_CenterCap", 3.8, py0 - 0.005, part_mid_h, 9.6, py1 + 0.005, part_mid_h + 0.02, A,
        M["cutcap"], bevel=0)
    box("Wall_RedTile_Accent_Low", 0, py0 - 0.025, 0, 3.8, py0, part_cut_h, A, M["redtile"], bevel=0)
    box("Wall_RedTile_Accent", 3.8, py0 - 0.025, 0, 9.6, py0, part_mid_h, A, M["redtile"], bevel=0)
    # Right cutaway section around open staff doorway (X = 9.6 .. 12.0, H = 1.45 m)
    box("Wall_Partition_RightCutA", 9.6, py0, 0, door_x0, py1, part_cut_h, A, M["wall_grey"], bevel=0.0)
    box("Wall_Partition_RightCapA", 9.6, py0 - 0.005, part_cut_h, door_x0, py1 + 0.005, part_cut_h + 0.02, A,
        M["cutcap"], bevel=0)
    box("Wall_Partition_RightCutB", door_x1, py0, 0, STORE_W, py1, part_cut_h, A, M["wall_grey"], bevel=0.0)
    box("Wall_Partition_RightCapB", door_x1, py0 - 0.005, part_cut_h, STORE_W, py1 + 0.005, part_cut_h + 0.02, A,
        M["cutcap"], bevel=0)
    # Open staff door frame posts (black metal, cutaway height)
    box("Door_Stock_FrameL", door_x0 - 0.05, py0 - 0.02, 0, door_x0, py1 + 0.02, part_cut_h, A, M["black_metal"], bevel=0.004)
    box("Door_Stock_FrameR", door_x1, py0 - 0.02, 0, door_x1 + 0.05, py1 + 0.02, part_cut_h, A, M["black_metal"], bevel=0.004)
    # Front wall stubs at the building corners (both cutaway height = 1.20 m)
    box("Wall_Front_CutL", -t, -0.05, 0, 0.15, 0.05, CUT_H, A, M["offwhite"], bevel=0)
    box("Wall_Front_CutLCap", -t - 0.005, -0.055, CUT_H, 0.155, 0.055, CUT_H + 0.02, A, M["cutcap"], bevel=0)
    box("Wall_Front_CutR", STORE_W - 0.15, -0.05, 0, STORE_W + t, 0.05, CUT_H, A, M["offwhite"], bevel=0)
    box("Wall_Front_CutRCap", STORE_W - 0.155, -0.055, CUT_H, STORE_W + t + 0.005, 0.055, CUT_H + 0.02, A, M["cutcap"], bevel=0)
    # Skirting on right wall
    box("Skirting_Right", STORE_W - 0.012, 0, 0, STORE_W, PARTITION_Y - 0.12, 0.1, A, M["black_metal"], bevel=0)


# --------------------------------------------------------------------------------------
# 7. ZONE 01 - ENTRANCE & PROMO (red BENCH/ portal, sensors, vitrines, promo table, SALE)
# --------------------------------------------------------------------------------------
def build_entrance(M):
    Z = "01_Entrance_Promo"
    # Iconic red portal centred at X=5.6: two pillars + header (bevelled, glossy red)
    box("Portal_Pillar_L", 3.8, -0.25, 0, 4.3, 0.2, 2.95, Z, M["bench_red"], bevel=0.03, seg=3)
    box("Portal_Pillar_R", 6.9, -0.25, 0, 7.4, 0.2, 2.95, Z, M["bench_red"], bevel=0.03, seg=3)
    box("Portal_Header", 3.7, -0.3, 2.3, 7.5, 0.2, 3.05, Z, M["bench_red"], bevel=0.03, seg=3)
    box("Portal_Inner_Reveal", 4.3, -0.05, 2.25, 6.9, 0.18, 2.32, Z, M["red_dark"], bevel=0.0)
    # Illuminated BENCH/ letters (cyan neon, front face) + top copy for the plan view
    text("Sign_BENCH_Front", "BENCH/", (5.6, -0.33, 2.68), 0.5, Z, M["cyan_neon"], rot=ROT_FACE_NEG_Y,
         extrude=0.02)
    text("Sign_BENCH_Top", "BENCH/", (5.6, -0.05, 3.06), 0.42, Z, M["cyan_neon"], rot=ROT_FLAT, extrude=0.005)
    # Architectural cutaway glass vitrines (Z = 0 .. 1.20 m) flanking the portal
    for side, (x0, x1) in {"L": (0.15, 3.8), "R": (7.4, STORE_W - 0.15)}.items():
        box(f"Vitrine_{side}_Base", x0, -0.05, 0, x1, 0.72, 0.22, Z, M["black_metal"], bevel=0.01)
        box(f"Vitrine_{side}_Glass", x0, -0.03, 0.22, x1, 0.0, CUT_H - 0.02, Z, M["glass"], bevel=0)
        box(f"Vitrine_{side}_FrameTop", x0, -0.05, CUT_H - 0.02, x1, 0.03, CUT_H + 0.02, Z, M["black_metal"], bevel=0.005)
        for k, fx in enumerate([x0, (x0 + x1) / 2, x1]):
            box(f"Vitrine_{side}_Mullion{k}", fx - 0.025, -0.05, 0.22, fx + 0.025, 0.03, CUT_H - 0.02, Z,
                M["black_metal"], bevel=0.004)
        # Low window display shelf inside vitrine (0.95 m high so behind zones stay clear)
        sx0 = x0 + 0.2
        shelving_unit(f"Vitrine_{side}_Shelf", sx0, 0.26, (x1 - x0) * 0.65, 0.38, 0.95, Z, M, axis='X', levels=3)
    # Anti-theft security sensor gates (acrylic pedestals)
    for i, sx in enumerate([4.7, 6.5]):
        box(f"Security_Sensor_{i}_Base", sx - 0.06, 0.38, 0, sx + 0.06, 0.78, 0.06, Z, M["galv"], bevel=0.01)
        box(f"Security_Sensor_{i}_Panel", sx - 0.03, 0.40, 0.06, sx + 0.03, 0.76, 1.55, Z, M["acrylic"], bevel=0.01)
        box(f"Security_Sensor_{i}_LED", sx - 0.032, 0.40, 1.48, sx + 0.032, 0.76, 1.52, Z, M["white_neon"], bevel=0)
    # Central promotional display: two-tier white nesting tables + NEW ARRIVALS stand (clear of portal)
    white_table("Promo_Table_Main", 5.5, 2.95, 1.8, 1.0, 0.75, Z, M)
    white_table("Promo_Table_Riser", 5.5, 3.20, 0.9, 0.4, 1.05, Z, M)
    box("Promo_Sign_Board", 4.95, 2.48, 0.75, 6.05, 2.52, 1.25, Z, M["bench_red"], bevel=0.01)
    text("Promo_Sign_Text", "NEW ARRIVALS", (5.5, 2.475, 1.0), 0.13, Z, M["text_white"], rot=ROT_FACE_NEG_Y)
    # Two interior mannequins flanking the promo display (no obstruction to front vitrines/POS)
    mannequin("Promo_Mannequin_L", 4.25, 3.05, 0.0, Z, M, M["garments"][7])
    mannequin("Promo_Mannequin_R", 6.75, 3.05, 0.0, Z, M, M["garments"][1])
    # Red floor markers at the entrance (as in the facade reference)
    for i, mx in enumerate([4.5, 5.25, 5.95, 6.7]):
        box(f"Entrance_FloorMarker_{i}", mx - 0.18, 0.95, 0.0, mx + 0.18, 1.0, 0.004, Z, M["bench_red"], bevel=0)
    # SALE zone (red accent table + header board) just inside the left window
    white_table("SALE_Table", 1.6, 1.55, 1.6, 0.8, 0.85, Z, M, mat=M["bench_red"])
    box("SALE_FrontPanel", 0.9, 1.13, 0.15, 2.3, 1.15, 0.75, Z, M["bench_red"], bevel=0.005)
    text("SALE_Text_Front", "SALE", (1.6, 1.12, 0.47), 0.32, Z, M["text_white"], rot=ROT_FACE_NEG_Y)
    text("SALE_Text_Top", "SALE", (1.6, 1.55, 1.15), 0.3, Z, M["text_white"], rot=ROT_FLAT)


# --------------------------------------------------------------------------------------
# 8. ZONE 02 - MERCHANDISE (wall shelving, back red wall, tables, racks)
# --------------------------------------------------------------------------------------
def build_merchandise(M, qr_mat, promo_mat):
    Z = "02_Merchandise"
    # Left wall: low cutaway black industrial cubby shelving (H=1.18m) + QR shelf tags
    shelving_unit("Merch_LeftWall_Shelf", 0.02, 2.4, 4.4, 0.48, 1.18, Z, M, axis='Y', levels=3, qr_mat=qr_mat)
    # Stepped back wall: low shelving on left cutaway (X=0.4..3.6, H=1.40m) + full feature shelves (X=3.9..9.5)
    shelving_unit("Merch_BackWall_Shelf_LowL", 0.4, PARTITION_Y - 0.6, 3.2, 0.42, 1.40, Z, M, axis='X', levels=4)
    shelving_unit("Merch_BackWall_ShelfA", 3.9, PARTITION_Y - 0.6, 2.0, 0.42, 2.15, Z, M, axis='X', levels=5)
    shelving_unit("Merch_BackWall_ShelfB", 7.5, PARTITION_Y - 0.6, 2.0, 0.42, 2.15, Z, M, axis='X', levels=5)
    # Central hanging section on the back feature wall
    clothing_rack("Merch_BackWall_Rail", 6.7, PARTITION_Y - 0.45, 1.35, Z, M, axis='X', n=9)
    for i, sx in enumerate([4.9, 8.5]):
        box(f"Merch_TV_{i}_Frame", sx - 0.48, PARTITION_Y - 0.66, 1.55, sx + 0.48, PARTITION_Y - 0.62, 2.10, Z,
            M["black_metal"], bevel=0.005)
        plane_xz(f"Merch_TV_{i}_Screen", sx, PARTITION_Y - 0.665, 1.825, 0.9, 0.48, Z, promo_mat)
    text("Merch_Neon_BENCHBODY", "BENCH/ body", (6.7, PARTITION_Y - 0.15, 1.82), 0.23, Z, M["pink_neon"],
         rot=ROT_FACE_NEG_Y, extrude=0.01)
    # Planters on top of the tall back shelving (greenery as in the reference)
    for i, px in enumerate([4.3, 5.5, 7.9, 9.1]):
        plant(f"Merch_Plant_{i}", px, PARTITION_Y - 0.39, 2.16, Z, M, s=0.85)
    # Central minimalist white tables for folded clothing
    white_table("Merch_Table_1", 2.6, 3.8, 1.6, 0.9, 0.82, Z, M)
    white_table("Merch_Table_2", 2.6, 5.6, 1.6, 0.9, 0.82, Z, M)
    # QR code stand on table 1 (channel link #1)
    box("Merch_QR_Stand", 3.25, 3.42, 0.82, 3.31, 3.44, 1.1, Z, M["black_metal"], bevel=0.003)
    plane_xz("Merch_QR_Code", 3.28, 3.415, 1.0, 0.16, 0.16, Z, qr_mat)
    # Garment racks
    clothing_rack("Merch_Rack_1", 5.5, 4.45, 1.45, Z, M, axis='X', n=11)
    clothing_rack("Merch_Rack_2", 5.5, 5.95, 1.45, Z, M, axis='X', n=11)
    # Accessories gondola (bags / caps) between racks and kiosks
    box("Merch_Accessory_Gondola", 6.85, 3.5, 0, 7.45, 5.3, 0.12, Z, M["black_metal"], bevel=0.01)
    box("Merch_Accessory_Gondola_Panel", 7.12, 3.5, 0.12, 7.18, 5.3, 1.45, Z, M["black_metal"], bevel=0.005)
    for i in range(8):
        y = 3.65 + i * 0.21
        shopping_bag(f"Merch_Acc_Bag{i}", 7.00, y, 0.55 + (i % 2) * 0.45, Z, M,
                     mat=random.choice(M["garments"]), rot=math.radians(90))
        shopping_bag(f"Merch_Acc_BagR{i}", 7.30, y, 0.55 + ((i + 1) % 2) * 0.45, Z, M,
                     mat=random.choice(M["garments"]), rot=math.radians(90))


# --------------------------------------------------------------------------------------
# 9. ZONE 03 - CASHIER / POS
# --------------------------------------------------------------------------------------
def build_pos(M, pos_mat):
    Z = "03_POS_Cashier"
    # Aligned along the right service spine (X = 9.85 .. 10.55, Y = 0.95 .. 2.65), facing -X
    y0, y1 = 0.95, 2.65
    box("POS_Counter_Body", 9.85, y0, 0, 10.55, y1, 1.0, Z, M["bench_red"], bevel=0.02, seg=3)
    box("POS_Counter_Top", 9.80, y0 - 0.05, 1.0, 10.60, y1 + 0.05, 1.05, Z, M["white"], bevel=0.01)
    text("POS_Counter_Logo", "BENCH/", (9.845, (y0 + y1) / 2, 0.55), 0.20, Z, M["text_white"], rot=ROT_FACE_NEG_X)
    for i, my in enumerate([1.4, 2.2]):
        monitor(f"POS_Monitor_{i}", 10.22, my, 1.05, Z, M, pos_mat, facing='-X')
        box(f"POS_CardTerminal_{i}", 9.92, my - 0.22, 1.05, 10.04, my - 0.14, 1.1, Z, M["black_metal"], bevel=0.005)
    box("POS_BagStock", 10.2, 0.98, 1.05, 10.5, 1.25, 1.25, Z, M["bench_red"], bevel=0.005)
    # Queue stanchions + belt just north/west of the counter without blocking the path
    for i, qx in enumerate([8.85, 9.40]):
        for j, qy in enumerate([2.35, 2.75]):
            cyl(f"POS_Stanchion_{i}{j}", qx, qy, 0, 0.95, 0.025, Z, M["chrome"], seg=12)
            cyl(f"POS_StanchionBase_{i}{j}", qx, qy, 0, 0.02, 0.14, Z, M["chrome"], seg=20)
    for j, qy in enumerate([2.35, 2.75]):
        box(f"POS_Belt_{j}", 8.85, qy - 0.008, 0.86, 9.40, qy + 0.008, 0.91, Z, M["bench_red"], bevel=0)
    # Wall sign on the right wall
    box("POS_WallSign_Board", STORE_W - 0.04, y0, 2.35, STORE_W, y1, 2.95, Z, M["bench_red"], bevel=0.005)
    text("POS_WallSign_Text", "CASHIER / POS", (STORE_W - 0.045, (y0 + y1) / 2, 2.65), 0.20, Z, M["text_white"],
         rot=ROT_FACE_NEG_X)
    # Impulse buy bin
    box("POS_Impulse_Bin", 9.65, 1.0, 0, 9.82, 1.55, 0.65, Z, M["black_metal"], bevel=0.01)


# --------------------------------------------------------------------------------------
# 10. ZONE 04 - CLICK & COLLECT (online order pickup counter + parcel shelves)
# --------------------------------------------------------------------------------------
def build_click_collect(M, pos_mat):
    Z = "04_Click_And_Collect"
    y0, y1 = 4.8, 7.05
    # Differentiated teal counter facing the sales floor (customers stand at x 9.2-9.9)
    box("CC_Counter_Body", 9.9, y0, 0, 10.5, y1, 1.05, Z, M["teal"], bevel=0.02, seg=3)
    box("CC_Counter_Top", 9.85, y0 - 0.05, 1.05, 10.55, y1 + 0.05, 1.1, Z, M["white"], bevel=0.01)
    text("CC_Counter_Text", "CLICK & COLLECT", (9.895, (y0 + y1) / 2, 0.62), 0.16, Z, M["text_white"],
         rot=ROT_FACE_NEG_X)
    monitor("CC_Monitor", 10.3, 5.3, 1.1, Z, M, pos_mat, facing='-X')
    box("CC_Scanner", 10.05, 6.2, 1.1, 10.15, 6.32, 1.25, Z, M["black_metal"], bevel=0.005)
    # Ready-for-pickup parcel shelving on the right wall (galvanised, staff side)
    x0 = STORE_W - 0.5
    for b in range(4):
        yy = y0 + b * (y1 - y0) / 3
        box(f"CC_Shelf_Post{b}", x0, yy - 0.02, 0, STORE_W - 0.02, yy + 0.02, 2.2, Z, M["galv"], bevel=0.003)
    for lv in range(5):
        z = 0.15 + lv * 0.48
        box(f"CC_Shelf_Level{lv}", x0, y0, z - 0.015, STORE_W - 0.02, y1, z + 0.015, Z, M["galv"], bevel=0.004)
        if lv == 4:
            continue
        yy = y0 + 0.08
        k = 0
        while yy < y1 - 0.2:
            sy = random.uniform(0.22, 0.42)
            sz = random.uniform(0.16, 0.34)
            if random.random() < 0.3:
                shopping_bag(f"CC_Bag_{lv}_{k}", x0 + 0.2, yy + sy / 2, z + 0.015, Z, M, rot=math.radians(90))
            else:
                parcel(f"CC_Parcel_{lv}_{k}", x0 + 0.22, yy + sy / 2, z + 0.015, 0.36, sy, sz, Z, M)
            yy += sy + 0.05
            k += 1
    # Wall sign + floor graphic ("Online Order Pickup")
    box("CC_WallSign_Board", STORE_W - 0.04, y0, 2.35, STORE_W, y1, 2.95, Z, M["teal"], bevel=0.005)
    text("CC_WallSign_Text", "CLICK & COLLECT", (STORE_W - 0.045, (y0 + y1) / 2, 2.72), 0.2, Z, M["text_white"],
         rot=ROT_FACE_NEG_X)
    text("CC_WallSign_Sub", "Online Order Pickup", (STORE_W - 0.045, (y0 + y1) / 2, 2.48), 0.12, Z,
         M["text_white"], rot=ROT_FACE_NEG_X, bold=False)
    box("CC_FloorGraphic", 9.15, y0, 0.0, 9.85, y1, 0.004, Z, M["teal_floor"], bevel=0)
    text("CC_FloorGraphic_Text", "PICK UP HERE", (9.5, (y0 + y1) / 2, 0.006), 0.17, Z, M["text_white"],
         rot=(0, 0, math.radians(90)), extrude=0.001)
    # Overhead blade sign (double-sided, readable from the floor & the camera)
    box("CC_BladeSign", 9.86, 5.2, 2.3, 9.9, 6.65, 2.7, Z, M["teal"], bevel=0.005)
    text("CC_BladeSign_Text", "ONLINE PICKUP", (9.855, 5.925, 2.5), 0.15, Z, M["text_white"], rot=ROT_FACE_NEG_X)
    cyl("CC_BladeSign_Cable1", 9.88, 5.3, 2.7, WALL_H, 0.004, Z, M["black_metal"], seg=6)
    cyl("CC_BladeSign_Cable2", 9.88, 6.55, 2.7, WALL_H, 0.004, Z, M["black_metal"], seg=6)


# --------------------------------------------------------------------------------------
# 11. ZONE 05 - DIGITAL KIOSK / TABLET STATION
# --------------------------------------------------------------------------------------
def build_kiosks(M, kiosk_mat, qr_mat):
    Z = "05_Digital_Kiosk"
    for i, ky in enumerate([5.0, 6.45]):
        kx = 8.2
        box(f"Kiosk_{i}_Base", kx - 0.25, ky - 0.3, 0, kx + 0.25, ky + 0.3, 0.04, Z, M["black_metal"], bevel=0.01)
        box(f"Kiosk_{i}_Body", kx - 0.07, ky - 0.28, 0.04, kx + 0.07, ky + 0.28, 1.85, Z, M["white"], bevel=0.03, seg=3)
        box(f"Kiosk_{i}_Header", kx - 0.08, ky - 0.29, 1.68, kx + 0.08, ky + 0.29, 1.85, Z, M["bench_red"], bevel=0.02)
        text(f"Kiosk_{i}_Header_Text", "SHOP ONLINE", (kx - 0.085, ky, 1.765), 0.075, Z, M["text_white"],
             rot=ROT_FACE_NEG_X)
        box(f"Kiosk_{i}_Bezel", kx - 0.085, ky - 0.24, 0.72, kx - 0.07, ky + 0.24, 1.6, Z, M["black_metal"], bevel=0.004)
        plane_yz(f"Kiosk_{i}_Screen", kx - 0.087, ky, 1.16, 0.44, 0.8, Z, kiosk_mat, facing=-1)
        plane_yz(f"Kiosk_{i}_QR", kx - 0.072, ky, 0.5, 0.2, 0.2, Z, qr_mat, facing=-1)
        text(f"Kiosk_{i}_QR_Label", "SCAN  ·  ORDER SIZES", (kx - 0.073, ky, 0.35), 0.035, Z, M["text_black"],
             rot=ROT_FACE_NEG_X)
        # Light ring on the floor (guides shoppers to the station)
        cyl(f"Kiosk_{i}_FloorRing", kx - 0.45, ky, 0.0, 0.004, 0.35, Z, M["cyan_neon"], seg=32)
    # Tablet station (small high table with 2 tablets) between kiosks
    cyl("Tablet_Table_Leg", 8.15, 5.72, 0, 1.0, 0.03, Z, M["black_metal"], seg=12)
    box("Tablet_Table_Top", 8.0, 5.6, 1.0, 8.35, 5.85, 1.03, Z, M["white"], bevel=0.008)
    tab = boxc("Tablet_Device", 8.12, 5.72, 1.06, 0.02, 0.22, 0.15, Z, M["black_metal"], bevel=0.004)
    tab.rotation_euler = (0, math.radians(-25), 0)


# --------------------------------------------------------------------------------------
# 12. ZONE 06 - RETURNS & CUSTOMER SERVICE
# --------------------------------------------------------------------------------------
def build_returns(M, pos_mat):
    Z = "06_Returns_Service"
    y0, y1 = 3.15, 4.45
    box("Returns_Desk_Body", 9.9, y0, 0, 10.5, y1, 1.0, Z, M["navy"], bevel=0.02, seg=3)
    box("Returns_Desk_Top", 9.85, y0 - 0.05, 1.0, 10.55, y1 + 0.05, 1.05, Z, M["white"], bevel=0.01)
    box("Returns_Desk_LowSection", 9.75, y0 + 0.05, 0, 9.9, y0 + 0.55, 0.75, Z, M["white"], bevel=0.01)  # accessible
    text("Returns_Desk_Text", "RETURNS", (9.895, (y0 + y1) / 2 + 0.25, 0.6), 0.13, Z, M["text_white"], rot=ROT_FACE_NEG_X)
    monitor("Returns_Monitor", 10.3, 3.9, 1.05, Z, M, pos_mat, facing='-X')
    # Return bins behind the desk (items go back to shared inventory)
    for i, by in enumerate([3.3, 3.85]):
        box(f"Returns_Bin_{i}", 11.2, by, 0, 11.7, by + 0.45, 0.6, Z, M["tote_red"] if i else M["tote_cyan"], bevel=0.02)
    box("Returns_WallSign_Board", STORE_W - 0.04, y0 - 0.25, 2.35, STORE_W, y1 + 0.25, 2.95, Z, M["navy"], bevel=0.005)
    text("Returns_WallSign_Text", "RETURNS & SERVICE", (STORE_W - 0.045, (y0 + y1) / 2, 2.65), 0.16, Z,
         M["text_white"], rot=ROT_FACE_NEG_X)


# --------------------------------------------------------------------------------------
# 13. ZONE 07 - STOCKROOM / FULFILLMENT (shared inventory)
# --------------------------------------------------------------------------------------
def build_stockroom(M):
    Z = "07_Stockroom_Fulfillment"
    # Back-wall inventory racking (galvanised) with cartons
    shelving_unit("Stock_BackRack", 0.3, STORE_D - 0.55, 8.4, 0.5, 2.3, Z, M, axis='X', levels=5, fill='boxes')
    # Island racks (aisles run front-to-back so the camera can look down them)
    for i, rx in enumerate([1.0, 2.9, 4.8, 6.7]):
        shelving_unit(f"Stock_IslandRack_{i}", rx, PARTITION_Y + 0.35, 1.25, 0.55, 1.8, Z, M, axis='Y',
                      levels=4, fill='boxes')
    # Recolour stockroom racks galvanised (instead of the sales-floor black)
    for o in COLL[Z].objects:
        if o.data and hasattr(o.data, "materials") and len(o.data.materials) and \
                o.data.materials[0] == M["black_metal"]:
            o.data.materials[0] = M["galv"]
    # Fulfillment / packing station next to the Click & Collect staff door
    box("Stock_PackTable_Top", 8.9, 8.2, 0.88, 10.4, 8.95, 0.92, Z, M["white"], bevel=0.008)
    for lx in (8.95, 10.35):
        for ly in (8.25, 8.9):
            box(f"Stock_PackTable_Leg{lx}{ly}", lx - 0.02, ly - 0.02, 0, lx + 0.02, ly + 0.02, 0.88, Z, M["galv"], bevel=0)
    for i in range(4):
        parcel(f"Stock_Pack_Parcel{i}", 9.1 + i * 0.32, 8.55, 0.92, 0.26, 0.3, random.uniform(0.12, 0.25), Z, M,
               label_face='-Y')
    monitor("Stock_PackMonitor", 10.2, 8.8, 0.92, Z, M, MATS["M_Screen_POS"], facing='-X', w=0.3, h=0.2)
    # Online-order totes (cyan) vs in-store replenishment totes (red) on a split rack
    box("Stock_ToteRack_Frame", 9.0, STORE_D - 0.55, 0, 11.9, STORE_D - 0.05, 0.04, Z, M["galv"], bevel=0.005)
    for lv in range(3):
        z = 0.1 + lv * 0.62
        box(f"Stock_ToteRack_Shelf{lv}", 9.0, STORE_D - 0.55, z, 11.9, STORE_D - 0.05, z + 0.03, Z, M["galv"], bevel=0.004)
        for k in range(6):
            mat = M["tote_cyan"] if k < 3 else M["tote_red"]
            boxc(f"Stock_Tote_{lv}_{k}", 9.25 + k * 0.47, STORE_D - 0.3, z + 0.03 + 0.15, 0.4, 0.4, 0.3, Z, mat, bevel=0.02)
    for px in (9.0, 11.9):
        box(f"Stock_ToteRack_Post{px}", px - 0.02, STORE_D - 0.55, 0, px + 0.02, STORE_D - 0.05, 1.9, Z, M["galv"], bevel=0)
    # Wall signage on back wall
    box("Stock_Sign_Board", 9.2, STORE_D - 0.03, 2.2, 11.7, STORE_D, 2.75, Z, M["navy"], bevel=0.005)
    text("Stock_Sign_Text", "SHARED INVENTORY", (10.45, STORE_D - 0.035, 2.55), 0.17, Z, M["text_white"], rot=ROT_FACE_NEG_Y)
    text("Stock_Sign_Sub", "ONLINE  |  IN-STORE", (10.45, STORE_D - 0.035, 2.32), 0.1, Z, M["text_white"],
         rot=ROT_FACE_NEG_Y, bold=False)
    # Roll cage / trolley near the door
    box("Stock_Trolley_Base", 10.8, 8.0, 0.08, 11.5, 8.6, 0.12, Z, M["galv"], bevel=0.005)
    for i in range(3):
        parcel(f"Stock_Trolley_Parcel{i}", 10.95 + i * 0.2, 8.3, 0.12 + i * 0.0, 0.18, 0.4, 0.25 + 0.05 * i, Z, M,
               label_face='-Y')
    for wx in (10.85, 11.45):
        for wy in (8.05, 8.55):
            sphere(f"Stock_Trolley_Wheel{wx}{wy}", (wx, wy, 0.04), 0.04, Z, M["rubber"], seg=8)


# --------------------------------------------------------------------------------------
# 14. CUSTOMER PATH (yellow ribbon with arrow heads) + STAFF FULFILLMENT FLOW (cyan dashes)
# --------------------------------------------------------------------------------------
CUSTOMER_PATH = [(5.2, -1.2), (5.2, 1.4), (3.8, 1.4), (3.8, 2.85), (1.2, 2.85), (1.2, 6.5),
                 (7.3, 6.5), (7.3, 5.72), (9.2, 5.72), (9.2, 3.8), (9.2, 1.8), (8.3, 1.4),
                 (6.0, 1.4), (6.0, -1.2)]
STAFF_PATH = [(5.0, 8.95), (8.6, 8.95), (8.6, 7.95), (11.1, 7.95), (11.1, 6.0)]


def ribbon(name, pts, width, z, coll, mat, arrows=True, arrow_every=1.25, dashed=False, arrow_mat=None):
    """Flat polyline ribbon on the floor with chevron arrow heads along it."""
    bm = bmesh.new()
    hw = width / 2
    for i in range(len(pts) - 1):
        a, b = Vector((*pts[i], z)), Vector((*pts[i + 1], z))
        d = (b - a)
        L = d.length
        if L < 1e-6:
            continue
        d.normalize()
        nrm = Vector((-d.y, d.x, 0)) * hw
        if dashed:
            s = 0.0
            while s < L:
                e = min(s + 0.3, L)
                p0, p1 = a + d * s, a + d * e
                bm.faces.new([bm.verts.new(p0 - nrm), bm.verts.new(p1 - nrm),
                              bm.verts.new(p1 + nrm), bm.verts.new(p0 + nrm)])
                s += 0.5
        else:
            ext = hw  # overlap at corners
            p0 = a - d * (ext if i > 0 else 0)
            p1 = b + d * (ext if i < len(pts) - 2 else 0)
            bm.faces.new([bm.verts.new(p0 - nrm), bm.verts.new(p1 - nrm),
                          bm.verts.new(p1 + nrm), bm.verts.new(p0 + nrm)])
    obj = _new_obj(name, bm, coll, mat)
    if not arrows:
        return obj
    # Arrow heads (chevrons slightly above the ribbon)
    bm = bmesh.new()
    total = 0.0
    seglens = []
    for i in range(len(pts) - 1):
        L = (Vector(pts[i + 1]) - Vector(pts[i])).length
        seglens.append(L)
        total += L
    s = arrow_every * 0.6
    while s < total - 0.2:
        acc = 0
        for i, L in enumerate(seglens):
            if acc + L >= s:
                t = (s - acc) / L
                a, b = Vector((*pts[i], z + 0.003)), Vector((*pts[i + 1], z + 0.003))
                d = (b - a).normalized()
                c = a.lerp(b, t)
                nrm = Vector((-d.y, d.x, 0))
                tip = c + d * 0.22
                bl = c - d * 0.08 + nrm * 0.2
                br = c - d * 0.08 - nrm * 0.2
                notch = c + d * 0.02
                bm.faces.new([bm.verts.new(tip), bm.verts.new(bl), bm.verts.new(notch)])
                bm.faces.new([bm.verts.new(tip), bm.verts.new(notch), bm.verts.new(br)])
                break
            acc += L
        s += arrow_every
    _new_obj(name + "_Arrows", bm, coll, arrow_mat or mat)
    return obj


def build_paths(M):
    Z = "08_Customer_Path"
    ribbon("Customer_Path_Line", CUSTOMER_PATH, 0.12, 0.008, Z, M["path"], arrows=True, arrow_every=1.1)
    # IN / OUT floor tags at the portal
    text("Customer_Path_IN", "IN", (5.2, -0.75, 0.012), 0.28, Z, M["path"], rot=ROT_FLAT, extrude=0.001)
    text("Customer_Path_OUT", "OUT", (6.0, -0.75, 0.012), 0.24, Z, M["path"], rot=ROT_FLAT, extrude=0.001)
    ribbon("Staff_Fulfillment_Flow", STAFF_PATH, 0.08, 0.009, Z, M["staff_path"], arrows=True, arrow_every=1.0,
           dashed=True)


# --------------------------------------------------------------------------------------
# 15. NUMBERED CALLOUTS (billboards for iso/close-up + flat discs for the plan view)
# --------------------------------------------------------------------------------------
CALLOUTS = [
    # n, anchor (x, y) on plan, marker height, short legend text
    (1, (0.95, 4.6), 2.15, "QR code on shelf links to the BENCH/ mobile app"),
    (2, (8.2, 5.72), 2.55, "Digital kiosk: full online catalogue & out-of-stock orders"),
    (3, (10.2, 6.4), 2.6, "Online order pickup here (Click-and-Collect)"),
    (4, (4.0, 8.95), 2.75, "Shared inventory for online & in-store fulfillment"),
    (5, (10.2, 3.8), 2.55, "Buy online, return in store (BORIS) & service"),
    (6, (10.1, 1.8), 2.35, "App loyalty, e-wallet payment & e-receipt at POS"),
]
ISO_ROT = (math.radians(42), 0, math.radians(-45))   # camera rotation used by Cam_Isometric


def build_callouts(M):
    view_dir = (Euler(ISO_ROT).to_matrix() @ Vector((0, 0, 1))).normalized()  # towards the iso camera
    q = view_dir.to_track_quat('Z', 'Y')
    for n, (x, y), h, _ in CALLOUTS:
        # --- billboard version (faces the isometric camera) ---
        Zc = "09_Callouts_Iso"
        cyl(f"Callout_{n}_Pole", x, y, 0, h - 0.22, 0.012, Zc, M["callout_ring"], seg=8)
        cyl(f"Callout_{n}_FloorDot", x, y, 0.0, 0.01, 0.09, Zc, M["callout"], seg=20)
        disc = cyl(f"Callout_{n}_Disc", 0, 0, -0.02, 0.02, 0.22, Zc, M["callout"], seg=40)
        ring = cyl(f"Callout_{n}_Ring", 0, 0, -0.015, 0.015, 0.26, Zc, M["callout_ring"], seg=40)
        for o in (disc, ring):
            o.rotation_mode = 'QUATERNION'
            o.rotation_quaternion = q
            o.location = Vector((x, y, h))
        ring.location = Vector((x, y, h)) - view_dir * 0.01
        t = text(f"Callout_{n}_Number", str(n), (0, 0, 0), 0.3, Zc, M["callout_txt"], rot=(0, 0, 0), extrude=0.003)
        t.rotation_mode = 'QUATERNION'
        t.rotation_quaternion = q
        t.location = Vector((x, y, h)) + view_dir * 0.03
        # --- flat version for the top-view floor plan ---
        Zt = "09_Callouts_Top"
        cyl(f"CalloutTop_{n}_Ring", x, y, 3.3, 3.33, 0.3, Zt, M["callout_ring"], seg=40)
        cyl(f"CalloutTop_{n}_Disc", x, y, 3.33, 3.36, 0.26, Zt, M["callout"], seg=40)
        text(f"CalloutTop_{n}_Number", str(n), (x, y, 3.365), 0.34, Zt, M["callout_txt"], rot=ROT_FLAT, extrude=0.002)


# --------------------------------------------------------------------------------------
# 16. LIGHTING (track rails, area lights, sun, world)
# --------------------------------------------------------------------------------------
def add_light(name, kind, loc, energy, coll="10_Lighting", size=1.0, color=(1, 1, 1), rot=(0, 0, 0), spot=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if kind == 'AREA':
        ld.shape = 'RECTANGLE'
        ld.size = size if isinstance(size, (int, float)) else size[0]
        ld.size_y = size if isinstance(size, (int, float)) else size[1]
    if kind == 'SUN':
        ld.angle = math.radians(8)
    if kind == 'SPOT' and spot:
        ld.spot_size = math.radians(spot)
        ld.spot_blend = 0.6
    if hasattr(ld, "use_contact_shadow"):
        ld.use_contact_shadow = True
    o = bpy.data.objects.new(name, ld)
    o.location = loc
    o.rotation_euler = rot
    COLL[coll].objects.link(o)
    return o


def build_lighting(M):
    Z = "10_Lighting"
    warm = (1.0, 0.95, 0.88)
    # Black track rails with spot heads (visual fixtures)
    for i, ry in enumerate([1.9, 3.9, 5.9]):
        box(f"Track_Rail_{i}", 0.6, ry - 0.02, 3.08, 9.4, ry + 0.02, 3.12, Z, M["black_metal"], bevel=0.004)
        for k in range(7):
            hx = 1.0 + k * 1.3
            cyl(f"Track_Head_{i}_{k}", hx, ry, 2.92, 3.08, 0.045, Z, M["black_metal"], seg=12)
            cyl(f"Track_Head_{i}_{k}_Lens", hx, ry, 2.915, 2.925, 0.035, Z, M["white_neon"], seg=12)
    # Area lights (soft ceiling wash) over each zone - balanced for rich contrast
    grid = [(2.2, 1.9), (5.6, 1.9), (2.2, 4.0), (5.6, 4.0), (2.2, 6.0), (5.6, 6.0), (8.4, 3.0), (8.4, 5.7)]
    for i, (lx, ly) in enumerate(grid):
        add_light(f"Area_Sales_{i}", 'AREA', (lx, ly, 3.4), 105, size=(2.4, 1.6), color=warm)
    for i, ly in enumerate([1.6, 3.8, 6.0]):
        add_light(f"Area_Spine_{i}", 'AREA', (10.9, ly, 3.3), 85, size=(1.6, 1.6), color=warm)
    for i, lx in enumerate([2.0, 5.5, 9.5]):
        add_light(f"Area_Stock_{i}", 'AREA', (lx, 8.8, 3.2), 85, size=(2.5, 1.5), color=(0.95, 0.97, 1.0))
    # Accent spots (wash red wall + portal)
    for i, sx in enumerate([1.8, 4.6, 7.6]):
        add_light(f"Spot_RedWall_{i}", 'SPOT', (sx, 5.8, 3.05), 140, rot=(math.radians(-38), 0, 0), spot=60,
                  color=warm)
    add_light("Spot_Portal", 'SPOT', (5.6, -3.0, 4.5), 260, rot=(math.radians(55), 0, 0), spot=45, color=warm)
    add_light("Spot_Kiosk_CC", 'SPOT', (8.8, 5.9, 3.1), 120, rot=(0, math.radians(20), 0), spot=70, color=warm)
    # Soft sun for directional shadows (front-left, high)
    add_light("Sun_Key", 'SUN', (0, 0, 10), 1.35, rot=(math.radians(38), math.radians(-12), math.radians(-35)),
              color=(1.0, 0.97, 0.92))
    # World: neutral studio background
    w = bpy.data.worlds.new("World_Studio")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*hex2lin("#DFDDD8"), 1)
    bg.inputs["Strength"].default_value = 0.40


# --------------------------------------------------------------------------------------
# 17. CAMERAS
# --------------------------------------------------------------------------------------
def scene_points():
    """Key corners of the model (including callout tops & portal header) for orthographic framing."""
    pts = []
    for x in (-0.35, STORE_W + 0.35):
        for y in (-1.6, STORE_D + 0.35):
            for z in (-0.25, WALL_H + 0.2):
                pts.append(Vector((x, y, z)))
    return pts


def fit_ortho(cam_obj, points, aspect, margin=1.05):
    """Centre an orthographic camera on points and set ortho_scale to fit them."""
    inv = cam_obj.matrix_world.inverted()
    loc = [inv @ p for p in points]
    xs = [p.x for p in loc]; ys = [p.y for p in loc]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    cam_obj.data.ortho_scale = max(w, h * aspect) * margin
    shift = cam_obj.matrix_world.to_3x3() @ Vector((cx, cy, 0))
    cam_obj.location = cam_obj.location + shift
    bpy.context.view_layer.update()


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def build_cameras():
    Z = "11_Cameras"
    cams = {}
    # Isometric (orthographic) - front-left, looking at the back-right corner
    cd = bpy.data.cameras.new("Cam_Isometric")
    cd.type = 'ORTHO'
    cd.clip_end = 200
    co = bpy.data.objects.new("Cam_Isometric", cd)
    COLL[Z].objects.link(co)
    co.rotation_euler = ISO_ROT
    view_dir = (Euler(ISO_ROT).to_matrix() @ Vector((0, 0, 1)))
    co.location = Vector((STORE_W / 2, STORE_D / 2, 1.0)) + view_dir * 40
    bpy.context.view_layer.update()
    fit_ortho(co, scene_points(), RES["iso"][0] / RES["iso"][1], margin=1.04)
    cams["iso"] = co
    # Top view (orthographic floor plan)
    cd = bpy.data.cameras.new("Cam_TopView")
    cd.type = 'ORTHO'
    cd.clip_end = 200
    co = bpy.data.objects.new("Cam_TopView", cd)
    COLL[Z].objects.link(co)
    co.location = (STORE_W / 2, STORE_D / 2 - 0.6, 40)
    co.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    top_pts = [Vector((x, y, 0)) for x in (-0.35, STORE_W + 0.35) for y in (-1.6, STORE_D + 0.35)]
    fit_ortho(co, top_pts, RES["top"][0] / RES["top"][1], margin=1.03)
    cams["top"] = co
    # Omnichannel close-up (perspective): kiosk + click & collect + stockroom
    cd = bpy.data.cameras.new("Cam_Omnichannel_Closeup")
    cd.type = 'PERSP'
    cd.lens = 24
    cd.clip_end = 200
    co = bpy.data.objects.new("Cam_Omnichannel_Closeup", cd)
    COLL[Z].objects.link(co)
    co.location = (5.6, 2.5, 4.9)
    look_at(co, (9.7, 6.7, 0.9))
    cams["close"] = co
    return cams


# --------------------------------------------------------------------------------------
# 18. RENDER SETTINGS
# --------------------------------------------------------------------------------------
RES = {"iso": (2400, 1500), "top": (1800, 1560), "close": (1920, 1080)}
if PREVIEW:
    RES = {k: (v[0] // 3, v[1] // 3) for k, v in RES.items()}


def setup_render(engine):
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'Filmic'
    sc.view_settings.look = 'Medium High Contrast'
    sc.view_settings.exposure = -0.35
    if engine == 'BLENDER_EEVEE':
        e = sc.eevee
        e.taa_render_samples = 16 if PREVIEW else 32
        e.use_gtao = True
        e.gtao_distance = 0.6
        e.use_bloom = True
        e.bloom_intensity = 0.025
        e.bloom_threshold = 1.4
        e.use_ssr = True
        e.use_ssr_refraction = False
        e.use_soft_shadows = True
        e.shadow_cube_size = '1024'
        e.shadow_cascade_size = '2048'
        e.light_threshold = 0.01
    else:
        cy = sc.cycles
        cy.device = 'CPU'
        cy.samples = 24 if PREVIEW else 128
        cy.use_denoising = True
        cy.max_bounces = 6


def render_view(cam_key, filename):
    sc = bpy.context.scene
    sc.camera = CAMS[cam_key]
    sc.render.resolution_x, sc.render.resolution_y = RES[cam_key]
    # Visibility per view: plan view uses flat callouts & top signage; close-up hides overhead rails
    top = cam_key == "top"
    hide_rails = cam_key in ("top", "close")
    COLL["09_Callouts_Iso"].hide_render = top
    COLL["09_Callouts_Top"].hide_render = not top
    COLL["09_Callouts_Top"].hide_viewport = not top
    for top_only_name in ("Sign_BENCH_Top", "SALE_Text_Top"):
        obj = bpy.data.objects.get(top_only_name)
        if obj:
            obj.hide_render = not top
    for o in COLL["10_Lighting"].objects:
        if o.type == 'MESH':
            o.hide_render = hide_rails
    sc.render.filepath = os.path.join(OUT_DIR, filename)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    log(f"Rendered {filename} ({sc.render.resolution_x}x{sc.render.resolution_y}) in {time.time() - t:.1f}s")


# --------------------------------------------------------------------------------------
# 19. 2D COORDINATES FOR ANNOTATIONS
# --------------------------------------------------------------------------------------
ZONE_ANCHORS = {
    "01_Entrance_Promo": ("Entrance & Promotional Display", (5.5, 2.4, 1.2)),
    "02_Merchandise": ("Merchandise Display Area", (3.6, 4.7, 1.0)),
    "03_POS_Cashier": ("Cashier / Point of Sale", (10.1, 1.8, 1.1)),
    "04_Click_And_Collect": ("Click-and-Collect Pickup Counter", (10.6, 5.9, 1.2)),
    "05_Digital_Kiosk": ("Digital Kiosk / Tablet Station", (8.2, 5.7, 1.3)),
    "06_Returns_Service": ("Returns & Customer Service Desk", (10.3, 3.8, 1.1)),
    "07_Stockroom_Fulfillment": ("Stockroom / Fulfillment (Shared Inventory)", (3.0, 8.8, 1.6)),
}


def project(cam_key, co):
    sc = bpy.context.scene
    W, H = RES[cam_key]
    v = world_to_camera_view(sc, CAMS[cam_key], Vector(co))
    return [round(v.x * W, 1), round((1 - v.y) * H, 1)]


def export_coords():
    data = {"store": "BENCH/", "size_m": [STORE_W, STORE_D], "area_m2": STORE_W * STORE_D, "views": {}}
    for key, fname in (("iso", "render_isometric.png"), ("top", "render_topview.png"),
                       ("close", "render_closeup.png")):
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y = RES[key]
        cam = CAMS[key]
        v = {"image": fname, "resolution": list(RES[key]), "zones": {}, "callouts": {}, "path": []}
        for zk, (label, co) in ZONE_ANCHORS.items():
            v["zones"][zk] = {"label": label, "px": project(key, co)}
        for n, (x, y), h, txt in CALLOUTS:
            hh = 3.36 if key == "top" else h
            v["callouts"][str(n)] = {"text": txt, "px": project(key, (x, y, hh))}
        v["path"] = [project(key, (x, y, 0.01)) for x, y in CUSTOMER_PATH]
        if cam.data.type == 'ORTHO':
            v["px_per_m"] = round(RES[key][0] / cam.data.ortho_scale, 3)
        # store outline (for scale bar / bounding)
        v["store_corners"] = [project(key, (x, y, 0)) for x, y in ((0, 0), (STORE_W, 0), (STORE_W, STORE_D), (0, STORE_D))]
        data["views"][key] = v
    with open(os.path.join(OUT_DIR, "zone_coords.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    log("Wrote zone_coords.json")


# --------------------------------------------------------------------------------------
# 20. EXPORT (.blend + .glb)
# --------------------------------------------------------------------------------------
def texts_to_mesh_copy():
    """glTF does not export FONT objects -> create mesh twins (hidden in .blend renders)."""
    dg = bpy.context.evaluated_depsgraph_get()
    twins = []
    for o in list(bpy.data.objects):
        if o.type != 'FONT':
            continue
        if o.users_collection and o.users_collection[0].name == "09_Callouts_Top":
            continue
        if o.name in ("Sign_BENCH_Top", "SALE_Text_Top"):
            continue
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        tw = bpy.data.objects.new(o.name + "_GLB", me)
        tw.matrix_world = o.matrix_world.copy()
        o.users_collection[0].objects.link(tw)
        twins.append(tw)
    return twins


def export_files():
    blend_path = os.path.join(OUT_DIR, "bench_multichannel_store.blend")
    glb_path = os.path.join(OUT_DIR, "bench_multichannel_store.glb")
    sc = bpy.context.scene
    sc.camera = CAMS["iso"]
    COLL["09_Callouts_Iso"].hide_render = False
    COLL["09_Callouts_Top"].hide_render = True
    COLL["09_Callouts_Top"].hide_viewport = True    # plan-view discs hidden while orbiting
    for top_only_name in ("Sign_BENCH_Top", "SALE_Text_Top"):
        obj = bpy.data.objects.get(top_only_name)
        if obj:
            obj.hide_render = True
            obj.hide_viewport = True
    for o in COLL["10_Lighting"].objects:
        o.hide_render = False
    bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
    log(f"Saved {blend_path}")
    twins = texts_to_mesh_copy()
    try:
        bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB', use_visible=True,
                                  export_apply=True, export_cameras=True, export_lights=False,
                                  export_yup=True)
        log(f"Exported {glb_path}")
    except Exception as ex:
        log(f"GLB export failed: {ex}")
    for tw in twins:
        bpy.data.objects.remove(tw, do_unlink=True)


# --------------------------------------------------------------------------------------
# 21. VIEWPORT NICETIES FOR THE .blend
# --------------------------------------------------------------------------------------
def configure_viewport():
    """Configure Workbench SOLID + TEXTURE/MATERIAL colors + Cavity + Shadows so the file
    opens instantaneously and orbits at 60 FPS even on integrated Intel HD Graphics."""
    cam_quat = Euler((math.radians(52), 0, math.radians(-42))).to_quaternion()
    bpy.context.scene.eevee.taa_samples = 8
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                for sp in area.spaces:
                    if sp.type == 'VIEW_3D':
                        sp.shading.type = 'SOLID'
                        sp.shading.light = 'STUDIO'
                        sp.shading.color_type = 'TEXTURE'
                        sp.shading.show_cavity = True
                        sp.shading.cavity_type = 'BOTH'
                        sp.shading.show_shadows = True
                        sp.shading.shadow_intensity = 0.30
                        sp.shading.show_specular_highlight = True
                        sp.clip_start = 0.05
                        sp.clip_end = 250.0
                        if sp.region_3d:
                            sp.region_3d.view_perspective = 'PERSP'
                            sp.region_3d.view_location = Vector((6.0, 4.4, 0.9))
                            sp.region_3d.view_distance = 18.5
                            sp.region_3d.view_rotation = cam_quat


# --------------------------------------------------------------------------------------
# MAIN
# --------------------------------------------------------------------------------------
CAMS = {}


def main():
    t0 = time.time()
    log(f"Blender {bpy.app.version_string} | preview={PREVIEW} | force_cycles={FORCE_CYCLES}")
    reset_scene()
    make_collections()
    M = build_materials()
    qr_img = make_image("IMG_QR_Code", 200, 200, paint_qr)
    kiosk_img = make_image("IMG_Kiosk_UI", 360, 640, paint_kiosk)
    pos_img = make_image("IMG_POS_UI", 480, 300, paint_pos)
    promo_img = make_image("IMG_Promo_Screen", 640, 360, paint_promo)
    qr_mat = mat_image("M_QR_Code", qr_img, emit_str=0.4)
    kiosk_mat = mat_image("M_Screen_Kiosk", kiosk_img, emit_str=1.6)
    pos_mat = mat_image("M_Screen_POS", pos_img, emit_str=1.2)
    promo_mat = mat_image("M_Screen_Promo", promo_img, emit_str=1.6)

    build_architecture(M);              log("Architecture done")
    build_entrance(M);                  log("01 Entrance & Promo done")
    build_merchandise(M, qr_mat, promo_mat); log("02 Merchandise done")
    build_pos(M, pos_mat);              log("03 POS done")
    build_click_collect(M, pos_mat);    log("04 Click & Collect done")
    build_kiosks(M, kiosk_mat, qr_mat); log("05 Digital Kiosk done")
    build_returns(M, pos_mat);          log("06 Returns done")
    build_stockroom(M);                 log("07 Stockroom done")
    build_paths(M);                     log("08 Customer path done")
    build_callouts(M);                  log("09 Callouts done")
    build_lighting(M);                  log("10 Lighting done")

    global CAMS
    CAMS = build_cameras();             log("11 Cameras done")
    bpy.context.view_layer.update()

    n_obj = len(bpy.data.objects)
    log(f"Scene objects: {n_obj}")
    for name in COLLECTION_NAMES:
        log(f"  {name:28s} {len(COLL[name].objects):4d} objects")

    engine = 'CYCLES' if FORCE_CYCLES else 'BLENDER_EEVEE'
    setup_render(engine)
    configure_viewport()
    export_coords()
    export_files()

    if not NO_RENDER:
        try:
            render_view("iso", "render_isometric.png")
            render_view("top", "render_topview.png")
            render_view("close", "render_closeup.png")
        except Exception as ex:
            if engine == 'BLENDER_EEVEE':
                log(f"EEVEE render failed ({ex}); falling back to Cycles CPU")
                setup_render('CYCLES')
                render_view("iso", "render_isometric.png")
                render_view("top", "render_topview.png")
                render_view("close", "render_closeup.png")
            else:
                raise
    log(f"ALL DONE in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
