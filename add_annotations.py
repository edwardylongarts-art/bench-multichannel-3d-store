"""
add_annotations.py
==================
Composes presentation-grade annotated layout boards for BENCH/ from the
Blender renders and output/zone_coords.json using Pillow.

Outputs:
  * output/final_isometric_layout.png
  * output/final_topview_floorplan.png
  * output/final_closeup_omnichannel.png
"""

import json
import os
from PIL import Image, ImageDraw, ImageFont

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(PROJECT_DIR, "output")

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
if not os.path.exists(FONT_BOLD):
    FONT_BOLD = r"C:\Windows\Fonts\arialbd.ttf"
    FONT_REG = r"C:\Windows\Fonts\arial.ttf"

# Palette
BG_CANVAS = (245, 244, 241)
HEADER_BG = (24, 28, 36)
BENCH_RED = (200, 16, 46)
BENCH_CYAN = (60, 232, 255)
NAVY = (31, 42, 68)
TEAL = (0, 150, 150)
YELLOW = (255, 196, 0)
STAFF_CYAN = (0, 180, 245)
CARD_BG = (255, 255, 255)
CARD_BORDER = (212, 214, 220)
TEXT_DARK = (26, 30, 38)
TEXT_MUTED = (95, 102, 114)
CALLOUT_RED = (227, 11, 44)

ZONE_SPECS = {
    "01_Entrance_Promo": {
        "title": "Entrance & Promotional Display",
        "accent": BENCH_RED,
    },
    "02_Merchandise": {
        "title": "Merchandise Display Area (Shelves, Racks & Tables)",
        "accent": (45, 52, 64),
    },
    "03_POS_Cashier": {
        "title": "Cashier / Point of Sale (POS)",
        "accent": BENCH_RED,
    },
    "04_Click_And_Collect": {
        "title": "Online Order Pickup (Click-and-Collect) Counter",
        "accent": TEAL,
    },
    "05_Digital_Kiosk": {
        "title": "Digital Kiosk / Tablet Station",
        "accent": (0, 145, 200),
    },
    "06_Returns_Service": {
        "title": "Returns & Customer Service Desk",
        "accent": NAVY,
    },
    "07_Stockroom_Fulfillment": {
        "title": "Stockroom / Fulfillment Area (Shared Inventory)",
        "accent": (90, 96, 106),
    },
}

CALLOUT_LEGEND = [
    ("1", "QR code on shelf & table links to BENCH/ mobile app"),
    ("2", "Digital kiosk: browse full online catalog & order out-of-stock items"),
    ("3", "Online order pickup here (Click-and-Collect counter)"),
    ("4", "Shared inventory used for both store & online orders"),
    ("5", "Buy Online, Return In-Store (BORIS) & customer service desk"),
    ("6", "Omnichannel POS: app loyalty points, e-wallet & digital receipts"),
]


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)


def wrap_text(draw, text, fnt, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), cand, font=fnt)
        if bbox[2] - bbox[0] <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_rounded_box(draw, xy, radius, fill, outline=None, width=2):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def draw_header(draw, canvas_w, header_h, subtitle, scale_note):
    draw.rectangle([0, 0, canvas_w, header_h], fill=HEADER_BG)
    # Left red brand strip
    draw.rectangle([0, 0, 16, header_h], fill=BENCH_RED)
    f_title = font(42, bold=True)
    f_sub = font(24, bold=False)
    f_badge = font(22, bold=True)

    # BENCH/ mark + title
    draw.text((46, 22), "BENCH/", font=f_title, fill=BENCH_CYAN)
    bench_w = draw.textbbox((0, 0), "BENCH/", font=f_title)[2]
    draw.text((46 + bench_w + 14, 22), "– Multichannel 3D Store Layout", font=f_title, fill=(255, 255, 255))
    draw.text((48, 76), subtitle, font=f_sub, fill=(195, 203, 216))

    # Scale & area pill on top-right
    bw = draw.textbbox((0, 0), scale_note, font=f_badge)[2] + 44
    bx1 = canvas_w - 36
    bx0 = bx1 - bw
    draw_rounded_box(draw, [bx0, 34, bx1, header_h - 34], radius=12, fill=BENCH_RED)
    draw.text((bx0 + 22, 46), scale_note, font=f_badge, fill=(255, 255, 255))


