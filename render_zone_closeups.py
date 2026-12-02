"""
render_zone_closeups.py
=======================
Opens output/bench_multichannel_store.blend (read-only — never overwrites .blend/.glb),
renders 7 unobstructed perspective close-ups (1920x1080, EEVEE 48 samples) for each
mandatory BENCH/ store zone plus a dedicated Customer Path & Fulfillment Flow base view
(2200x1400), and exports projected 2D coordinates to output/closeup_coords.json.

Run headless:
    blender --background --python render_zone_closeups.py
"""

import bpy
import json
import math
import os
import sys
import time
from mathutils import Euler, Vector
from bpy_extras.object_utils import world_to_camera_view

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(PROJECT_DIR, "output")
BLEND_PATH = os.path.join(OUT_DIR, "bench_multichannel_store.blend")

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY_KEYS = set(ARGV)  # optional filter e.g. -- 03_pos_cashier 04_click_and_collect

# Exact callout anchor coordinates from build_bench_store.py
CALLOUTS = {
    "1": {"pos": (0.95, 4.60, 2.15), "text": "QR code on shelf & table links to BENCH/ mobile app"},
    "2": {"pos": (8.20, 5.72, 2.55), "text": "Digital kiosk: full online catalog & out-of-stock orders"},
    "3": {"pos": (10.20, 6.40, 2.60), "text": "Online order pickup here (Click-and-Collect counter)"},
    "4": {"pos": (4.00, 8.95, 2.75), "text": "Shared inventory for online & in-store fulfillment"},
    "5": {"pos": (10.20, 3.80, 2.55), "text": "Buy online, return in store (BORIS) & service desk"},
    "6": {"pos": (10.10, 1.80, 2.35), "text": "App loyalty, e-wallet & digital receipts at POS"},
}

CLOSEUP_SPECS = [
    {
        "key": "01_entrance_promo",
        "zone_id": "01_Entrance_Promo",
        "filename": "closeup_01_entrance_promo.png",
        "loc": (1.6, -5.2, 3.4),
        "target": (5.0, 1.4, 1.20),
        "lens": 28.0,
        "callouts": [],
        "features": {
            "BENCH/ Portal": (5.6, -0.1, 2.65),
            "EAS Sensors": (4.7, 0.58, 1.30),
            "New Arrivals Table": (5.5, 2.95, 1.10),
            "SALE Zone": (1.6, 1.55, 0.90),
        },
    },
    {
        "key": "02_merchandise",
        "zone_id": "02_Merchandise",
        "filename": "closeup_02_merchandise.png",
        "loc": (-1.6, 0.8, 3.6),
        "target": (4.3, 5.2, 1.05),
        "lens": 28.0,
        "callouts": ["1"],
        "features": {
            "Wall Shelving + QR": (0.35, 4.6, 1.15),
            "Folding Tables + QR": (2.6, 3.8, 0.95),
            "Apparel Racks": (5.5, 5.2, 1.35),
            "BENCH/ body Wall": (6.7, 7.45, 1.85),
        },
    },
    {
        "key": "03_pos_cashier",
        "zone_id": "03_POS_Cashier",
        "filename": "closeup_03_pos_cashier.png",
        "loc": (5.6, 0.35, 3.0),
        "target": (10.35, 1.85, 1.45),
        "lens": 24.0,
        "callouts": ["6"],
        "features": {
            "POS Counter": (9.85, 1.80, 0.85),
            "Dual POS Terminals": (10.22, 1.80, 1.25),
            "Queue Stanchions": (9.12, 2.55, 0.88),
            "CASHIER / POS Sign": (11.95, 1.80, 2.65),
        },
    },
    {
        "key": "04_click_and_collect",
        "zone_id": "04_Click_And_Collect",
        "filename": "closeup_04_click_and_collect.png",
        "loc": (6.85, 3.15, 3.95),
        "target": (10.55, 6.00, 1.35),
        "lens": 24.0,
        "callouts": ["3"],
        "features": {
            "Pickup Counter": (9.90, 5.92, 0.95),
            "PICK UP HERE Mat": (9.50, 5.92, 0.02),
            "Ready Parcel Shelves": (11.65, 5.92, 1.45),
            "Stockroom Doorway": (11.10, 7.54, 1.10),
        },
    },
    {
        "key": "05_digital_kiosk",
        "zone_id": "05_Digital_Kiosk",
        "filename": "closeup_05_digital_kiosk.png",
        "loc": (5.15, 4.95, 2.55),
        "target": (8.45, 5.75, 1.38),
        "lens": 24.0,
        "callouts": ["2"],
        "features": {
            "SHOP ONLINE Kiosks": (8.12, 5.00, 1.25),
            "Scan & Order QR": (8.12, 6.45, 0.52),
            "Tablet Station": (8.15, 5.72, 1.08),
            "Click & Collect Link": (9.90, 5.92, 0.95),
        },
    },
    {
        "key": "06_returns_service",
        "zone_id": "06_Returns_Service",
        "filename": "closeup_06_returns_service.png",
        "loc": (6.25, 2.05, 2.95),
        "target": (10.55, 3.85, 1.45),
        "lens": 24.0,
        "callouts": ["5"],
        "features": {
            "Navy Returns Desk": (9.90, 3.80, 0.85),
            "Accessible Low Counter": (9.82, 3.40, 0.65),
            "Online/Store Bins": (11.45, 3.80, 0.55),
            "RETURNS & SERVICE Sign": (11.95, 3.80, 2.65),
        },
    },
    {
        "key": "07_stockroom_fulfillment",
        "zone_id": "07_Stockroom_Fulfillment",
        "filename": "closeup_07_stockroom_fulfillment.png",
        "loc": (-0.9, 6.2, 3.9),
        "target": (6.8, 8.75, 1.05),
        "lens": 24.0,
        "callouts": ["4"],
        "features": {
            "Island Inventory Racks": (3.20, 8.60, 1.20),
            "Fulfillment Packing Bench": (9.65, 8.55, 1.05),
            "SHARED INVENTORY Totes": (10.45, 9.70, 1.25),
            "Staff Flow to Pickup": (11.10, 7.60, 0.05),
        },
    },
]

