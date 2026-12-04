"""List, build or publish the image catalog using one commit SHA."""

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["matrix", "deployments", "names", "build", "push"])
    parser.add_argument("--registry")
    parser.add_argument("--sha")
    args = parser.parse_args()
    images = json.loads((ROOT / "config" / "images.json").read_text(encoding="utf-8"))
    if len({image["module"] for image in images}) != len(images):
        parser.error("Image names must be unique")
    for image in images:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", image["module"]):
            parser.error(f"Invalid module name {image['module']}")
        if not (ROOT / image["dockerfile"]).is_file():
            parser.error(f"Missing Dockerfile {image['dockerfile']}")
    if args.action == "matrix":
        print(json.dumps({"include": images}, separators=(",", ":")))
        return
    if args.action == "deployments":
        print("\n".join(image["module"] for image in images if image["deployment"]))
        return
    if args.action == "names":
        print("\n".join(image["module"] for image in images))
        return
    if not args.registry or not re.fullmatch(r"[a-z0-9.:-]+(/[a-z0-9._-]+)+", args.registry):
        parser.error("Give a registry and image path prefix via --registry")
    if not args.sha or not re.fullmatch(r"[a-f0-9]{40}", args.sha):
        parser.error("Give the full commit SHA via --sha")
    for image in images:
        tag = f"{args.registry}/{image['module']}:{args.sha}"
        arguments = ["build", "--file", image["dockerfile"], "--tag", tag, "."] if args.action == "build" else ["push", tag]
        subprocess.run(["docker", *arguments], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