def draw_legend_panel(draw, x0, y0, x1, y1, view_key, px_per_m_canvas=None):
    draw_rounded_box(draw, [x0, y0, x1, y1], radius=16, fill=CARD_BG, outline=CARD_BORDER, width=2)
    pad = 28
    inner_w = (x1 - x0) - 2 * pad
    cy = y0 + pad

    f_sec = font(21, bold=True)
    f_item = font(18, bold=False)
    f_item_b = font(18, bold=True)
    f_small = font(16, bold=False)

    # Section 1: Numbered Callouts
    draw.text((x0 + pad, cy), "NUMBERED CALLOUTS", font=f_sec, fill=BENCH_RED)
    cy += 28
    draw.text((x0 + pad, cy), "Physical ↔ Digital Channel Connections", font=f_small, fill=TEXT_MUTED)
    cy += 34
    draw.line([x0 + pad, cy, x1 - pad, cy], fill=CARD_BORDER, width=2)
    cy += 18

    for num, desc in CALLOUT_LEGEND:
        r = 16
        cx = x0 + pad + r
        draw.ellipse([cx - r, cy + 2, cx + r, cy + 2 + 2 * r], fill=CALLOUT_RED, outline=(255, 255, 255), width=2)
        nb = draw.textbbox((0, 0), num, font=f_item_b)
        nw, nh = nb[2] - nb[0], nb[3] - nb[1]
        draw.text((cx - nw / 2, cy + 2 + r - nh / 2 - 2), num, font=f_item_b, fill=(255, 255, 255))

        lines = wrap_text(draw, desc, f_item, inner_w - 48)
        ly = cy
        for line in lines:
            draw.text((x0 + pad + 44, ly), line, font=f_item, fill=TEXT_DARK)
            ly += 24
        cy = max(cy + 40, ly + 12)

    cy += 10
    draw.line([x0 + pad, cy, x1 - pad, cy], fill=CARD_BORDER, width=2)
    cy += 22

    # Section 2: Circulation & Zone Key
    draw.text((x0 + pad, cy), "CIRCULATION & ZONE KEY", font=f_sec, fill=NAVY)
    cy += 34

    # Yellow Customer Path swatch
    sy = cy + 11
    draw.line([x0 + pad, sy, x0 + pad + 44, sy], fill=YELLOW, width=6)
    draw.polygon([(x0 + pad + 52, sy), (x0 + pad + 38, sy - 7), (x0 + pad + 38, sy + 7)], fill=YELLOW)
    draw.text((x0 + pad + 64, cy), "Customer Path (Entrance → Exit)", font=f_item, fill=TEXT_DARK)
    cy += 34

    # Cyan dashed Staff Fulfillment Flow swatch
    sy = cy + 11
    for dx in (0, 18, 36):
        draw.line([x0 + pad + dx, sy, x0 + pad + dx + 11, sy], fill=STAFF_CYAN, width=5)
    draw.text((x0 + pad + 64, cy), "Staff Fulfillment Flow (Stockroom → Pickup)", font=f_item, fill=TEXT_DARK)
    cy += 42

    # Zone color badges
    zone_swatches = [
        (BENCH_RED, "BENCH/ Portal, Promo, SALE & Cashier"),
        (TEAL, "Online Order Pickup (Click-and-Collect)"),
        ((0, 145, 200), "Digital Kiosk & QR Touchpoints"),
        (NAVY, "Returns (BORIS) & Customer Service"),
        ((90, 96, 106), "Stockroom / Shared Inventory"),
    ]
    for col, lbl in zone_swatches:
        draw_rounded_box(draw, [x0 + pad, cy + 3, x0 + pad + 24, cy + 23], radius=4, fill=col)
        draw.text((x0 + pad + 36, cy), lbl, font=f_small, fill=TEXT_DARK)
        cy += 30

    cy += 8
    # Floor finishes
    floor_swatches = [
        ((176, 122, 72), "Warm Oak (Merchandise)"),
        ((226, 222, 215), "Light Terrazzo (Main Walkway)"),
        ((169, 167, 162), "Concrete (Stockroom)"),
    ]
    draw.text((x0 + pad, cy), "Floor Finishes:", font=f_small, fill=TEXT_MUTED)
    cy += 26
    for col, lbl in floor_swatches:
        draw.rectangle([x0 + pad, cy + 3, x0 + pad + 20, cy + 19], fill=col, outline=(120, 120, 120), width=1)
        draw.text((x0 + pad + 30, cy), lbl, font=f_small, fill=TEXT_DARK)
        cy += 26

    # Section 3: Graphical Scale Bar
    cy = max(cy + 16, y1 - 140)
    draw.line([x0 + pad, cy, x1 - pad, cy], fill=CARD_BORDER, width=2)
    cy += 18
    draw.text((x0 + pad, cy), "SCALE & DIMENSIONS", font=f_sec, fill=NAVY)
    cy += 30
    draw.text((x0 + pad, cy), "Store Footprint: 12.0 m × 10.0 m (120 m²)", font=f_item_b, fill=TEXT_DARK)
    cy += 32

    if px_per_m_canvas and view_key == "top":
        bar_m = 5.0
        bar_px = int(round(bar_m * px_per_m_canvas))
        bar_px = min(bar_px, inner_w - 40)
        seg = bar_px / 5.0
        bx0 = x0 + pad
        for i in range(5):
            sx0 = int(round(bx0 + i * seg))
            sx1 = int(round(bx0 + (i + 1) * seg))
            fill_c = TEXT_DARK if i % 2 == 0 else (255, 255, 255)
            draw.rectangle([sx0, cy, sx1, cy + 12], fill=fill_c, outline=TEXT_DARK, width=1)
        for m_val in (0, 1, 2, 3, 4, 5):
            tx = int(round(bx0 + m_val * seg))
            draw.text((tx - 6, cy + 16), f"{m_val}m", font=f_small, fill=TEXT_MUTED)
    else:
        draw.text((x0 + pad, cy), "Orthographic scale model (1 unit = 1 metre)", font=f_small, fill=TEXT_MUTED)


