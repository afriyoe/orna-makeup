"""Build a makeup look end-to-end.

    python -m pipeline.build looks/<slug>/look.json [--blender] [--no-render]

Outputs dist/<slug>/:
  textures/<Item>_ALB|MET|RGH|NOR.png   1024 UV textures per decal (Studio/Blender ready)
  <slug>.fbx / .glb / .blend             official template head with your textures (with --blender)
  preview_face.png, preview_tones.png, thumb_<item>.png, render_*.png
  report.json                            validation results
  UPLOAD.md                              step-by-step upload sheet with names/descriptions/tags
  <slug>_package.zip                     everything above in one download
and publishes previews to docs/looks/<slug>/ + docs/looks/index.json for the dashboard.
"""
from __future__ import annotations

import argparse
import colorsys
import datetime as dt
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np

from . import ai_modes, procedural, validate
from .clean import clean_layer
from .common import (MAX_DECALS, REGION_ASSET_TYPE, REGION_MESH, ROOT, TEMPLATES, empty_layer, load_template,
                     over, save_gray, save_map_with_alpha, save_rgb, save_rgba, slugify)
from .pbr import dilate_values, finish_maps, height_to_normal
from .preview import face_preview, layer_thumb, tone_grid

BLEND = {"realistic": "templates/realistic/ReferenceMesh_Template.blend",
         "blocky": "templates/blocky/ReferenceMesh_BlockyTemplate.blend"}


def hue_shift(rgba, degrees):
    """Rotate hue in HSV (same direction as any colour wheel: -50 turns pink into lilac)."""
    if not degrees:
        return rgba
    rgb = rgba[..., :3]
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    rmax = m & (mx == r)
    gmax = m & (mx == g) & ~rmax
    bmax = m & ~rmax & ~gmax
    h[rmax] = ((g - b)[rmax] / d[rmax]) % 6
    h[gmax] = (b - r)[gmax] / d[gmax] + 2
    h[bmax] = (r - g)[bmax] / d[bmax] + 4
    h = (h / 6 + degrees / 360.0) % 1.0
    sat = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0)
    v = mx
    i = np.floor(h * 6).astype(int) % 6
    f = h * 6 - np.floor(h * 6)
    p_, q, t_ = v * (1 - sat), v * (1 - f * sat), v * (1 - (1 - f) * sat)
    choices_r = [v, q, p_, p_, t_, v]
    choices_g = [t_, v, v, q, p_, p_]
    choices_b = [p_, p_, t_, v, v, q]
    out = rgba.copy()
    out[..., 0] = np.choose(i, choices_r)
    out[..., 1] = np.choose(i, choices_g)
    out[..., 2] = np.choose(i, choices_b)
    return out


def build_part(t, spec: dict, look_dir: Path):
    mode = spec.get("mode", "preset")
    params = dict(spec.get("params", {}))
    for k, v in spec.items():  # allow flattened params
        if k not in ("mode", "preset", "params", "image", "finish", "hue_shift"):
            params.setdefault(k, v)
    if mode == "preset":
        part = procedural.run_preset(t, spec["preset"], **params)
    elif mode == "stamp":
        allowed = {k: params[k] for k in ("anchor", "size", "rotate", "mirror", "offset", "scatter",
                                         "scatter_spread", "seed", "opacity") if k in params}
        part = ai_modes.stamp(t, look_dir / spec["image"], **allowed)
    elif mode == "paint":
        allowed = {k: params[k] for k in ("threshold", "full", "match_colors", "exclude", "edge") if k in params}
        part = ai_modes.extract_paint(t, look_dir / spec["image"], spec["_region"], **allowed)
    elif mode == "place":
        allowed = {k: params[k] for k in ("x", "y", "width", "rotate", "flip", "key", "opacity", "clear_eyes", "at", "side") if k in params}
        part = ai_modes.place(t, look_dir / spec["image"], **allowed)
    elif mode == "texture":
        part = ai_modes.from_texture(look_dir / spec["image"], alpha_from_black=params.get("alpha_from_black", False))
    else:
        raise ValueError(f"Unknown part mode '{mode}'")
    if spec.get("finish"):
        part.finish = spec["finish"]
    if spec.get("hue_shift"):
        part.rgba = hue_shift(part.rgba, spec["hue_shift"])
    return part