PATH_WAYPOINTS = {
    "IN": (5.20, -0.75, 0.02),
    "Promo & SALE": (3.80, 1.50, 0.02),
    "Merchandise & QR": (1.20, 4.60, 0.02),
    "Digital Kiosk": (8.00, 5.72, 0.02),
    "Click & Collect": (9.50, 5.92, 0.02),
    "Returns": (9.30, 3.80, 0.02),
    "POS Checkout": (9.30, 1.80, 0.02),
    "OUT": (6.00, -0.75, 0.02),
    "Shared Stockroom": (6.80, 8.95, 0.02),
}


def log(msg):
    print(f"[CLOSEUP] {msg}", flush=True)


def hex2lin(h):
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def set_mat_color_emit(mat_name, base_hex, emit_hex, emit_str):
    mat = bpy.data.materials.get(mat_name)
    if not mat or not mat.use_nodes:
        return
    p = mat.node_tree.nodes.get("Principled BSDF")
    if not p:
        return
    p.inputs["Base Color"].default_value = (*hex2lin(base_hex), 1.0)
    p.inputs["Emission"].default_value = (*hex2lin(emit_hex), 1.0)
    p.inputs["Emission Strength"].default_value = emit_str


def orient_callouts_to_camera(cam_obj):
    """Rotate all 6 isometric billboard callouts (disc, ring, digit) to face cam_obj."""
    cam_quat = cam_obj.matrix_world.to_quaternion()
    view_dir = (cam_quat @ Vector((0, 0, 1))).normalized()
    for n_str, info in CALLOUTS.items():
        x, y, h = info["pos"]
        base = Vector((x, y, h))
        disc = bpy.data.objects.get(f"Callout_{n_str}_Disc")
        ring = bpy.data.objects.get(f"Callout_{n_str}_Ring")
        num = bpy.data.objects.get(f"Callout_{n_str}_Number")
        if disc:
            disc.rotation_mode = 'QUATERNION'
            disc.rotation_quaternion = cam_quat
            disc.location = base
        if ring:
            ring.rotation_mode = 'QUATERNION'
            ring.rotation_quaternion = cam_quat
            ring.location = base - view_dir * 0.01
        if num:
            num.rotation_mode = 'QUATERNION'
            num.rotation_quaternion = cam_quat
            num.location = base + view_dir * 0.03