def make_label_box(draw, slot_xy, title, accent, align="left", max_w=340):
    f_lbl = font(19, bold=True)
    lines = wrap_text(draw, title, f_lbl, max_w - 28)
    line_h = 24
    tw = max(draw.textbbox((0, 0), ln, font=f_lbl)[2] for ln in lines)
    bw = tw + 30
    bh = len(lines) * line_h + 18
    x, y = slot_xy
    if align == "right":
        x0, x1 = x - bw, x
    elif align == "center":
        x0, x1 = x - bw // 2, x + bw // 2
    else:
        x0, x1 = x, x + bw
    y0, y1 = y - bh // 2, y + bh // 2
    return [int(x0), int(y0), int(x1), int(y1)], lines, f_lbl


def resolve_collisions(boxes_info, bounds):
    """Nudge boxes vertically inside bounds [bx0, by0, bx1, by1] so none overlap."""
    bx0, by0, bx1, by1 = bounds
    # Sort by vertical center
    order = sorted(range(len(boxes_info)), key=lambda i: (boxes_info[i]["box"][1] + boxes_info[i]["box"][3]) / 2)
    for idx in range(len(order)):
        i = order[idx]
        x0, y0, x1, y1 = boxes_info[i]["box"]
        # Clamp inside bounds
        if x0 < bx0:
            dx = bx0 - x0; x0 += dx; x1 += dx
        if x1 > bx1:
            dx = bx1 - x1; x0 += dx; x1 += dx
        if y0 < by0:
            dy = by0 - y0; y0 += dy; y1 += dy
        if y1 > by1:
            dy = by1 - y1; y0 += dy; y1 += dy
        boxes_info[i]["box"] = [x0, y0, x1, y1]
        for prev in range(idx):
            j = order[prev]
            px0, py0, px1, py1 = boxes_info[j]["box"]
            # Check AABB overlap with 12 px padding
            if not (x1 + 10 < px0 or x0 - 10 > px1 or y1 + 10 < py0 or y0 - 10 > py1):
                shift = (py1 + 14) - y0
                y0 += shift
                y1 += shift
                if y1 > by1:
                    y1 = by1
                    y0 = y1 - (boxes_info[i]["box"][3] - boxes_info[i]["box"][1])
                boxes_info[i]["box"] = [x0, y0, x1, y1]


