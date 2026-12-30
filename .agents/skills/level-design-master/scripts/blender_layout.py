"""Convertir le couple scene.obj et geometry.json avec Blender 5 en arrière-plan."""

import json
from math import radians
from pathlib import Path
import sys


def main():
    import bpy
    from mathutils import Vector
    if not bpy.app.background or bpy.data.filepath or "--factory-startup" not in sys.argv:
        raise RuntimeError("Lancer en arrière-plan depuis les réglages d’usine, sans ouvrir de fichier")
    source, output = (Path(p).resolve() for p in sys.argv[sys.argv.index("--")+1:])
    if output.suffix.lower() != ".blend" or output.exists() or output.is_symlink():
        raise ValueError("Choisir un nouveau fichier .blend")
    data = json.loads((source/"geometry.json").read_text(encoding="utf-8"))
    if (data["unit"], data["up"]) != ("m", "Y"):
        raise ValueError("Coordonnées attendues en mètres avec Y vertical")
    # Seul l’état transitoire du processus de conversion est initialisé.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.name = data["name"]
    bpy.ops.wm.obj_import(filepath=str(source/"scene.obj"), forward_axis="NEGATIVE_Z", up_axis="Y",
                          use_split_objects=True)
    boxes = {b["id"]: b for b in data["volumes"]}
    if set(bpy.data.objects.keys()) != set(boxes):
        raise ValueError("L’OBJ et les volumes JSON diffèrent")
    colors = dict(floor=(.055,.16,.20), wall=(.23,.40,.44), prop=(.67,.28,.10), attachment=(1,.74,.38),
                  start=(.10,1,.54), exit=(.85,1,1), enemy=(1,.09,.04), key=(1,.66,.04), lock=(1,.36,.02))
    groups, materials = {}, {}
    for kind, color in colors.items():
        group = bpy.data.collections.new(kind)
        scene.collection.children.link(group)
        groups[kind] = group
        mat = bpy.data.materials.new(kind)
        if mat.node_tree is None:
            mat.use_nodes = True
        shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Base Color"].default_value = (*color,1)
        shader.inputs["Roughness"].default_value = .78
        mat.diffuse_color = (*color,1)
        materials[kind] = mat

    def decorate(o, kind):
        for g in list(o.users_collection):
            g.objects.unlink(o)
        groups[kind].objects.link(o)
        o.data.materials.clear()
        o.data.materials.append(materials[kind])
        o.color = materials[kind].diffuse_color

    props = {p["id"]: p for p in data["props"]}
    for v in boxes.values():
        o = bpy.data.objects[v["id"]]
        x,y,z = v["center"]
        sx,sy,sz = v["size"]
        corners = [o.matrix_world @ Vector(p) for p in o.bound_box]
        center = sum(corners,Vector())/8
        dim = Vector([max(a)-min(a) for a in zip(*corners)])
        if (center-Vector((x,-z,y))).length > .001 or (dim-Vector((sx,sz,sy))).length > .001:
            raise ValueError(f"Échelle ou axes incorrects • {o.name} • {center} • {dim}")
        decorate(o,v["kind"])
        o["volume"] = v["id"]
        if v.get("prop"):
            p = props[v["prop"]]
            o["prop_id"] = p["id"]
            o["support"] = p["on"] or ""
            o["groupe"] = p["group"]
            o["cap_plan"] = float(p["yaw_deg"])
            o.name = p["kind"]+" • "+v["id"]
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    cell = data["cell_m"]
    for m in data["markers"]+[dict(g,kind="lock",id=f"porte-{i}") for i,g in enumerate(data["locks"],1)]:
        x,y,z = m["position"]
        kind = m["kind"]
        # Les marqueurs restent séparés de la géométrie du niveau.
        if kind == "lock":
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x,-z,1.1))
            o = bpy.context.object
            o.dimensions = (.78*cell,.78*cell,2.2)
        elif kind == "enemy":
            bpy.ops.mesh.primitive_cone_add(vertices=4,radius1=.37*cell,radius2=0,depth=1.8,
                                            location=(x,-z,.9))
            o = bpy.context.object
            o.rotation_euler.z = -radians(m["yaw_deg"])
        else:
            bpy.ops.mesh.primitive_cylinder_add(vertices=12,radius=.42*cell,depth=1.4,location=(x,-z,.7))
            o = bpy.context.object
        o.name = kind+" • "+m["id"]
        o["marqueur"] = json.dumps(m,ensure_ascii=False)
        decorate(o,kind)
    w,h = [v*cell for v in data["grid_size"]]
    focus = Vector((w/2,-h/2,1))
    span = max(w,h,5)
    bpy.ops.object.camera_add(location=focus+Vector((.19,-.76,1.35))*span)
    cam = scene.camera = bpy.context.object
    cam.rotation_euler = (focus-cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.28*max(w,h*1.72)
    cam.data.clip_end = span*6
    bpy.ops.object.light_add(type="SUN",location=(0,0,30))
    sun = bpy.context.object
    sun.data.energy = 2.8
    sun.rotation_euler = (radians(23),radians(-18),radians(-30))
    scene.world = bpy.data.worlds.new("Ambiance")
    scene.world.color = (.15,.19,.24)
    scene.render.resolution_x, scene.render.resolution_y = 1600,900
    scene.render.resolution_percentage = 100
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.region_3d.view_location = focus
                view.region_3d.view_distance = span
                view.region_3d.view_perspective = "CAMERA"
                view.overlay.show_overlays = False
                view.shading.color_type = "MATERIAL"
                view.shading.show_cavity = True
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    print(f"{len(boxes)} volumes vérifiés • {len(data['markers'])} marqueurs • {len(data['locks'])} accès")


if __name__ == "__main__":
    main()