def create_persp_camera(name, loc, target, lens=28.0):
    cd = bpy.data.cameras.new(name)
    cd.type = 'PERSP'
    cd.lens = lens
    cd.clip_start = 0.05
    cd.clip_end = 200.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(co)
    co.location = Vector(loc)
    d = Vector(target) - co.location
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return co


def fit_ortho(cam_obj, points, aspect, margin=1.06):
    inv = cam_obj.matrix_world.inverted()
    loc = [inv @ p for p in points]
    xs = [p.x for p in loc]
    ys = [p.y for p in loc]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    cam_obj.data.ortho_scale = max(w, h * aspect) * margin
    shift = cam_obj.matrix_world.to_3x3() @ Vector((cx, cy, 0))
    cam_obj.location = cam_obj.location + shift
    bpy.context.view_layer.update()


def project_px(cam_obj, co, res_x, res_y):
    sc = bpy.context.scene
    v = world_to_camera_view(sc, cam_obj, Vector(co))
    return [round(v.x * res_x, 1), round((1.0 - v.y) * res_y, 1)]


def setup_eevee(res_x, res_y, samples=48, exposure=-0.30, bloom_int=0.025):
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.view_settings.view_transform = 'Filmic'
    sc.view_settings.look = 'Medium High Contrast'
    sc.view_settings.exposure = exposure
    e = sc.eevee
    e.taa_render_samples = samples
    e.use_gtao = True
    e.gtao_distance = 0.6
    e.use_bloom = True
    e.bloom_intensity = bloom_int
    e.bloom_threshold = 1.2
    e.use_ssr = True
    e.use_ssr_refraction = False
    e.use_soft_shadows = True
    e.shadow_cube_size = '1024'
    e.shadow_cascade_size = '2048'


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    log(f"Opened {BLEND_PATH} (read-only)")

    # Keep top-only helpers hidden in perspective close-ups & semi-iso path view
    for coll_name, hide in (("09_Callouts_Iso", False), ("09_Callouts_Top", True)):
        c = bpy.data.collections.get(coll_name)
        if c:
            c.hide_render = hide
            c.hide_viewport = hide
    for name in ("Sign_BENCH_Top", "SALE_Text_Top"):
        o = bpy.data.objects.get(name)
        if o:
            o.hide_render = True

    # Hide ceiling track rail meshes so interior close-ups are completely unobstructed
    light_coll = bpy.data.collections.get("10_Lighting")
    if light_coll:
        for o in light_coll.objects:
            if o.type == 'MESH':
                o.hide_render = True

    # Make Customer Path & Staff Fulfillment Flow vivid and crisp in all renders
    set_mat_color_emit("M_Customer_Path_Yellow", "#FFA800", "#FFB300", 0.9)
    set_mat_color_emit("M_Staff_Fulfillment_Path_Cyan", "#00A8F0", "#00B8FF", 0.9)

    setup_eevee(1920, 1080, samples=48, exposure=-0.30, bloom_int=0.025)
    sc = bpy.context.scene

    coords_file = os.path.join(OUT_DIR, "closeup_coords.json")
    if ONLY_KEYS and os.path.exists(coords_file):
        with open(coords_file, "r", encoding="utf-8") as f:
            coords_export = json.load(f)
    else:
        coords_export = {"closeups": {}, "customer_path_view": {}}

    # ------------------------------------------------------------------
    # 1. Render 7 Zone Close-Ups (1920x1080)
    # ------------------------------------------------------------------
    for spec in CLOSEUP_SPECS:
        if ONLY_KEYS and spec["key"] not in ONLY_KEYS:
            continue
        cam = create_persp_camera(f"Cam_CU_{spec['key']}", spec["loc"], spec["target"], spec["lens"])
        sc.camera = cam
        bpy.context.view_layer.update()
        orient_callouts_to_camera(cam)
        bpy.context.view_layer.update()

        out_file = os.path.join(OUT_DIR, spec["filename"])
        sc.render.filepath = out_file
        ts = time.time()
        bpy.ops.render.render(write_still=True)
        log(f"Rendered {spec['filename']} in {time.time() - ts:.1f}s")

        c_coords = {}
        for cid in spec["callouts"]:
            c_coords[cid] = {
                "px": project_px(cam, CALLOUTS[cid]["pos"], 1920, 1080),
                "text": CALLOUTS[cid]["text"],
            }
        f_coords = {fname: project_px(cam, fpos, 1920, 1080) for fname, fpos in spec["features"].items()}
        coords_export["closeups"][spec["key"]] = {
            "zone_id": spec["zone_id"],
            "image": spec["filename"],
            "resolution": [1920, 1080],
            "callouts": c_coords,
            "features": f_coords,
        }

    # ------------------------------------------------------------------
    # 2. Render Dedicated Customer Path Highlight View (2200x1400)
    # ------------------------------------------------------------------
    if not ONLY_KEYS or "customer_path" in ONLY_KEYS:
        # Slightly dim store lights & world so glowing yellow/cyan paths pop dramatically
        for obj in bpy.data.objects:
            if obj.type == 'LIGHT':
                obj.data.energy *= 0.40
        if sc.world and sc.world.use_nodes:
            bg = sc.world.node_tree.nodes.get("Background")
            if bg:
                bg.inputs["Strength"].default_value *= 0.40

        set_mat_color_emit("M_Customer_Path_Yellow", "#FFBE00", "#FFC400", 3.6)
        set_mat_color_emit("M_Staff_Fulfillment_Path_Cyan", "#00CCFF", "#00D4FF", 3.6)
        setup_eevee(2200, 1400, samples=32, exposure=-0.55, bloom_int=0.045)

        cd_path = bpy.data.cameras.new("Cam_CustomerPath_Hero")
        cd_path.type = 'ORTHO'
        cd_path.clip_end = 200.0
        cam_path = bpy.data.objects.new("Cam_CustomerPath_Hero", cd_path)
        sc.collection.objects.link(cam_path)
        rot_path = (math.radians(26), 0, math.radians(-38))
        cam_path.rotation_euler = rot_path
        vdir = Euler(rot_path).to_matrix() @ Vector((0, 0, 1))
        cam_path.location = Vector((6.0, 4.6, 0.8)) + vdir * 42.0
        bpy.context.view_layer.update()

        store_pts = [
            Vector((x, y, z))
            for x in (-0.35, 12.35)
            for y in (-1.6, 10.35)
            for z in (-0.25, 3.3)
        ]
        fit_ortho(cam_path, store_pts, 2200.0 / 1400.0, margin=1.05)

        sc.camera = cam_path
        orient_callouts_to_camera(cam_path)
        bpy.context.view_layer.update()

        path_img = os.path.join(OUT_DIR, "render_customer_path_base.png")
        sc.render.filepath = path_img
        ts = time.time()
        bpy.ops.render.render(write_still=True)
        log(f"Rendered render_customer_path_base.png in {time.time() - ts:.1f}s")

        coords_export["customer_path_view"] = {
            "image": "render_customer_path_base.png",
            "resolution": [2200, 1400],
            "waypoints": {k: project_px(cam_path, v, 2200, 1400) for k, v in PATH_WAYPOINTS.items()},
            "callouts": {
                cid: {"px": project_px(cam_path, info["pos"], 2200, 1400), "text": info["text"]}
                for cid, info in CALLOUTS.items()
            },
        }

    with open(coords_file, "w", encoding="utf-8") as f:
        json.dump(coords_export, f, indent=2)
    log(f"Saved {coords_file} | Total elapsed: {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
