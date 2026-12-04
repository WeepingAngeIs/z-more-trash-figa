#!/usr/bin/env python3
"""Read-only Figura asset checks; optionally compare BB5-to-BB4 animation semantics.

Uses only Python's standard library. This is static validation, not a claim of
Minecraft/Figura runtime testing. Official parser conventions are documented in
the resulting report, independently of the model's build script.
"""
import argparse
import base64
import collections
import datetime
import hashlib
import json
import math
from pathlib import Path
import struct


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def index(doc):
    elements = {item["uuid"]: item for item in doc["elements"]}
    metadata = {item["uuid"]: item for item in doc.get("groups", [])}
    groups, references, paths = {}, [], {}

    def walk(nodes, path):
        for node in nodes:
            if isinstance(node, str):
                references.append(node)
                paths[node] = path
            else:
                group = {**metadata.get(node["uuid"], {}), **node}
                name = path + "/" + group["name"]
                groups[group["uuid"]] = group
                walk(group.get("children", []), name)

    walk(doc["outliner"], "")
    return elements, groups, references, paths


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


def subtract(a, b):
    return [x - y for x, y in zip(a, b)]


def fp32(value, fallback=0):
    text = str(value).strip()
    number = float(text) if text else fallback
    return struct.unpack(">f", struct.pack(">f", number))[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("avatar", type=Path)
    ap.add_argument("--source-model", type=Path)
    ap.add_argument("--source-things", type=Path)
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    failures = []
    report = {
        "status": "pass",
        "scope": "Static geometry, texture, graph and animation semantics; no native Minecraft runtime claim",
        "verified_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "models": {},
        "sources": [
            "https://github.com/FiguraMC/Figura/blob/1.20/common/src/main/java/org/figuramc/figura/parsers/BlockbenchCommonTypes.java",
            "https://github.com/FiguraMC/Figura/blob/0.1.5/common/src/main/java/org/figuramc/figura/parsers/AvatarMetadataParser.java",
            "https://github.com/FiguraMC/Figura/blob/0.1.5/common/src/main/java/org/figuramc/figura/utils/PathUtils.java",
        ],
    }
    docs = {}
    for path in sorted((args.avatar / "models").glob("*.bbmodel")):
        doc = read_json(path)
        docs[path.name] = doc
        elements, groups, refs, paths = index(doc)
        prefix = path.name + ": "
        if len(elements) != len(doc["elements"]):
            failures.append(prefix + "duplicate element UUIDs")
        for label, bad in [
            ("unknown references", set(refs) - set(elements)),
            ("unreferenced elements", set(elements) - set(refs)),
            ("multiple parents", [k for k, v in collections.Counter(refs).items() if v > 1]),
            ("group/element UUID collision", set(groups) & set(elements)),
        ]:
            if bad:
                failures.append(prefix + label + ": " + str(sorted(bad)))
        texture_matches = []
        for i, texture in enumerate(doc["textures"]):
            raw = base64.b64decode(texture["source"].split(",", 1)[1], validate=True)
            external = (path.parent / texture["relative_path"]).resolve()
            match = external.is_relative_to(args.avatar.resolve()) and external.is_file() and raw == external.read_bytes()
            size = list(struct.unpack(">II", raw[16:24])) if raw.startswith(b"\x89PNG\r\n\x1a\n") else None
            texture_matches.append({"name": texture["name"], "bytes_identical": match, "png_dimensions": size})
            if not match:
                failures.append(prefix + "embedded/external texture mismatch: " + texture["name"])
            if size != [texture.get("width"), texture.get("height")]:
                failures.append(prefix + "PNG metadata size mismatch: " + texture["name"])
        face_count = 0
        for element in elements.values():
            for key in ("origin", "rotation", "from", "to"):
                value = element.get(key)
                if value is not None and (len(value) != 3 or not all(isinstance(n, (int, float)) and math.isfinite(n) for n in value)):
                    failures.append(prefix + "invalid vector: " + element["uuid"] + "/" + key)
            for face in element.get("faces", {}).values():
                texture = face.get("texture")
                if texture is not None and (not isinstance(texture, int) or not 0 <= texture < len(doc["textures"])):
                    failures.append(prefix + "invalid texture index: " + element["uuid"])
                if element["type"] == "mesh":
                    ids = face.get("vertices", [])
                    if not 3 <= len(ids) <= 4:
                        failures.append(prefix + "mesh face is not a triangle/quad: " + element["uuid"])
                    if any(v not in element["vertices"] or v not in face.get("uv", {}) for v in ids):
                        failures.append(prefix + "missing mesh vertex/UV: " + element["uuid"])
                face_count += 1
        for animation in doc.get("animations", []):
            for uid, track in animation.get("animators", {}).items():
                if track.get("type") == "bone" and uid not in groups:
                    failures.append(prefix + "dangling animation: " + animation["name"] + "/" + uid)
        report["models"][path.name] = {
            "sha256": sha(path), "elements": len(elements), "groups": len(groups),
            "faces": face_count, "animations": len(doc.get("animations", [])),
            "texture_checks": texture_matches,
        }

    metadata = read_json(args.avatar / "avatar.json")
    scripts = metadata.get("autoScripts", [])
    for script in scripts:
        normalized = script.removesuffix(".lua").replace(".", "/")
        if not (args.avatar / (normalized + ".lua")).is_file():
            failures.append("autoScripts entry does not resolve: " + script)
    report["autoScripts"] = {"field_valid": True, "entries": scripts, "files_present": all((args.avatar / (s.removesuffix('.lua').replace('.', '/') + '.lua')).is_file() for s in scripts)}

    if args.source_model:
        source = read_json(args.source_model)
        target = docs["model.bbmodel"]
        if not source["meta"]["format_version"].startswith("5.") or not target["meta"]["format_version"].startswith("4."):
            failures.append("Animation parity requires a BB5 source and BB4 target")
        source_anims = source.get("animations", [])
        target_anims = target.get("animations", [])
        counters = {"animations": len(source_anims), "data_points": 0, "numeric_components": 0, "bezier_value_components": 0}
        if len(source_anims) != len(target_anims):
            failures.append("animation count differs from source")
        for before, after in zip(source_anims, target_anims):
            label = "animation " + before["name"]
            if set(before) != set(after):
                failures.append(label + ": fields differ")
            for key in before:
                if key != "animators" and before[key] != after.get(key):
                    failures.append(label + ": changed field " + key)
            tracks = before.get("animators", {})
            new_tracks = after.get("animators", {})
            if tracks.keys() != new_tracks.keys():
                failures.append(label + ": track set differs")
            for uid, old_track in tracks.items():
                new_track = new_tracks.get(uid, {})
                for key in old_track:
                    if key != "keyframes" and old_track[key] != new_track.get(key):
                        failures.append(label + ": changed track field " + key)
                old_keys = old_track.get("keyframes", [])
                new_keys = new_track.get("keyframes", [])
                if len(old_keys) != len(new_keys):
                    failures.append(label + ": keyframe count differs")
                for old, new in zip(old_keys, new_keys):
                    # Official Figura BB5 parser maps rotation XY and position X.
                    flipped = {"rotation": {0, 1}, "position": {0}}.get(old["channel"], set())
                    for key in old:
                        if key not in ("data_points", "bezier_left_value", "bezier_right_value") and old[key] != new.get(key):
                            failures.append(label + ": changed timing/control field " + key)
                    if len(old.get("data_points", [])) != len(new.get("data_points", [])):
                        failures.append(label + ": data point count differs")
                    for x, y in zip(old.get("data_points", []), new.get("data_points", [])):
                        counters["data_points"] += 1
                        for axis, name in enumerate("xyz"):
                            if name not in x:
                                continue
                            fallback = 1 if old["channel"] == "scale" else 0
                            expected = fp32(x[name], fallback) * (-1 if axis in flipped else 1)
                            actual = fp32(y[name], fallback)
                            counters["numeric_components"] += 1
                            if expected != actual:
                                failures.append(label + ": keyframe semantic mismatch " + old["uuid"] + "/" + name)
                    for field in ("bezier_left_value", "bezier_right_value"):
                        if len(old.get(field, [])) != len(new.get(field, [])):
                            failures.append(label + ": Bezier value count differs")
                        for axis, (x, y) in enumerate(zip(old.get(field, []), new.get(field, []))):
                            expected = fp32(x) * (-1 if axis in flipped else 1)
                            counters["numeric_components"] += 1
                            counters["bezier_value_components"] += 1
                            if expected != fp32(y):
                                failures.append(label + ": Bezier semantic mismatch " + old["uuid"])
        counters.update({"source_sha256": sha(args.source_model), "precision": "exact IEEE754 float32, matching Figura serialized animation data", "timing_and_control_fields_unchanged": not any("timing/control" in f or "changed field" in f or "changed track field" in f for f in failures)})
        report["animation_semantic_parity"] = counters

        source_ids = {e["uuid"] for e in source["elements"]}
        added = [e for e in target["elements"] if e["uuid"] not in source_ids]
        bad_winding = []
        added_face_count = 0
        for element in added:
            for fid, face in element["faces"].items():
                points = [element["vertices"][v] for v in face["vertices"]]
                normal = cross(subtract(points[1], points[0]), subtract(points[2], points[0]))
                added_face_count += 1
                if normal[2] >= -1e-12 or abs(normal[0]) > 1e-9 or abs(normal[1]) > 1e-9:
                    bad_winding.append({"mesh": element["name"], "face": fid, "normal": normal})
        if bad_winding:
            failures.append("authored front mesh faces have invalid/outward winding: " + json.dumps(bad_winding))
        report["authored_front_meshes"] = {"meshes": len(added), "faces": added_face_count, "all_face_negative_z": not bad_winding, "problems": bad_winding}
        hairline = next((e for e in added if e["name"] == "pink_crown_hairline"), None)
        if hairline:
            edges = collections.Counter()
            for face in hairline["faces"].values():
                ids = face["vertices"]
                for a, b in zip(ids, ids[1:] + ids[:1]):
                    edges[tuple(sorted((a, b)))] += 1
            euler = len(hairline["vertices"]) - len(edges) + len(hairline["faces"])
            manifold = all(count in (1, 2) for count in edges.values()) and euler == 1
            report["crown_hairline"] = {
                "vertices": len(hairline["vertices"]), "triangles": len(hairline["faces"]),
                "boundary_edges": sum(count == 1 for count in edges.values()),
                "interior_edges": sum(count == 2 for count in edges.values()),
                "manifold_disk": manifold,
            }
            if not manifold:
                failures.append("crown hairline triangulation is not a manifold disk")

    main_doc = docs["model.bbmodel"]
    things_doc = docs["things.bbmodel"]
    me, mg, mr, mp = index(main_doc)
    te, tg, tr, tp = index(things_doc)
    head = [me[uid] for uid in mr if mp[uid].startswith("/whole/body/head/hed")]
    clone_results = {}
    for root_name in ("Portrait", "Skull"):
        copies = [te[uid] for uid in tr if tp[uid].startswith("/" + root_name + "/") or tp[uid] == "/" + root_name]
        correct = len(head) == len(copies)
        for original, duplicate in zip(head, copies):
            correct &= original["name"] == duplicate["name"] and original["type"] == duplicate["type"]
            if original["type"] == "mesh":
                for key, vertex in original["vertices"].items():
                    a = [x + y for x, y in zip(vertex, original["origin"])]
                    b = [x + y for x, y in zip(duplicate["vertices"][key], duplicate["origin"])]
                    correct &= all(abs(x - y - wanted) < 1e-9 for x, y, wanted in zip(b, a, (0, -21, 0)))
            else:
                for key in ("from", "to"):
                    correct &= all(abs(x - y - wanted) < 1e-9 for x, y, wanted in zip(duplicate[key], original[key], (0, -21, 0)))
        root_group = next(g for g in things_doc["outliner"] if g["name"] == root_name)
        result = {"elements": len(copies), "geometry_is_head_shifted_minus_21_y": correct, "root_origin": root_group["origin"]}
        if args.source_things:
            previous = next(g for g in read_json(args.source_things)["outliner"] if g["name"] == root_name)
            result["original_root_origin_preserved"] = root_group["origin"] == previous["origin"]
            if not result["original_root_origin_preserved"]:
                failures.append(root_name + ": original special-parent root origin changed")
        clone_results[root_name] = result
        if not correct:
            failures.append(root_name + ": cloned head geometry differs from required offset")
    report["portrait_and_skull"] = clone_results
    report["failures"] = failures
    report["status"] = "pass" if not failures else "fail"
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(text)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