def build_layer(t, layer: dict, look_dir: Path, seed: int):
    region = layer["region"]
    parts_spec = layer.get("parts") or [{k: v for k, v in layer.items() if k not in ("name", "region", "description", "tags", "price", "side", "mirror_pair", "_flip_of", "id")}]
    rgba = empty_layer()
    rough = np.zeros(rgba.shape[:2], np.float32)
    metal = np.zeros_like(rough)
    height = np.zeros_like(rough)
    wsum = np.zeros_like(rough)
    notes = []
    for i, ps in enumerate(parts_spec):
        ps = dict(ps)
        ps["_region"] = region
        part = build_part(t, ps, look_dir)
        notes += part.notes
        a = part.rgba[..., 3]
        r, m, h = finish_maps(a, part.finish, part.sparkle, seed=seed + i)
        # alpha-weighted composite of material values (top part wins where opaque)
        rough = rough * (1 - a) + r * a
        metal = metal * (1 - a) + m * a
        height = np.maximum(height * (1 - a), h * a)
        wsum = wsum * (1 - a) + a
        rgba = over(rgba, part.rgba)
    clean, stats = clean_layer(rgba, t, region, margin=layer.get("margin", 2), no_outline=layer.get("outline", "none") != "keep", edge_px=int(layer.get("edge_flatten", 7)), flatten=float(layer.get("flatten", 0)))
    a = clean[..., 3]
    norm = np.maximum(wsum, 1e-4)
    rough = dilate_values(np.where(wsum > 0, rough / norm, 0.55), a, 0.55)
    metal = dilate_values(np.where(wsum > 0, metal / norm, 0.0), a, 0.0)
    nor = height_to_normal(height * (a > 0))
    return clean, rough, metal, nor, stats, notes


