"""Headless Blender step: put the generated textures into Roblox's official template head
and export a Studio-ready FBX (+ optional preview renders).

Run with the `bpy` module (pip install bpy) or Blender itself:
    python pipeline/blender_build.py --job dist/<slug>/blender_job.json
    blender -b -P pipeline/blender_build.py -- --job dist/<slug>/blender_job.json

Job JSON:
{
  "template_blend": "templates/realistic/ReferenceMesh_Template.blend",
  "out_dir": "dist/<slug>",
  "basename": "<slug>",
  "layers": [{"region": "Lips", "index": 1, "ALB": "...png", "MET": "...", "RGH": "...", "NOR": "..."}],
  "keep_brows": true,
  "render": true
}
Export settings follow Roblox docs: Path Mode=Copy + Embed Textures, Apply Scalings=FBX Unit Scale,
no leaf bones, no baked animation, Custom Properties ON (makeup UV transfer data),
Only Deform Bones ON (eyebrow / eyelash skinning).
"""
import json
import math
import os
import sys

import bpy
import re  # noqa: E402

MAP_SOCKET = {"ALB": "Base Color", "MET": "Metallic", "RGH": "Roughness", "NOR": "Color@Normal Map"}


def args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    job = argv[argv.index("--job") + 1]
    return json.load(open(job)), os.path.dirname(os.path.abspath(job))


def classify_tex_nodes(mat):
    """Map ALB/MET/RGH/NOR -> image texture node by following links."""
    found = {}
    for n in mat.node_tree.nodes:
        if n.type != "TEX_IMAGE":
            continue
        for out in n.outputs:
            for l in out.links:
                tgt = l.to_socket.name
                tnode = l.to_node
                if tnode.type == "NORMAL_MAP":
                    found["NOR"] = n
                elif tgt == "Base Color":
                    found["ALB"] = n
                elif tgt == "Metallic":
                    found["MET"] = n
                elif tgt == "Roughness":
                    found["RGH"] = n
    return found


JOB_LAYERS = []


