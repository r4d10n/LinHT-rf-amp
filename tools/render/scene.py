"""Blender (Cycles) product-render helper.

    blender -b -P tools/render/scene.py -- --out hero.png \
        --add board.glb --add base.stl:alu_black --add lid.stl:alu_clear@0.35 \
        --az 35 --el 28 [--dist 1.4] [--res 1600x1200] [--samples 96] [--explode name=dz ...]

--add PATH[:MATERIAL[@ALPHA]][+dx,dy,dz]   GLB/GLTF keep their own materials (KiCad export);
STL parts (in mm, same origin as the KiCad board export) get a named material.
Units: everything is converted to metres like the KiCad GLB.
"""
import math
import sys

import bpy
from mathutils import Vector

MATS = {
    "alu_black": dict(color=(0.02, 0.02, 0.022), metallic=1.0, rough=0.42),
    "alu_clear": dict(color=(0.78, 0.79, 0.80), metallic=1.0, rough=0.33),
    "alu_blue": dict(color=(0.03, 0.10, 0.32), metallic=1.0, rough=0.38),
    "alu_red": dict(color=(0.35, 0.02, 0.02), metallic=1.0, rough=0.38),
    "steel": dict(color=(0.55, 0.55, 0.56), metallic=1.0, rough=0.25),
    "tim": dict(color=(0.25, 0.42, 0.62), metallic=0.0, rough=0.8),
    "plastic_black": dict(color=(0.015, 0.015, 0.015), metallic=0.0, rough=0.5),
    "plastic_grey": dict(color=(0.35, 0.36, 0.37), metallic=0.0, rough=0.55),
    "brass": dict(color=(0.80, 0.62, 0.25), metallic=1.0, rough=0.3),
}


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = dict(out="render.png", add=[], az=35.0, el=28.0, dist=1.05, res="1600x1200", samples=96, look=None, bg="studio", fov=28.0)
    i = 0
    while i < len(argv):
        k = argv[i].lstrip("-")
        v = argv[i + 1]
        if k == "add":
            a["add"].append(v)
        elif k in ("az", "el", "dist", "fov", "exposure"):
            a[k] = float(v)
        elif k == "samples":
            a[k] = int(v)
        else:
            a[k] = v
        i += 2
    return a


def make_mat(name, alpha=1.0):
    spec = MATS[name]
    m = bpy.data.materials.new(name + f"_{alpha}")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*spec["color"], 1)
    b.inputs["Metallic"].default_value = spec["metallic"]
    b.inputs["Roughness"].default_value = spec["rough"]
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND"
    return m