def draw_label_with_leader(draw, box, lines, f_lbl, accent, target_xy):
    x0, y0, x1, y1 = box
    tx, ty = target_xy
    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2

    # Choose attachment point on box edge closest to target
    if tx < x0:
        ax, ay = x0, min(max(ty, y0 + 14), y1 - 14)
        elbow = (x0 - 24, ay)
    elif tx > x1:
        ax, ay = x1, min(max(ty, y0 + 14), y1 - 14)
        elbow = (x1 + 24, ay)
    elif ty < y0:
        ax, ay = min(max(tx, x0 + 20), x1 - 20), y0
        elbow = (ax, y0 - 22)
    else:
        ax, ay = min(max(tx, x0 + 20), x1 - 20), y1
        elbow = (ax, y1 + 22)

    # White halo behind leader line for crisp contrast
    pts = [(ax, ay), elbow, (tx, ty)]
    draw.line(pts, fill=(255, 255, 255), width=6, joint="curve")
    draw.line(pts, fill=accent, width=3, joint="curve")
    # Anchor dot on 3D target
    draw.ellipse([tx - 8, ty - 8, tx + 8, ty + 8], fill=accent, outline=(255, 255, 255), width=3)

    # Card shadow + card
    draw_rounded_box(draw, [x0 + 3, y0 + 4, x1 + 3, y1 + 4], radius=10, fill=(210, 212, 218))
    draw_rounded_box(draw, [x0, y0, x1, y1], radius=10, fill=(255, 255, 255), outline=accent, width=3)
    # Left accent stripe inside card
    draw_rounded_box(draw, [x0 + 2, y0 + 2, x0 + 10, y1 - 2], radius=4, fill=accent)

    ly = y0 + 9
    for ln in lines:
        draw.text((x0 + 18, ly), ln, font=f_lbl, fill=TEXT_DARK)
        ly += 24


def draw_callout_badges(draw, callouts, map_pt, src_size, radius_px):
    src_w, src_h = src_size
    r = radius_px
    f_num = font(max(18, int(round(r * 1.15))), bold=True)
    for num, cdata in sorted(callouts.items(), key=lambda kv: int(kv[0])):
        raw_x, raw_y = cdata["px"]
        if not (20 <= raw_x <= src_w - 20 and 20 <= raw_y <= src_h - 20):
            continue
        cx, cy = map_pt((raw_x, raw_y))
        draw.ellipse([cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2], fill=(255, 255, 255))
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CALLOUT_RED, outline=(255, 255, 255), width=3)
        nb = draw.textbbox((0, 0), num, font=f_num)
        nw, nh = nb[2] - nb[0], nb[3] - nb[1]
        draw.text((cx - nw / 2, cy - nh / 2 - 3), num, font=f_num, fill=(255, 255, 255))