def main():
    global JOB_LAYERS
    job, job_dir = args()
    JOB_LAYERS = job["layers"]
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    blend = job["template_blend"] if os.path.isabs(job["template_blend"]) else os.path.join(root, job["template_blend"])
    bpy.ops.wm.open_mainfile(filepath=blend)
    out_dir = job["out_dir"] if os.path.isabs(job["out_dir"]) else os.path.join(root, job["out_dir"])
    os.makedirs(out_dir, exist_ok=True)

    tex_objs = {o.name: o for o in bpy.data.objects if o.name.startswith("TransferTexture_")}
    if not tex_objs:
        raise SystemExit("Template has no TransferTexture_* objects")
    proto = next(iter(tex_objs.values()))
    makeup_parent = proto.parent
    wanted = {}
    for L in job["layers"]:
        name = f"TransferTexture_{L['region']}_{int(L['index']):02d}"
        wanted[name] = L

    # create missing TransferTexture objects by duplicating a prototype (same shell mesh + UVs)
    for name, L in wanted.items():
        if name in tex_objs:
            continue
        src = tex_objs.get(f"TransferTexture_{L['region']}_01", proto)
        dup = src.copy()
        dup.data = src.data.copy()
        dup.name = name
        dup.data.name = name
        mat = src.active_material.copy()
        mat.name = name + "_Mat"
        dup.data.materials.clear()
        dup.data.materials.append(mat)
        for col in src.users_collection:
            col.objects.link(dup)
        dup.parent = makeup_parent
        tex_objs[name] = dup

    # delete TransferTexture objects that we don't use (otherwise Studio imports sample decals too)
    for name, o in list(tex_objs.items()):
        if name not in wanted:
            bpy.data.objects.remove(o, do_unlink=True)
            tex_objs.pop(name)

    # assign our textures
    report = []
    for name, L in wanted.items():
        o = tex_objs[name]
        mat = o.active_material
        if mat.users > 1:  # never share materials between decals
            mat = mat.copy()
            o.active_material = mat
        mat.name = name + "_Mat"
        nodes = classify_tex_nodes(mat)
        for key in ("ALB", "MET", "RGH", "NOR"):
            path = L.get(key)
            if not path:
                continue
            path = path if os.path.isabs(path) else os.path.join(root, path)
            node = nodes.get(key)
            if node is None:
                report.append(f"{name}: no {key} node in template material, skipped")
                continue
            img = bpy.data.images.load(path, check_existing=False)
            img.name = os.path.basename(path)
            if key != "ALB":
                img.colorspace_settings.name = "Non-Color"
            else:
                img.alpha_mode = "STRAIGHT"
            node.image = img
        report.append(f"{name}: textures assigned")

    if not job.get("keep_brows", True):
        for n in ("Eyebrows", "Eyelashes", "Eyebrows_InnerCage", "Eyebrows_OuterCage",
                  "Eyelashes_InnerCage", "Eyelashes_OuterCage"):
            o = bpy.data.objects.get(n)
            if o:
                bpy.data.objects.remove(o, do_unlink=True)

    # unpack everything so FBX 'Copy + Embed' finds real files
    tex_dir = os.path.join(out_dir, "_fbx_textures")
    os.makedirs(tex_dir, exist_ok=True)
    for img in bpy.data.images:
        if img.packed_file:
            img.filepath_raw = os.path.join(tex_dir, img.name if img.name.lower().endswith(".png") else img.name + ".png")
            img.save()
            img.unpack(method="REMOVE")

    base = job.get("basename", "makeup")
    fbx = os.path.join(out_dir, f"{base}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx, use_selection=False, path_mode="COPY", embed_textures=True,
        apply_scale_options="FBX_SCALE_UNITS", add_leaf_bones=False, bake_anim=False,
        use_custom_props=True, use_armature_deform_only=True, object_types={"ARMATURE", "MESH", "EMPTY"},
    )
    report.append(f"FBX: {fbx}")
    # one FBX per item (e.g. Left / Right) so each upload holds exactly ONE makeup decal
    if len(wanted) > 1:
        for name, L in wanted.items():
            label = re.sub(r"[^A-Za-z0-9]+", "", str(L.get("label") or name))
            for lc in bpy.context.view_layer.layer_collection.children:
                lc.exclude = False
            for o in bpy.data.objects:  # cages are hidden in the template: make everything selectable
                o.hide_select = False; o.hide_viewport = False
                try: o.hide_set(False)
                except RuntimeError: pass
            bpy.ops.object.select_all(action="DESELECT")
            for o in bpy.data.objects:
                if o.name.startswith("TransferTexture_") and o.name != name:
                    continue
                try: o.select_set(True)
                except RuntimeError: pass
            one = os.path.join(out_dir, f"{base}_{label}.fbx")
            bpy.ops.export_scene.fbx(
                filepath=one, use_selection=True, path_mode="COPY", embed_textures=True,
                apply_scale_options="FBX_SCALE_UNITS", add_leaf_bones=False, bake_anim=False,
                use_custom_props=True, use_armature_deform_only=True, object_types={"ARMATURE", "MESH", "EMPTY"},
            )
            report.append(f"FBX ({label}): {one}")
    if job.get("export_glb", True):
        glb = os.path.join(out_dir, f"{base}.glb")
        try:
            bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_extras=True, export_skins=True,
                                      export_def_bones=True, export_animations=False)
            report.append(f"GLB: {glb}")
        except Exception as e:  # pragma: no cover
            report.append(f"GLB export skipped: {e}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, f"{base}.blend"), compress=True)

    if job.get("render", True):
        render_previews(out_dir, base, report, job.get("view_side", "left"))
    if job.get("preview_uv"):
        try:
            export_preview_glb(out_dir, job["preview_uv"], report)
        except Exception as e:  # never fail the build because of the web preview
            report.append(f"preview.glb skipped: {e}")
    json.dump({"report": report}, open(os.path.join(out_dir, "blender_report.json"), "w"), indent=1)
    print("\n".join(report))


def export_preview_glb(out_dir, preview_uv, report):
    """Web preview for the dashboard: head + eyes + hair, with the makeup already composited into the
    head's colour map (same UV layout), so there are no coincident transparent shells to z-fight."""
    keep = {"TransferTarget_FullHead", "FullHead_Eyes", "FullHead_Hair"}
    for o in list(bpy.data.objects):
        o.select_set(False)
    head = bpy.data.objects.get("TransferTarget_FullHead")
    if head is None:
        raise RuntimeError("no head")
    img = bpy.data.images.load(preview_uv, check_existing=False)
    mat = head.active_material.copy()
    head.active_material = mat
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and "_ALB" in n.image.name:
            n.image = img
    sel = []
    for name in keep:
        o = bpy.data.objects.get(name)
        if o:
            o.hide_set(False)
            o.select_set(True)
            sel.append(o)
    bpy.context.view_layer.objects.active = head
    path = os.path.join(out_dir, "preview.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_skins=False,
                              export_animations=False, export_apply=True, export_image_format="JPEG",
                              export_jpeg_quality=88)
    report.append(f"preview.glb ({os.path.getsize(path) // 1024} KB)")


def render_previews(out_dir, base, report, view_side="left"):
    scene = bpy.context.scene
    # hide cages & helpers
    for o in bpy.data.objects:
        # cages/helpers are invisible in Roblox; template brow/lash cards have no alpha in Blender
        # and would cover the lash line, so they are hidden in the preview only.
        if "Cage" in o.name or o.type in ("EMPTY", "ARMATURE") or o.name in ("Eyebrows", "Eyelashes"):
            o.hide_render = True
    head = bpy.data.objects.get("TransferTarget_FullHead")
    if head is None:
        report.append("render skipped: no head")
        return
    from mathutils import Vector
    # Makeup shells share identical geometry. Roblox composites them through WrapTextureTransfer,
    # but a ray tracer only sees one of several coincident surfaces -> inflate each shell a hair
    # (preview only; the FBX was already exported untouched). Order: face < eyes < lips.
    order = {"Face": 0, "Eyes": 1, "Lips": 2}
    hidden = {f"TransferTexture_{L['region']}_{int(L['index']):02d}" for L in JOB_LAYERS if L.get("preview") is False}
    for n in hidden:
        o = bpy.data.objects.get(n)
        if o:
            o.hide_render = True
    shells = sorted([o for o in bpy.data.objects if o.name.startswith("TransferTexture_") and o.name not in hidden],
                    key=lambda o: (order.get(o.name.split("_")[1], 3), o.name))
    for i, o in enumerate(shells):
        if o.active_material:
            try:
                o.active_material.surface_render_method = "BLENDED"
            except Exception:
                pass
        mod = o.modifiers.new("preview_offset", "DISPLACE")
        mod.strength = 0.0012 * (i + 1) * max(o.dimensions)
        mod.mid_level = 0.0
    scene.cycles.transparent_max_bounces = 32
    def bounds(o):
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        return (Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb))),
                Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb))))
    cmin, cmax = bounds(head)
    size = cmax.x - cmin.x  # head width frames the face consistently (neck/hair excluded)
    center = (cmin + cmax) / 2
    eyes = bpy.data.objects.get("FullHead_Eyes")
    if eyes is not None:
        emin, emax = bounds(eyes)
        center.z = (emin.z + emax.z) / 2 - size * 0.22  # between eyes and mouth
    # figure out which horizontal axis the face points to (-Y in Blender convention)
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 85
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    for lname, loc, energy in (("Key", (-1.2, -2.2, 1.4), 650), ("Rim", (1.6, 1.4, 1.2), 380), ("FillL", (1.8, -1.6, 0.2), 300)):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy * (size ** 2)
        ld.size = size * 1.5
        lo = bpy.data.objects.new(lname, ld)
        lo.location = center + Vector(loc) * size * 1.6
        lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)
    world = bpy.data.worlds.new("PreviewWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.09, 0.07, 0.11, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    scene.world = world
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    scene.render.film_transparent = False
    # AgX keeps light colours (silver, white, pastel) from blowing out to flat white under the key light,
    # so the still renders look like the 3D viewer / Roblox instead of overexposed
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.0
    shots = {"front": 0, "three_quarter": 32, "side": 70}
    dist = size * 3.6
    for nm, ang in shots.items():
        a = math.radians(ang if view_side != "right" else -ang)  # look at the side that carries the design
        cam.location = center + Vector((math.sin(a) * dist, -math.cos(a) * dist, size * 0.08))
        cam.rotation_euler = (center + Vector((0, 0, size * 0.02)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(out_dir, f"render_{nm}.png")
        bpy.ops.render.render(write_still=True)
        report.append(f"render: render_{nm}.png")


if __name__ == "__main__":
    main()