def import_part(spec):
    off = (0, 0, 0)
    if "+" in spec:
        spec, o = spec.rsplit("+", 1)
        off = tuple(float(x) for x in o.split(","))
    path, _, mat = spec.partition(":")
    alpha = 1.0
    if "@" in mat:
        mat, al = mat.split("@")
        alpha = float(al)
    before = set(bpy.data.objects)
    if path.lower().endswith((".glb", ".gltf")):
        bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
    elif path.lower().endswith((".wrl", ".x3d")):
        # KiCad VRML export (mm, Y up, origin at board centre) keeps component colours.
        import addon_utils
        addon_utils.enable("io_scene_x3d")
        bpy.ops.import_scene.x3d(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
        root = bpy.data.objects.new("vrml_root", None)
        bpy.context.scene.collection.objects.link(root)
        for o in new:
            if o.parent is None:
                o.parent = root
        root.scale = (0.001, 0.001, 0.001)
        root.rotation_euler = (math.radians(90), 0, math.radians(180))  # -> x east, y north, z up
        for o in new:
            if o.type == "MESH":
                for m in o.data.materials:
                    if m and m.use_nodes and "Principled BSDF" in m.node_tree.nodes:
                        b = m.node_tree.nodes["Principled BSDF"]
                        c = b.inputs["Base Color"].default_value
                        # metallic-looking greys/golds from the KiCad palette
                        if abs(c[0] - c[1]) < 0.06 and abs(c[1] - c[2]) < 0.08 and c[0] > 0.6:
                            b.inputs["Metallic"].default_value = 0.9
                            b.inputs["Roughness"].default_value = 0.3
                        elif c[0] > 0.7 and c[1] > 0.55 and c[2] < 0.55:
                            b.inputs["Metallic"].default_value = 1.0
                            b.inputs["Roughness"].default_value = 0.28
        new.append(root)
    else:
        if hasattr(bpy.ops.wm, "stl_import"):
            bpy.ops.wm.stl_import(filepath=path, global_scale=0.001)
        else:
            bpy.ops.import_mesh.stl(filepath=path, global_scale=0.001)
        new = [o for o in bpy.data.objects if o not in before]
        # KiCad GLB is Y-up converted by the importer to Z-up with board in XY; STL from CadQuery uses
        # x right, y = -KiCad y (already handled by the generator), z up.
        m = make_mat(mat or "alu_black", alpha)
        for o in new:
            o.data.materials.clear()
            o.data.materials.append(m)
            for p in o.data.polygons:
                p.use_smooth = False
            mod = o.modifiers.new("bevel", "BEVEL")
            mod.width = 0.00015
            mod.segments = 2
            mod.limit_method = "ANGLE"
    roots = [o for o in new if o.parent is None]
    for o in roots:
        o.location = o.location + Vector(off) * 0.001
    bpy.context.view_layer.update()
    return new


def bounds(objs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    bpy.context.view_layer.update()
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
            hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
    return lo, hi


def main():
    a = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    objs = []
    for spec in a["add"]:
        objs += import_part(spec)
    lo, hi = bounds(objs)
    ctr = (lo + hi) / 2
    size = (hi - lo).length

    # ground plane
    bpy.ops.mesh.primitive_plane_add(size=size * 40, location=(ctr.x, ctr.y, lo.z - 0.00002))
    plane = bpy.context.object
    pm = bpy.data.materials.new("floor")
    pm.use_nodes = True
    bs = pm.node_tree.nodes["Principled BSDF"]
    floor_col = (0.045, 0.048, 0.055, 1) if a["bg"] == "dark" else (0.42, 0.43, 0.45, 1)
    bs.inputs["Base Color"].default_value = floor_col
    bs.inputs["Roughness"].default_value = 0.55
    plane.data.materials.append(pm)

    # world
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.02, 0.025, 1) if a["bg"] == "dark" else (0.55, 0.57, 0.60, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.25 if a["bg"] == "dark" else 0.45
    sc.world = w

    def area(loc, energy, sz, color=(1, 1, 1)):
        bpy.ops.object.light_add(type="AREA", location=loc)
        L = bpy.context.object
        L.data.energy = energy
        L.data.size = sz
        L.data.color = color
        d = ctr - Vector(loc)
        L.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    k = size
    area((ctr.x - 1.2 * k, ctr.y - 1.0 * k, ctr.z + 1.6 * k), 4.0 * k * k * 40, 1.2 * k, (1.0, 0.97, 0.93))
    area((ctr.x + 1.5 * k, ctr.y + 0.6 * k, ctr.z + 1.0 * k), 1.6 * k * k * 40, 1.5 * k, (0.92, 0.96, 1.0))
    area((ctr.x + 0.2 * k, ctr.y + 1.6 * k, ctr.z + 0.5 * k), 1.2 * k * k * 40, 1.0 * k)

    az, el = math.radians(a["az"]), math.radians(a["el"])
    fov = math.radians(a["fov"])
    d = a["dist"] * (size / 2) / math.tan(fov / 2)
    cam_loc = ctr + Vector((d * math.cos(el) * math.sin(az), -d * math.cos(el) * math.cos(az), d * math.sin(el)))
    bpy.ops.object.camera_add(location=cam_loc)
    cam = bpy.context.object
    cam.data.angle = fov
    cam.data.clip_start = d / 100
    cam.data.clip_end = d * 20
    cam.rotation_euler = (ctr - cam_loc).to_track_quat("-Z", "Y").to_euler()
    cam.data.dof.use_dof = False
    sc.camera = cam

    rx, ry = (int(x) for x in a["res"].split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    sc.render.engine = "CYCLES"
    sc.cycles.samples = a["samples"]
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = False   # distro Blender builds ship without OpenImageDenoise
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.max_bounces = 6
    sc.view_settings.view_transform = "Filmic" if "Filmic" in [i.identifier for i in type(sc.view_settings).bl_rna.properties["view_transform"].enum_items] else "Standard"
    sc.view_settings.exposure = float(a.get("exposure", -3.2))
    sc.render.filepath = a["out"]
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


main()
