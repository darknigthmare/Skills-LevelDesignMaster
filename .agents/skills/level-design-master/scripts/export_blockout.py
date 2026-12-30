"""Exporter une maquette validée dans un nouveau dossier local."""

import argparse
import json
from pathlib import Path
import sys
from audit import unique
import blockout
import geometry


def preview(r):
    template = Path(__file__).with_name("preview.html").read_text(encoding="utf-8")
    payload = json.dumps(r, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    # Aucun nom de fichier ni code fourni par le projet ne devient du HTML.
    return template.replace("__LAYOUT_DATA__", payload.replace("<", "\\u003c").replace(">", "\\u003e")
                            .replace("&", "\\u0026"))


def export(spec, directory):
    r = blockout.audit(spec)
    if r["issues"] or not r["complete"]:
        return r
    geom = geometry.build(r)
    files = {"layout.json": json.dumps(r, ensure_ascii=False, indent=2, allow_nan=False),
             "geometry.json": json.dumps(geom, ensure_ascii=False, indent=2, allow_nan=False),
             "scene.obj": geometry.obj(geom), "map.svg": geometry.svg(r), "play.html": preview(r)}
    directory = Path(directory)
    directory.mkdir()
    for name, text in files.items():
        with (directory/name).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
    return r


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        spec = json.loads(args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        r = export(spec, args.output)
        print(blockout.render(r))
        for issue in r["issues"]:
            print(f"[{issue['code']}] {issue['detail']}")
        if r["issues"] or not r["complete"]:
            print("Export suspendu • corriger la maquette avant de la livrer")
            return 1
        print(f"Maquette exportée • {args.output}")
        return 0
    except (OSError, ValueError, ArithmeticError, RecursionError) as err:
        print(f"Export impossible • {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