def reach_center(clean, rough, metal, nor, t, gap=45.0):
    """Stretch a one-side design toward the face centre so it reaches the middle of the forehead and the side
    of the nose (visible from the front, not only from the side). The outer edge stays where it is; the inner
    edge moves to `gap` px from the centre line."""
    import cv2
    a = clean[..., 3]
    ys, xs = np.nonzero(a > 0.05)
    if not len(xs):
        return clean, rough, metal, nor
    cx = float(t.anchors()["center_x"])
    H, W = a.shape
    if xs.mean() < cx:   # design on the image-left half: inner edge = max x
        x_out, x_in, tgt = float(xs.min()), float(xs.max()), cx - gap
    else:
        x_out, x_in, tgt = float(xs.max()), float(xs.min()), cx + gap
    if abs(tgt - x_out) <= abs(x_in - x_out):
        return clean, rough, metal, nor
    k = (x_in - x_out) / (tgt - x_out)
    X = np.arange(W, dtype=np.float32)
    srcx = (x_out + (X - x_out) * k).astype(np.float32)
    mapx = np.repeat(srcx[None, :], H, 0)
    mapy = np.repeat(np.arange(H, dtype=np.float32)[:, None], W, 1)
    def w(img):
        img = np.ascontiguousarray(img.astype(np.float32))
        out = cv2.remap(img, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        return out.reshape(img.shape)
    c2 = w(clean)
    allowed = t.masks["face"]
    c2[..., 3] *= allowed
    return c2, w(rough), w(metal), w(nor)


def avoid_brows(clean, t, margin=8, taper=40, min_island=600, eyes=0, mode="taper"):
    """Keep the design off the eyebrow meshes (mask_brows.png = eyebrows projected to face UV).
    Strokes are not chopped: they get thinner as they approach the brow and end in a smooth point
    (like a flame tip); small leftover pieces are removed entirely."""
    from scipy import ndimage as ndi
    from PIL import Image
    d = TEMPLATES / t.name / "mask_brows.png"
    if not d.exists():
        return clean
    brow = np.asarray(Image.open(d).convert("L").resize(clean.shape[1::-1])) > 127
    if eyes > 0:  # also keep clear of the eyes (eye openings + lids) by `eyes` px
        e = np.asarray(Image.open(TEMPLATES / t.name / "core_eyes.png").convert("L").resize(clean.shape[1::-1])) > 127
        brow = brow | (ndi.distance_transform_edt(~e) <= eyes)
    a = clean[..., 3].astype(np.float32)
    if mode == "remove":  # separate motifs (butterflies, stars...): drop every motif that enters the zone
        zone = ndi.distance_transform_edt(~brow) <= margin
        lab, n = ndi.label(ndi.binary_dilation(a > 0.02, iterations=3))
        hit = np.unique(lab[zone & (lab > 0)])
        clean = clean.copy()
        clean[..., 3] = np.where(np.isin(lab, hit) & (lab > 0), 0, a)
        return clean
    inside = a > 0.5
    half_w = ndi.distance_transform_edt(inside)              # stroke half-width at each pixel
    dist = ndi.distance_transform_edt(~brow) - margin         # distance to the brow (+ margin)
    need = np.clip((taper - dist) / taper, 0, None) * (half_w.max() + 2)
    keep = inside & (half_w > need) & (dist > 0)
    # grow back the kept core so tips stay rounded but never re-enter the brow zone
    grow = ndi.distance_transform_edt(~keep) <= np.maximum(0, np.minimum(half_w, need + 1.5))
    keep = (keep | (grow & inside)) & (dist > 0)
    lab, n = ndi.label(keep)
    if n:
        sizes = ndi.sum(np.ones_like(a), lab, range(1, n + 1))
        keep &= np.isin(lab, np.nonzero(sizes >= min_island)[0] + 1)
    soft = ndi.gaussian_filter(keep.astype(np.float32), 0.9)
    soft = np.clip((soft - 0.25) / 0.5, 0, 1)
    soft = soft * soft * (3 - 2 * soft)
    clean = clean.copy()
    clean[..., 3] = np.minimum(a, soft)
    clean[..., 3][clean[..., 3] < 10 / 255] = 0
    return clean


def pad_edges(clean, rough, metal, nor, allowed, px=4):
    """Roblox zeroes RGB of fully transparent texels on upload. Texture filtering at the design edge then mixes
    in black colour and a (0,0,0) normal, which shows as a dark dotted rim in Studio/game (proven in Studio
    2026-12-16). Fix: give every texel the nearest design value, and lift alpha to 1/255 (invisible) in a thin
    band around the design so those texels keep their RGB after upload."""
    from scipy import ndimage as ndi
    a = clean[..., 3]
    vis = a > 0
    if not vis.any():
        return clean, rough, metal, nor
    _, (iy, ix) = ndi.distance_transform_edt(~vis, return_indices=True)
    clean = clean.copy()
    clean[..., :3] = np.where(vis[..., None], clean[..., :3], clean[iy, ix, :3])
    rough = np.where(vis.reshape(vis.shape + (1,) * (rough.ndim - 2)), rough, rough[iy, ix])
    metal = np.where(vis.reshape(vis.shape + (1,) * (metal.ndim - 2)), metal, metal[iy, ix])
    nor = np.where(vis.reshape(vis.shape + (1,) * (nor.ndim - 2)), nor, nor[iy, ix])
    band = ndi.binary_dilation(vis, iterations=px) & ~vis & allowed
    clean[..., 3] = np.where(band, 1.0 / 255.0, a)
    return clean, rough, metal, nor


def _sided(name: str, side: str) -> str:
    """'Blue Flame Mark' + left -> 'Blue Flame Mark Left' (swaps an existing Left/Right word)."""
    import re
    word = side.capitalize()
    if re.search(r"\b(Left|Right|Kiri|Kanan)\b", name, re.I):
        return re.sub(r"\b(Left|Right|Kiri|Kanan)\b", word, name, flags=re.I)
    return f"{name} {word}"


def flip_maps(t, clean, rough, metal, nor, stats, notes):
    """Mirror a face layer around the face centre line (character's left <-> right)."""
    from .clean import clean_layer
    cx = t.anchors()["center_x"]
    shift = int(round(2 * cx - (clean.shape[1] - 1)))  # flip about cx, not the image centre

    def fl(a):
        f = a[:, ::-1]
        return np.roll(f, shift, axis=1)
    c2 = fl(clean).copy()
    n2 = fl(nor).copy()
    n2[..., 0] = 1.0 - n2[..., 0]  # tangent-space X flips with the mirror
    c2, st2 = clean_layer(c2, t, "face", no_outline=False)  # re-clip: the face mask is only ~symmetric
    return c2, fl(rough).copy(), fl(metal).copy(), n2, st2, notes + ["mirrored copy (Left/Right pair)"]


def apply_variant(look: dict, variant: dict) -> dict:
    v = json.loads(json.dumps(look))
    v["name"] = f"{look['name']} {variant['suffix']}".strip()
    v["slug"] = slugify(f"{look.get('slug', look['name'])}-{variant['suffix']}")
    overrides = variant.get("layers", {})
    if variant.get("hue_shift"):  # quick colourway: rotate the hue of every part
        for L in v["layers"]:
            for p in (L.get("parts") or [L]):
                p["hue_shift"] = variant["hue_shift"]
    for L in v["layers"]:
        parts = L.get("parts") or [L]
        lid = L.get("id", "")
        for key, ov in overrides.items():
            if key == lid:  # 'eyes' -> each key goes to the FIRST part that has it
                for k, val in ov.items():
                    tgt = next((p for p in parts if k in p or k in p.get("params", {})), parts[0])
                    tgt[k] = val
            elif key.startswith(lid + "#"):  # 'eyes#2' -> part index 2 (1-based)
                n = int(key.split("#")[1]) - 1
                if 0 <= n < len(parts):
                    parts[n].update(ov)
        if "name" in L:
            L["name"] = f"{L['name']} {variant['suffix']}".strip()
    v.pop("variants", None)
    return v


def item_name(look, layer, idx):
    return layer.get("name") or f"{look['name']} {REGION_ASSET_TYPE[layer['region']].replace('Makeup', '')}"


def build(look_path: Path, run_blender: bool = False, render: bool = True, publish: bool = True, look_override=None):
    look_dir = look_path.parent
    look = look_override or json.loads(look_path.read_text())
    slug = look.get("slug") or slugify(look["name"])
    tname = look.get("template", "blocky")
    t = load_template(tname)
    out = ROOT / "dist" / slug
    if out.exists():
        shutil.rmtree(out)
    (out / "textures").mkdir(parents=True)
    if (look_dir / "LICENSE.txt").exists():
        shutil.copy(look_dir / "LICENSE.txt", out / "LICENSE.txt")
    layers = look["layers"]
    report = {"slug": slug, "name": look["name"], "template": tname, "built_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "look_issues": validate.check_look(layers), "items": []}
    counters = {"face": 0, "eyes": 0, "lips": 0}
    composite_layers, blender_layers = [], []
    seed = int(look.get("seed", 1))
    paint_regions = {}
    for L in layers:
        for ps in (L.get("parts") or [L]):
            if ps.get("mode") == "paint":
                paint_regions.setdefault(ps["image"], set()).add(L["region"])
    for L in layers:
        for ps in (L.get("parts") or [L]):
            if ps.get("mode") == "paint" and "exclude" not in ps and L["region"] == "face":
                ps["exclude"] = sorted(paint_regions[ps["image"]] - {"face"})
    built_cache = {}
    expanded = []
    for L in layers:  # "mirror_pair": build once, also sell the flipped version (Left/Right SKUs)
        expanded.append(L)
        if L.get("mirror_pair") and L["region"] == "face":
            side = L.get("side", "left")
            other = "right" if side == "left" else "left"
            base_name = L.get("name") or f"{look['name']} Face"
            L["name"] = _sided(base_name, side)
            M = dict(L, name=_sided(base_name, other), side=other, _flip_of=id(L))
            M.pop("mirror_pair", None)
            expanded.append(M)
    layers = expanded
    for i, L in enumerate(layers[:MAX_DECALS]):
        region = L["region"]
        counters[region] += 1
        idx = counters[region]
        name = item_name(look, L, i)
        if L.get("_flip_of") in built_cache:
            clean, rough, metal, nor, stats, notes = flip_maps(t, *built_cache[L["_flip_of"]])
        else:
            clean, rough, metal, nor, stats, notes = build_layer(t, L, look_dir, seed + i * 17)
            built_cache[id(L)] = (clean, rough, metal, nor, stats, notes)
        base = f"{slugify(look['name']).replace('-', '_')}_{REGION_MESH[region]}{idx:02d}"
        paths = {
            "ALB": out / "textures" / f"{base}_ALB.png",
            "MET": out / "textures" / f"{base}_MET.png",
            "RGH": out / "textures" / f"{base}_RGH.png",
            "NOR": out / "textures" / f"{base}_NOR.png",
        }
        if look.get("reach_center") is not None:
            clean, rough, metal, nor = reach_center(clean, rough, metal, nor, t, float(look["reach_center"]))
        if L.get("avoid_brows") or look.get("avoid_brows") or look.get("avoid_eyes"):
            clean = avoid_brows(clean, t, int(L.get("brow_margin", look.get("brow_margin", 8))),
                                eyes=int(look.get("avoid_eyes", 0)), mode=look.get("avoid_mode", "taper"))
        if look.get("edge_pad", True):
            clean, rough, metal, nor = pad_edges(clean, rough, metal, nor, t.masks[region])
        save_rgba(clean, paths["ALB"])
        save_map_with_alpha(metal, clean[..., 3], paths["MET"])
        save_map_with_alpha(rough, clean[..., 3], paths["RGH"])
        save_map_with_alpha(nor, clean[..., 3], paths["NOR"])
        issues, info, overlay = validate.check_texture(paths["ALB"], region, tname)
        issues += validate.check_gray(paths["MET"], "Metalness") + validate.check_gray(paths["RGH"], "Roughness")
        desc = L.get("description") or look.get("description") or default_description(name, region)
        issues += validate.check_listing(name, desc, L.get("price", look.get("price", 30)))
        thumb = out / f"thumb_{base}.png"
        layer_thumb(t, clean).save(thumb)
        if overlay is not None:
            from PIL import Image
            Image.fromarray(overlay).save(out / f"violations_{base}.png")
        report["items"].append({
            "name": name, "region": region, "asset_type": REGION_ASSET_TYPE[region],
            "decal": f"TransferTexture_{REGION_MESH[region]}_{idx:02d}", "textures": {k: str(p.relative_to(out)) for k, p in paths.items()},
            "thumb": thumb.name, "status": validate.summarize(issues), "issues": issues, "info": info, "clean": stats,
            "notes": notes, "description": desc, "tags": L.get("tags") or default_tags(region, look),
            "price": L.get("price", look.get("price", 30)),
        })
        is_mirror = "_flip_of" in L  # Left/Right twin: exported in the FBX, but previews show one side only
        if not is_mirror:
            composite_layers.append(clean)
        _side = name.rsplit(" ", 1)[-1] if name.rsplit(" ", 1)[-1] in ("Left", "Right") else f"{REGION_MESH[region]}{idx:02d}"
        blender_layers.append({"region": REGION_MESH[region], "index": idx, "preview": not is_mirror, "label": _side,
                               **{k: str(p) for k, p in paths.items()}})
    if len(layers) > MAX_DECALS:
        report["look_issues"].append(("error", f"Only the first {MAX_DECALS} layers were built."))
    face_preview(t, composite_layers, 900).save(out / "preview_face.png")
    tone_grid(t, composite_layers).save(out / "preview_tones.png")
    from PIL import Image
    uv = t.base.copy()
    for L in composite_layers:
        uv = uv * (1 - L[..., 3:4]) + L[..., :3] * L[..., 3:4]
    Image.fromarray((uv * 255).astype(np.uint8)).save(out / "preview_uv.png")

    job = {"template_blend": BLEND[tname], "out_dir": str(out), "basename": slug, "layers": blender_layers,
           "preview_uv": str(out / "preview_uv.png"),
           "view_side": next((L.get("side") for L in layers if L.get("side") and "_flip_of" not in L), "left"),
           "keep_brows": look.get("keep_brows", True), "render": render, "export_glb": True}
    (out / "blender_job.json").write_text(json.dumps(job, indent=1))
    report["blender"] = "skipped (run with --blender)"
    if run_blender:
        report["blender"] = run_blender_job(out / "blender_job.json")
    statuses = [it["status"] for it in report["items"]]
    report["status"] = "fail" if "fail" in statuses or any(l == "error" for l, _ in report["look_issues"]) else (
        "warn" if "warn" in statuses else "pass")
    (out / "report.json").write_text(json.dumps(report, indent=1))
    (out / "UPLOAD.md").write_text(upload_sheet(look, report))
    package(out, slug)
    if publish:
        publish_to_docs(out, report)
    return report


def run_blender_job(job_path: Path) -> str:
    script = ROOT / "pipeline" / "blender_build.py"
    cmds = []
    if shutil.which("blender"):
        cmds.append(["blender", "-b", "--factory-startup", "-P", str(script), "--", "--job", str(job_path)])
    cmds.append([sys.executable, "-I", str(script), "--", "--job", str(job_path)])
    for c in cmds:
        try:
            r = subprocess.run(c, capture_output=True, text=True, timeout=1800)
            if r.returncode == 0 and (job_path.parent / "blender_report.json").exists():
                return "ok"
            last = (r.stdout[-1500:] + r.stderr[-1500:])
        except Exception as e:  # pragma: no cover
            last = str(e)
    return "failed: " + last[-800:]


def default_description(name, region):
    what = {"face": "face makeup", "eyes": "eye makeup", "lips": "lip makeup"}[region]
    return (f"{name} — {what} by ORNA. Works on Roblox dynamic heads & blocky heads. "
            f"Mix & match with other ORNA makeup for a full look! 💄")


def default_tags(region, look):
    base = {"face": ["blush", "cute", "kawaii", "face makeup"], "eyes": ["eyeshadow", "eyeliner", "eye makeup"],
            "lips": ["lipstick", "lip gloss", "lips"]}[region]
    return base + list(look.get("tags", []))


def upload_sheet(look, report):
    L = [f"# Upload sheet — {look['name']}", "", f"Template: **{report['template']}** · Status: **{report['status'].upper()}**", "",
         "## Langkah upload (Roblox Studio)",
         "**Sebelum mulai:** akun sudah verifikasi ID + punya Roblox Plus/Premium (syarat publish), dan siapkan Robux: biaya upload **80 Robux per item** (tidak kembali kalau ditolak) + advance publish sesuai kategori (dikembalikan dari penjualan; lihat angkanya saat Publish di Creator Hub).",
         "",
         "**A. Import**",
         "1. Download place tes resmi Roblox: github.com/Roblox/avatar → folder **Makeup** → buka file .rbxl-nya di Studio.",
         f"2. Tab **Home → Import 3D** → pilih **satu** file: `{report['slug']}_Left.fbx` ATAU `{report['slug']}_Right.fbx` (1 file = 1 item). Jangan pakai `{report['slug']}.fbx` (gabungan, hanya untuk cek).",
         "3. Tunggu preview Importer muncul, pastikan tidak ada error merah → klik **Import**.",
         "4. Di **Explorer** buka Model hasil import → harus ada 1 **Decal** yang punya anak **WrapTextureTransfer**.",
         "",
         "**B. Coba di karakter (2 cara, pilih salah satu)**",
         "- Cara cepat: drag **Decal** itu ke folder **Makeup** di salah satu karakter di place tes → tekan **Play** → lihat wajahnya.",
         "- Lewat Avatar Setup: tab **Avatar → Setup** → klik karakter → klik Decal di Explorer → di panel Avatar Setup klik **+** → pilih tipe **Face** → buka **Face › Makeup** untuk lihat, **Animations** untuk tes ekspresi.",
         "",
         "**C. Upload & jual**",
         "1. Klik kanan **Decal** di Explorer → **Save to Roblox** → **Submit As: Avatar Asset** → **Asset type: Face Makeup** (validasi otomatis berjalan) → isi nama & deskripsi (tabel di bawah) → **Submit** (bayar 80 Robux).",
         "2. Tunggu lolos moderasi → buka **Creator Hub → Creations → Avatar Items** → item kamu → **Publish/On Sale** → harga minimal **30 Robux** (di akun Indonesia tampil ±24 karena harga regional).",
         "3. Ulangi langkah A–C untuk file sisi satunya kalau mau jual Left dan Right terpisah.",
         "", "## Item", ""]
    for it in report["items"]:
        L += [f"### {it['name']}  ·  `{it['asset_type']}`  ·  {it['status'].upper()}",
              f"- Decal di Studio: `{it['decal']}`",
              f"- Harga: {it['price']} Robux",
              f"- Deskripsi: {it['description']}",
              f"- Tag: {', '.join(it['tags'])}",
              f"- Tekstur: {', '.join(it['textures'].values())}"]
        for lvl, msg in it["issues"]:
            L.append(f"  - **{lvl}**: {msg}")
        L.append("")
    if report["look_issues"]:
        L += ["## Catatan look"] + [f"- **{l}**: {m}" for l, m in report["look_issues"]]
    L += ["", "> Tips: jangan pakai nama brand/artis/karakter (risiko IP takedown). Simpan 2 px jarak dari batas region."]
    return "\n".join(L)


def package(out: Path, slug: str):
    z = out / f"{slug}_package.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in out.rglob("*"):
            if p == z or p.is_dir() or "_fbx_textures" in p.parts or p.suffix == ".blend1":
                continue
            zf.write(p, p.relative_to(out))


def publish_to_docs(out: Path, report: dict):
    dst = ROOT / "docs" / "looks" / report["slug"]
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for p in out.iterdir():
        if p.suffix == ".png" or p.name in ("report.json", "UPLOAD.md", "preview.glb"):
            shutil.copy2(p, dst / p.name)
    idx_path = ROOT / "docs" / "looks" / "index.json"
    idx = json.loads(idx_path.read_text()) if idx_path.exists() else []
    idx = [e for e in idx if e["slug"] != report["slug"]]
    idx.insert(0, {"slug": report["slug"], "name": report["name"], "template": report["template"], "status": report["status"],
                   "built_at": report["built_at"], "items": [{k: it[k] for k in ("name", "region", "asset_type", "thumb", "status", "decal") if k in it} for it in report["items"]],
                   "renders": sorted(p.name for p in dst.glob("render_*.png")), "glb": (dst / "preview.glb").exists()})
    # the index is always rebuilt from the published folders (one entry per look, newest first),
    # so concurrent CI runs can never drop or duplicate looks
    idx = []
    for d in sorted((ROOT / "docs" / "looks").iterdir()):
        rp = d / "report.json"
        if not (d.is_dir() and rp.exists()):
            continue
        r = json.loads(rp.read_text())
        idx.append({"slug": r["slug"], "name": r["name"], "template": r["template"], "status": r["status"],
                    "built_at": r["built_at"],
                    "items": [{k: it[k] for k in ("name", "region", "asset_type", "thumb", "status", "decal") if k in it} for it in r["items"]],
                    "renders": sorted(x.name for x in d.glob("render_*.png")), "glb": (d / "preview.glb").exists()})
    idx.sort(key=lambda e: e["built_at"], reverse=True)
    idx_path.write_text(json.dumps(idx, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("look", nargs="+", help="path(s) to look.json")
    ap.add_argument("--blender", action="store_true", help="also export FBX/GLB + renders via Blender (bpy)")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--no-publish", action="store_true")
    a = ap.parse_args()
    ok = True
    for lp in a.look:
        lp = Path(lp)
        look = json.loads(lp.read_text())
        targets = [None] + [apply_variant(look, v) for v in look.get("variants", [])]
        for ov in targets:
            rep = build(lp, a.blender, not a.no_render, not a.no_publish, look_override=ov)
            print(f"[{rep['status'].upper()}] {rep['slug']}: {len(rep['items'])} items · blender={rep['blender']}")
            for it in rep["items"]:
                print(f"   - {it['status']:4} {it['asset_type']:10} {it['name']}")
                for lvl, msg in it["issues"]:
                    print(f"       {lvl}: {msg}")
            ok &= rep["status"] != "fail"
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
