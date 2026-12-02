"""
render_turntable_video.py
=========================
Opens output/bench_multichannel_store.blend (read-only — never overwrites .blend),
animates a smooth 360-degree isometric orbit (0s - 7s, frames 1..210) followed by
a smooth transition up to a centered top-down floor plan view (7s - 10s, frames
210..300) and a 1-second hold (10s - 11s, frames 300..330), and outputs:
    output/bench_store_turntable.mp4  (1280x720, 30 fps, H.264 MP4)

Run headless:
    blender --background --python render_turntable_video.py
"""

import bpy
import math
import os
import time
from mathutils import Vector

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(PROJECT_DIR, "output")
BLEND_PATH = os.path.join(OUT_DIR, "bench_multichannel_store.blend")
MP4_PATH = os.path.join(OUT_DIR, "bench_store_turntable.mp4")

CALLOUT_POS = {
    "1": (0.95, 4.60, 2.15),
    "2": (8.20, 5.72, 2.55),
    "3": (10.20, 6.40, 2.60),
    "4": (4.00, 8.95, 2.75),
    "5": (10.20, 3.80, 2.55),
    "6": (10.10, 1.80, 2.35),
}


def log(msg):
    print(f"[VIDEO] {msg}", flush=True)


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


def set_smooth_keyframe(action, data_path, index, frame, value, interp='BEZIER'):
    fc = action.fcurves.find(data_path, index=index)
    if fc is None:
        fc = action.fcurves.new(data_path, index=index)
    kp = fc.keyframe_points.insert(frame, value)
    kp.interpolation = interp
    kp.handle_left_type = 'AUTO_CLAMPED'
    kp.handle_right_type = 'AUTO_CLAMPED'


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    log(f"Opened {BLEND_PATH} (read-only)")

    sc = bpy.context.scene

    # Enhance Customer Path & Staff Fulfillment Flow so arrows remain vivid at 720p
    set_mat_color_emit("M_Customer_Path_Yellow", "#FFB000", "#FFB800", 1.2)
    set_mat_color_emit("M_Staff_Fulfillment_Path_Cyan", "#00B4FF", "#00C0FF", 1.2)

    # Optimized 2-Sun + Studio World lighting rig (~4s/frame in EEVEE)
    for obj in list(bpy.data.objects):
        if obj.type == 'LIGHT' and obj.name != "Sun_Key":
            obj.hide_render = True
    sun_key = bpy.data.objects.get("Sun_Key")
    if sun_key:
        sun_key.data.energy = 2.4
        sun_key.data.angle = math.radians(10)

    fill_data = bpy.data.lights.new("Sun_Fill_Turntable", 'SUN')
    fill_data.energy = 0.85
    fill_data.color = (0.94, 0.97, 1.0)
    fill_data.use_shadow = False
    fill_obj = bpy.data.objects.new("Sun_Fill_Turntable", fill_data)
    fill_obj.rotation_euler = (math.radians(-35), math.radians(18), math.radians(145))
    sc.collection.objects.link(fill_obj)

    if sc.world and sc.world.use_nodes:
        bg = sc.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Strength"].default_value = 0.80

    # EEVEE settings (1280x720, 30 fps, 16 samples, crisp bloom + GTAO)
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'Filmic'
    sc.view_settings.look = 'Medium High Contrast'
    sc.view_settings.exposure = -0.15

    e = sc.eevee
    e.taa_render_samples = 16
    e.use_gtao = True
    e.gtao_distance = 0.6
    e.use_bloom = True
    e.bloom_intensity = 0.028
    e.bloom_threshold = 1.2
    e.use_ssr = False
    e.use_soft_shadows = True
    e.shadow_cascade_size = '1024'

    # FFmpeg H.264 MP4 direct output
    sc.render.image_settings.file_format = 'FFMPEG'
    sc.render.ffmpeg.format = 'MPEG4'
    sc.render.ffmpeg.codec = 'H264'
    sc.render.ffmpeg.constant_rate_factor = 'PERC_LOSSLESS'
    sc.render.ffmpeg.ffmpeg_preset = 'GOOD'
    sc.render.ffmpeg.gopsize = 12
    sc.render.fps = 30
    sc.frame_start = 1
    sc.frame_end = 330   # 11.0 seconds @ 30 fps
    sc.render.filepath = MP4_PATH

    # Build Empty Pivot -> PitchArm -> Orthographic Turntable Camera
    pivot = bpy.data.objects.new("Turntable_Pivot", None)
    pivot.empty_display_type = 'PLAIN_AXES'
    pivot.location = Vector((6.0, 4.6, 0.6))
    pivot.rotation_euler = (0.0, 0.0, math.radians(-45))
    sc.collection.objects.link(pivot)

    pitch = bpy.data.objects.new("Turntable_PitchArm", None)
    pitch.empty_display_type = 'PLAIN_AXES'
    pitch.parent = pivot
    pitch.rotation_euler = (math.radians(38), 0.0, 0.0)
    sc.collection.objects.link(pitch)

    cd = bpy.data.cameras.new("Cam_Turntable")
    cd.type = 'ORTHO'
    cd.ortho_scale = 19.2
    cd.clip_start = 0.1
    cd.clip_end = 200.0
    cam = bpy.data.objects.new("Cam_Turntable", cd)
    cam.parent = pitch
    cam.location = Vector((0.0, 0.0, 45.0))
    cam.rotation_euler = (0.0, 0.0, 0.0)
    sc.collection.objects.link(cam)
    sc.camera = cam

    # Animation curves:
    # Phase A (frames 1..210, 0s..7s): smooth 360-deg isometric orbit
    # Phase B (frames 210..300, 7s..10s): smooth transition to aligned top-down plan
    # Hold   (frames 300..330, 10s..11s): steady top-down floor plan
    pivot.animation_data_create()
    pivot.animation_data.action = bpy.data.actions.new("Turntable_Pivot_Action")
    pa = pivot.animation_data.action

    # Linear/smooth yaw during orbit, easing smoothly to 0 deg (-360 deg) at frame 300
    set_smooth_keyframe(pa, "rotation_euler", 2, 1, math.radians(-45), 'LINEAR')
    set_smooth_keyframe(pa, "rotation_euler", 2, 210, math.radians(-405), 'BEZIER')
    set_smooth_keyframe(pa, "rotation_euler", 2, 300, math.radians(-360), 'BEZIER')
    set_smooth_keyframe(pa, "rotation_euler", 2, 330, math.radians(-360), 'CONSTANT')

    set_smooth_keyframe(pa, "location", 0, 1, 6.0, 'CONSTANT')
    set_smooth_keyframe(pa, "location", 1, 1, 4.6, 'CONSTANT')
    set_smooth_keyframe(pa, "location", 2, 1, 0.6, 'CONSTANT')
    set_smooth_keyframe(pa, "location", 1, 210, 4.6, 'BEZIER')
    set_smooth_keyframe(pa, "location", 2, 210, 0.6, 'BEZIER')
    set_smooth_keyframe(pa, "location", 1, 300, 4.4, 'BEZIER')
    set_smooth_keyframe(pa, "location", 2, 300, 0.0, 'BEZIER')
    set_smooth_keyframe(pa, "location", 1, 330, 4.4, 'CONSTANT')
    set_smooth_keyframe(pa, "location", 2, 330, 0.0, 'CONSTANT')

    pitch.animation_data_create()
    pitch.animation_data.action = bpy.data.actions.new("Turntable_Pitch_Action")
    xa = pitch.animation_data.action
    set_smooth_keyframe(xa, "rotation_euler", 0, 1, math.radians(38), 'CONSTANT')
    set_smooth_keyframe(xa, "rotation_euler", 0, 210, math.radians(38), 'BEZIER')
    set_smooth_keyframe(xa, "rotation_euler", 0, 300, 0.0, 'BEZIER')
    set_smooth_keyframe(xa, "rotation_euler", 0, 330, 0.0, 'CONSTANT')

    cd.animation_data_create()
    cd.animation_data.action = bpy.data.actions.new("Cam_Turntable_Action")
    ca = cd.animation_data.action
    set_smooth_keyframe(ca, "ortho_scale", 0, 1, 19.2, 'CONSTANT')
    set_smooth_keyframe(ca, "ortho_scale", 0, 210, 19.2, 'BEZIER')
    set_smooth_keyframe(ca, "ortho_scale", 0, 300, 22.2, 'BEZIER')
    set_smooth_keyframe(ca, "ortho_scale", 0, 330, 22.2, 'CONSTANT')

    # Keep Callouts_Iso visible and facing camera; hide Callouts_Top until needed
    c_iso = bpy.data.collections.get("09_Callouts_Iso")
    c_top = bpy.data.collections.get("09_Callouts_Top")
    if c_iso:
        c_iso.hide_render = False
    if c_top:
        c_top.hide_render = True

    light_meshes = [o for o in bpy.data.collections.get("10_Lighting").objects if o.type == 'MESH']
    sign_top = bpy.data.objects.get("Sign_BENCH_Top")
    sale_top = bpy.data.objects.get("SALE_Text_Top")

    def on_frame_change(scene):
        f = scene.frame_current
        # Hide ceiling track rails as soon as Phase B begins rising to top-down
        hide_rails = f >= 210
        for lm in light_meshes:
            lm.hide_render = hide_rails
        show_top_txt = f >= 255
        if sign_top:
            sign_top.hide_render = not show_top_txt
        if sale_top:
            sale_top.hide_render = not show_top_txt

        # Orient 3D numbered callout discs to face Cam_Turntable smoothly
        bpy.context.view_layer.update()
        cam_quat = cam.matrix_world.to_quaternion()
        view_dir = (cam_quat @ Vector((0, 0, 1))).normalized()
        for n_str, (x, y, h) in CALLOUT_POS.items():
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

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(on_frame_change)

    log(f"Starting MP4 animation render (frames 1..330 @ 1280x720 30fps) -> {MP4_PATH}")
    bpy.ops.render.render(animation=True)
    size_mb = os.path.getsize(MP4_PATH) / (1024 * 1024)
    log(f"VIDEO_DONE {MP4_PATH} | Size: {size_mb:.2f} MB | Elapsed: {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
