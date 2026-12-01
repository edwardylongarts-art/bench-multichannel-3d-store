# BENCH/ – Multichannel 3D Store Layout (12m × 10m / 120 m²)

Complete 3D architectural layout, interactive 3D PowerPoint presentation, annotated floor plans, and design justification for **Retail Management – Module 3 Activity (Part 2 & Part 3)**, inspired by **BENCH/** flagship retail stores.

---

## Direct 1-Click Downloads (No GitHub Account Required)

| Deliverable | Description | Direct Download |
|---|---|---|
| **All-in-One Package (`.zip`)** | Complete folder with Word doc, PowerPoint, Blender `.blend`, `.glb`, all PNGs & scripts | [Download `BENCH_Multichannel_3D_Store_Complete.zip`](https://github.com/edwardylongarts-art/bench-multichannel-3d-store/releases/download/v1.0/BENCH_Multichannel_3D_Store_Complete.zip) |
| **Design Justification (`.docx`)** | Full English Word document explaining every zone, callout, Part 3 analysis & video script | [Download `DESIGN_JUSTIFICATION.docx`](https://github.com/edwardylongarts-art/bench-multichannel-3d-store/releases/download/v1.0/DESIGN_JUSTIFICATION.docx) |
| **Interactive 3D PowerPoint (`.pptx`)** | Slide 1 embeds the rotatable 3D `.glb` store + Slides 2–4 show high-res annotated boards | [Download `BENCH_Multichannel_3D_Store.pptx`](https://github.com/edwardylongarts-art/bench-multichannel-3d-store/releases/download/v1.0/BENCH_Multichannel_3D_Store.pptx) |
| **Editable Blender Scene (`.blend`)** | Native Blender 3.6 file with 13 clean Outliner collections, PBR materials, lights & 3 cameras | [Download `bench_multichannel_store.blend`](https://github.com/edwardylongarts-art/bench-multichannel-3d-store/releases/download/v1.0/bench_multichannel_store.blend) |
| **Standalone 3D Model (`.glb`)** | Portable 3D glTF binary for Windows 3D Viewer, web viewers, or PowerPoint | [Download `bench_multichannel_store.glb`](https://github.com/edwardylongarts-art/bench-multichannel-3d-store/releases/download/v1.0/bench_multichannel_store.glb) |
| **Isometric Layout Board (`.png`)** | Annotated 3D cutaway view (`3100×1750`) with all 7 zones & callouts 1–6 | [Download `final_isometric_layout.png`](https://github.com/edwardylongarts-art/bench-multichannel-3d-store/releases/download/v1.0/final_isometric_layout.png) |
| **Top-View Floor Plan (`.png`)** | Orthographic floor plan (`2650×1750`) with `0m–5m` metric scale bar & circulation | [Download `final_topview_floorplan.png`](https://github.com/edwardylongarts-art/bench-multichannel-3d-store/releases/download/v1.0/final_topview_floorplan.png) |
| **Omnichannel Close-Up (`.png`)** | Close-up diagram (`2650×1350`) of Digital Kiosks, Click-and-Collect, Returns & Stockroom | [Download `final_closeup_omnichannel.png`](https://github.com/edwardylongarts-art/bench-multichannel-3d-store/releases/download/v1.0/final_closeup_omnichannel.png) |

---

## Visual Previews

### 1. Whole-Store Isometric Cutaway Layout
![Isometric Layout](output/final_isometric_layout.png)

### 2. Top-View Architectural Floor Plan (12m × 10m = 120 m²)
![Top-View Floor Plan](output/final_topview_floorplan.png)

### 3. Omnichannel Connection Close-Up
![Omnichannel Close-Up](output/final_closeup_omnichannel.png)

---

## Included Zones & Channel Connections

1. **`01_Entrance_Promo`** — Iconic red `BENCH/` portal with cyan neon signage, cutaway glass vitrines, security gates, *New Arrivals* nesting table, and `SALE` island.
2. **`02_Merchandise`** — Industrial black shelving, color-folded apparel stacks, hanging racks, accessory gondola, and red-tile `BENCH/ body` feature wall with shelf & table QR tags (**Callout 1**).
3. **`03_POS_Cashier`** — Red-and-white checkout counter with dual touchscreen POS monitors, queue stanchions, app loyalty, e-wallet & digital receipts (**Callout 6**).
4. **`04_Click_And_Collect`** — Differentiated teal online order pickup counter with ready-parcel shelving and direct doorway to the stockroom (**Callout 3**).
5. **`05_Digital_Kiosk`** — Interactive `SHOP ONLINE` touchscreen totems and tablet stand for browsing the full catalog and ordering out-of-stock sizes (**Callout 2**).
6. **`06_Returns_Service`** — Navy customer service & Buy-Online-Return-In-Store (BORIS) desk near the service spine (**Callout 5**).
7. **`07_Stockroom_Fulfillment`** — Shared inventory racking, packing station, and color-coded online/in-store totes serving both physical shelves and online orders (**Callout 4**).

---

## Rebuilding from Source (Optional)
The `.blend`, `.glb`, `.docx`, and `.pptx` files are **100% standalone** and do not require running any code. To regenerate the Blender scene and annotated boards from scratch:
- `build_bench_store.py` — Builds the complete 3D store in Blender (`blender --background --python build_bench_store.py`).
- `add_annotations.py` — Overlays labels, callout badges, scale bars, and legends using `Pillow` (`python add_annotations.py`).
- `run_all.bat` — Runs both steps sequentially on Windows.
