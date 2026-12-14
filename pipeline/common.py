"""Shared helpers for the ORNA Makeup pipeline.

All textures live in the head UV space of Roblox's official makeup template heads
(1024x1024, image row 0 = top of the UV square). Region masks were derived from the
official Photoshop/GIMP mesh templates (see tools/derive_templates.py).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"
SIZE = 1024  # Marketplace limit for makeup textures is 1K
REGIONS = ("face", "eyes", "lips")
REGION_ASSET_TYPE = {"face": "FaceMakeup", "eyes": "EyeMakeup", "lips": "LipMakeup"}
REGION_MESH = {"face": "Face", "eyes": "Eyes", "lips": "Lips"}
MAX_DECALS = 6


@dataclass
class Template:
    name: str
    base: np.ndarray          # HxWx3 float 0..1 skin albedo
    masks: dict               # region -> bool HxW (allowed area)
    cores: dict               # region -> bool HxW (solid core area)
    meta: dict

    def mask(self, region: str) -> np.ndarray:
        return self.masks[region]

    def safe_mask(self, region: str, margin: int = 2) -> np.ndarray:
        m = self.masks[region]
        return ndi.binary_erosion(m, iterations=margin) if margin > 0 else m

    def inside_distance(self, region: str) -> np.ndarray:
        return ndi.distance_transform_edt(self.masks[region])

    # ---- anchors (pixel coords in the 1024 UV canvas) -------------------
    def eye_boxes(self):
        comps = self.meta["eyes"]["core_components"]
        comps = sorted(comps, key=lambda c: c["cx"])[:2]
        return comps  # [left-in-image, right-in-image]

    def lips_box(self):
        return max(self.meta["lips"]["core_components"], key=lambda c: c["px"])

    def anchors(self) -> dict:
        eL, eR = self.eye_boxes()
        lp = self.lips_box()
        fb = self.meta["face"]["bbox"]  # x0,y0,x1,y1
        eye_w = (eL["x1"] - eL["x0"] + eR["x1"] - eR["x0"]) / 2
        eye_bottom = (eL["y1"] + eR["y1"]) / 2
        eye_top = (eL["y0"] + eR["y0"]) / 2
        cx = (eL["cx"] + eR["cx"]) / 2
        cheek_y = eye_bottom + 0.62 * (lp["y0"] - eye_bottom)
        out = {
            "center_x": cx,
            "eye_w": eye_w,
            "cheek_L": (eL["cx"] - 0.12 * eye_w, cheek_y),
            "cheek_R": (eR["cx"] + 0.12 * eye_w, cheek_y),
            "under_eye_L": (eL["cx"], eye_bottom + 0.22 * (lp["y0"] - eye_bottom)),
            "under_eye_R": (eR["cx"], eye_bottom + 0.22 * (lp["y0"] - eye_bottom)),
            "nose": (cx, eye_bottom + 0.45 * (lp["y0"] - eye_bottom)),
            "nose_bridge": (cx, eye_bottom + 0.15 * (lp["y0"] - eye_bottom)),
            "forehead": (cx, fb[1] + 0.55 * (eye_top - fb[1])),
            "chin": (cx, lp["y1"] + 0.45 * (fb[3] - lp["y1"])),
            "temple_L": (eL["x0"] - 0.10 * eye_w, (eye_top + eye_bottom) / 2 - 0.15 * eye_w),
            "temple_R": (eR["x1"] + 0.10 * eye_w, (eye_top + eye_bottom) / 2 - 0.15 * eye_w),
            "lips": (lp["cx"], lp["cy"]),
            "eye_L": (eL["cx"], eL["cy"]),
            "eye_R": (eR["cx"], eR["cy"]),
            "lip_corner_L": (lp["x0"], lp["cy"]),
            "lip_corner_R": (lp["x1"], lp["cy"]),
        }
        return out


@lru_cache(maxsize=4)
def load_template(name: str = "blocky") -> Template:
    d = TEMPLATES / name
    if not d.exists():
        raise SystemExit(f"Unknown template '{name}'. Use one of: {[p.name for p in TEMPLATES.iterdir() if p.is_dir()]}")
    base = np.asarray(Image.open(d / "base_skin.png").convert("RGB"), dtype=np.float32) / 255.0
    masks = {r: np.asarray(Image.open(d / f"mask_{r}.png")) > 127 for r in REGIONS}
    cores = {r: np.asarray(Image.open(d / f"core_{r}.png")) > 127 for r in REGIONS}
    meta = json.loads((d / "regions.json").read_text())
    return Template(name, base, masks, cores, meta)


# ---- colour helpers ------------------------------------------------------

def hex_to_rgb(h: str) -> np.ndarray:
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0


def rgb_to_hex(c) -> str:
    c = np.clip(np.asarray(c) * 255, 0, 255).astype(int)
    return "#%02x%02x%02x" % tuple(c[:3])


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """rgb float 0..1 (...x3) -> CIE Lab."""
    a = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = a @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    L = 116 * f[..., 1] - 16
    A = 500 * (f[..., 0] - f[..., 1])
    B = 200 * (f[..., 1] - f[..., 2])
    return np.stack([L, A, B], -1)


# ---- RGBA layer helpers --------------------------------------------------

def empty_layer(size: int = SIZE) -> np.ndarray:
    return np.zeros((size, size, 4), np.float32)


def over(dst: np.ndarray, src: np.ndarray) -> np.ndarray:
    """Straight-alpha 'over' compositing of src onto dst (both HxWx4, 0..1)."""
    sa = src[..., 3:4]
    da = dst[..., 3:4]
    oa = sa + da * (1 - sa)
    rgb = np.where(oa > 1e-6, (src[..., :3] * sa + dst[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6), 0)
    return np.concatenate([rgb, oa], -1)


def composite_on(base_rgb: np.ndarray, layer: np.ndarray) -> np.ndarray:
    a = layer[..., 3:4]
    return base_rgb * (1 - a) + layer[..., :3] * a


def load_rgba(path, size: int = SIZE) -> np.ndarray:
    im = Image.open(path)
    im = im.convert("RGBA")
    if im.size != (size, size):
        # premultiply before resampling to avoid dark fringes
        arr = np.asarray(im, np.float32) / 255
        pm = np.concatenate([arr[..., :3] * arr[..., 3:4], arr[..., 3:4]], -1)
        pm_im = Image.fromarray((pm * 255).astype(np.uint8), "RGBA").resize((size, size), Image.LANCZOS)
        pm = np.asarray(pm_im, np.float32) / 255
        a = pm[..., 3:4]
        rgb = np.where(a > 1e-4, pm[..., :3] / np.maximum(a, 1e-4), 0)
        return np.concatenate([np.clip(rgb, 0, 1), a], -1)
    return np.asarray(im, np.float32) / 255


def load_rgb(path, size: int = SIZE) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255


def save_rgba(arr: np.ndarray, path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(path, optimize=True)


def save_rgb(arr: np.ndarray, path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(arr[..., :3], 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(path, optimize=True)


def save_gray(arr: np.ndarray, path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8), "L").save(path, optimize=True)


def save_map_with_alpha(arr: np.ndarray, alpha: np.ndarray, path) -> None:
    """Save a PBR map (gray or RGB) as RGBA carrying the colour map's exact alpha. Without its own alpha,
    Roblox derives one for the map that does not match the design edge, which shows as a dark dotted rim."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    rgb = arr if arr.ndim == 3 else np.repeat(arr[..., None], 3, -1)
    rgba = np.dstack([np.clip(rgb[..., :3], 0, 1), np.clip(alpha, 0, 1)])
    Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA").save(path)


def slugify(s: str) -> str:
    import re
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s.lower()).strip("-")
    return s or "look"