def compose_board(view_key, coords_data, out_name, canvas_size, subtitle, slot_layout,
                    draw_badges=True, visible_zones=None):
    v = coords_data["views"][view_key]
    img_path = os.path.join(OUT_DIR, v["image"])
    src = Image.open(img_path).convert("RGB")
    CW, CH = canvas_size
    HEADER_H = 122
    LEGEND_W = 540
    PAD_OUT = 28

    # Viewport area on the left (contains margins around render so labels never obscure store)
    vp_x0, vp_y0 = PAD_OUT, HEADER_H + PAD_OUT
    vp_x1, vp_y1 = CW - LEGEND_W - 2 * PAD_OUT, CH - PAD_OUT
    vp_w, vp_h = vp_x1 - vp_x0, vp_y1 - vp_y0

    # Inner margins inside viewport for callout label cards
    m_l, m_r, m_t, m_b = slot_layout["margins"]
    avail_w = vp_w - m_l - m_r
    avail_h = vp_h - m_t - m_b
    scale = min(avail_w / src.width, avail_h / src.height)
    rw, rh = int(round(src.width * scale)), int(round(src.height * scale))
    rx0 = vp_x0 + m_l + (avail_w - rw) // 2
    ry0 = vp_y0 + m_t + (avail_h - rh) // 2

    canvas = Image.new("RGB", (CW, CH), BG_CANVAS)
    draw = ImageDraw.Draw(canvas)

    draw_header(draw, CW, HEADER_H, subtitle, "Approximate Floor Area: 12m × 10m (120 m²)")

    # Frame card behind viewport
    draw_rounded_box(draw, [vp_x0, vp_y0, vp_x1, vp_y1], radius=16, fill=(235, 233, 229),
                     outline=CARD_BORDER, width=2)
    resized = src.resize((rw, rh), Image.Resampling.LANCZOS)
    canvas.paste(resized, (rx0, ry0))
    draw.rectangle([rx0, ry0, rx0 + rw, ry0 + rh], outline=(205, 203, 198), width=2)

    def map_pt(px):
        return (rx0 + px[0] * scale, ry0 + px[1] * scale)

    # Crisp vector callout badges sized to cover the 3D disc cleanly
    if draw_badges:
        if view_key == "iso":
            badge_r = max(20, int(round(0.27 * v.get("px_per_m", 95) * scale)))
        elif view_key == "top":
            badge_r = max(24, int(round(0.31 * v.get("px_per_m", 110) * scale)))
        else:
            badge_r = 24
        draw_callout_badges(draw, v["callouts"], map_pt, src.size, badge_r)

    # Build zone label boxes in pre-allocated non-overlapping margin slots
    zones_to_label = visible_zones or list(ZONE_SPECS.keys())
    target_overrides = slot_layout.get("target_overrides", {})
    boxes_info = []
    for zk in zones_to_label:
        spec = ZONE_SPECS[zk]
        slot = slot_layout["slots"][zk]
        # slot = (frac_x, frac_y, align, max_w) inside viewport [vp_x0..vp_x1, vp_y0..vp_y1]
        sx = vp_x0 + slot[0] * vp_w
        sy = vp_y0 + slot[1] * vp_h
        box, lines, f_lbl = make_label_box(draw, (sx, sy), spec["title"], spec["accent"],
                                           align=slot[2], max_w=slot[3])
        raw_target = target_overrides.get(zk, v["zones"][zk]["px"])
        boxes_info.append({
            "zk": zk,
            "box": box,
            "lines": lines,
            "font": f_lbl,
            "accent": spec["accent"],
            "target": map_pt(raw_target),
        })

    resolve_collisions(boxes_info, (vp_x0 + 12, vp_y0 + 12, vp_x1 - 12, vp_y1 - 12))
    for item in boxes_info:
        draw_label_with_leader(draw, item["box"], item["lines"], item["font"], item["accent"], item["target"])

    # Legend panel on right
    px_per_m_canvas = v.get("px_per_m", 0) * scale if "px_per_m" in v else None
    draw_legend_panel(draw, CW - LEGEND_W - PAD_OUT, vp_y0, CW - PAD_OUT, vp_y1, view_key, px_per_m_canvas)

    out_path = os.path.join(OUT_DIR, out_name)
    canvas.save(out_path, "PNG", optimize=True)
    print(f"[ANNOTATE] Wrote {out_path} ({CW}x{CH})", flush=True)


