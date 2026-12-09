"""Measure the upper/lower eyelid rim of the REALISTIC template in the makeup shell UV space
and store it in templates/realistic/regions.json ("lash_lines"). Needs bpy (pip install bpy).

Why: on the realistic head the upper and lower lid meet on one line in UV. Eyeliner must sit just
above that line; anything below lands on the lower lid. Verified with Cycles renders.
    python -I tools/calibrate_lash.py
"""
import json
import os

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "templates/realistic/ReferenceMesh_Template.blend"))
dg = bpy.context.evaluated_depsgraph_get()
eyes = bpy.data.objects["FullHead_Eyes"]
shell = bpy.data.objects["TransferTexture_Eyes_01"]
bvh = BVHTree.FromObject(eyes, dg)
me, mw = shell.data, shell.matrix_world
uv = me.uv_layers.active.data
dists, pts = [], []
for poly in me.polygons:
    for li, vi in zip(poly.loop_indices, poly.vertices):
        d = bvh.find_nearest(mw @ me.vertices[vi].co)[3]
        dists.append(d if d is not None else 9.0)
        pts.append((uv[li].uv[0] * 1024, (1 - uv[li].uv[1]) * 1024))
dists, pts = np.array(dists), np.array(pts)
rim = pts[dists < np.percentile(dists, 2.5)]
meta_p = os.path.join(ROOT, "templates/realistic/regions.json")
meta = json.load(open(meta_p))
lines = []
for c in sorted(meta["eyes"]["core_components"], key=lambda c: c["cx"]):
    m = (rim[:, 0] >= c["x0"] - 25) & (rim[:, 0] <= c["x1"] + 25) & (rim[:, 1] >= c["y0"] - 10) & (rim[:, 1] <= c["y1"] + 15)
    q = rim[m]
    q = q[np.abs(q[:, 1] - np.median(q[:, 1])) < 6]
    lines.append({"x0": float(q[:, 0].min()), "x1": float(q[:, 0].max()), "coef": np.polyfit(q[:, 0], q[:, 1], 2).tolist()})
meta["lash_lines"] = lines
json.dump(meta, open(meta_p, "w"), indent=1)
print("lash_lines:", lines)