def main():
    with open(os.path.join(OUT_DIR, "zone_coords.json"), "r", encoding="utf-8") as f:
        coords = json.load(f)

    # 1. Isometric Cutaway Board (3100 x 1750)
    iso_layout = {
        "margins": (290, 290, 95, 110),
        "slots": {
            "07_Stockroom_Fulfillment": (0.02, 0.18, "left", 310),
            "02_Merchandise":           (0.02, 0.56, "left", 300),
            "01_Entrance_Promo":        (0.28, 0.93, "center", 360),
            "05_Digital_Kiosk":         (0.54, 0.06, "center", 320),
            "04_Click_And_Collect":     (0.98, 0.24, "right", 310),
            "06_Returns_Service":       (0.98, 0.48, "right", 300),
            "03_POS_Cashier":           (0.98, 0.72, "right", 300),
        },
    }
    compose_board(
        "iso", coords, "final_isometric_layout.png", (3100, 1750),
        "Whole-Store Isometric Cutaway View — Physical & Digital Channel Integration",
        iso_layout, draw_badges=True
    )

    # 2. Top-View Architectural Floor Plan (2650 x 1750)
    top_zones = coords["views"]["top"]["zones"]
    top_layout = {
        "margins": (285, 315, 85, 95),
        "slots": {
            "07_Stockroom_Fulfillment": (0.02, 0.12, "left", 290),
            "02_Merchandise":           (0.02, 0.48, "left", 280),
            "01_Entrance_Promo":        (0.25, 0.94, "center", 350),
            "05_Digital_Kiosk":         (0.98, 0.20, "right", 290),
            "04_Click_And_Collect":     (0.98, 0.42, "right", 290),
            "06_Returns_Service":       (0.98, 0.65, "right", 290),
            "03_POS_Cashier":           (0.98, 0.86, "right", 290),
        },
        # Offset targets on top view slightly off the numbered badges (2, 5, 6) so dots never cover digits
        "target_overrides": {
            "05_Digital_Kiosk":   [top_zones["05_Digital_Kiosk"]["px"][0], top_zones["05_Digital_Kiosk"]["px"][1] - 58],
            "06_Returns_Service": [top_zones["06_Returns_Service"]["px"][0], top_zones["06_Returns_Service"]["px"][1] + 52],
            "03_POS_Cashier":     [top_zones["03_POS_Cashier"]["px"][0], top_zones["03_POS_Cashier"]["px"][1] + 55],
        },
    }
    compose_board(
        "top", coords, "final_topview_floorplan.png", (2650, 1750),
        "Top-View Architectural Floor Plan — Zones, Circulation & Scale",
        top_layout, draw_badges=True
    )

    # 3. Omnichannel Connection Close-Up (2650 x 1350)
    close_layout = {
        "margins": (330, 330, 85, 85),
        "slots": {
            "07_Stockroom_Fulfillment": (0.02, 0.16, "left", 310),
            "05_Digital_Kiosk":         (0.02, 0.56, "left", 290),
            "04_Click_And_Collect":     (0.98, 0.28, "right", 310),
            "06_Returns_Service":       (0.98, 0.72, "right", 300),
        },
        # Point Stockroom leader to the visible stockroom racking inside render_closeup.png
        "target_overrides": {
            "07_Stockroom_Fulfillment": [360.0, 300.0],
        },
    }
    compose_board(
        "close", coords, "final_closeup_omnichannel.png", (2650, 1350),
        "Omnichannel Connection Close-Up: Digital Kiosk, Click-and-Collect & Shared Stockroom",
        close_layout, draw_badges=False,
        visible_zones=["07_Stockroom_Fulfillment", "05_Digital_Kiosk", "04_Click_And_Collect", "06_Returns_Service"]
    )


if __name__ == "__main__":
    main()
