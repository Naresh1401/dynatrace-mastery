"""Validate DynaKube manifests against the CRD published with a Dynatrace Operator release.

    python tools/validate_dynakube.py 04-kubernetes-and-cloud/manifests/*.yaml
    python tools/validate_dynakube.py --crd path/to/dynatrace-operator-crd.yaml FILES...

Without --crd, the CRD for OPERATOR_VERSION is downloaded from the GitHub release.
Validation is *strict*: an unknown field (a typo, or a field from another
apiVersion) is an error, the same way `kubectl apply --validate=strict` treats it.
Only DynaKube apiVersions the operator still serves are accepted.
"""

from __future__ import annotations

import argparse
import copy
import sys
import urllib.request
from pathlib import Path

import jsonschema
import yaml

OPERATOR_VERSION = "v1.11.1"
CRD_URL = (
    "https://github.com/Dynatrace/dynatrace-operator/releases/download/"
    f"{OPERATOR_VERSION}/dynatrace-operator-crd.yaml"
)


def load_crd(path: str | None) -> dict:
    if path:
        text = Path(path).read_text()
    else:
        with urllib.request.urlopen(CRD_URL, timeout=60) as resp:  # noqa: S310 (fixed https URL)
            text = resp.read().decode()
    for doc in yaml.safe_load_all(text):
        if doc and doc.get("kind") == "CustomResourceDefinition" and doc["metadata"]["name"] == "dynakubes.dynatrace.com":
            return doc
    raise SystemExit("dynakubes.dynatrace.com CRD not found")


def strict(schema: dict) -> dict:
    """Forbid unknown properties wherever the CRD lists them explicitly."""
    s = copy.deepcopy(schema)

    def walk(node):
        if isinstance(node, dict):
            if (
                node.get("type") == "object"
                and "properties" in node
                and "additionalProperties" not in node
                and not node.get("x-kubernetes-preserve-unknown-fields")
            ):
                node["additionalProperties"] = False
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(s)
    return s


def validators(crd: dict) -> dict[str, jsonschema.Validator]:
    out = {}
    for v in crd["spec"]["versions"]:
        if v.get("served"):
            schema = strict(v["schema"]["openAPIV3Schema"])
            # apiVersion/kind/metadata are checked by the API server itself, not the CRD schema
            schema["properties"]["metadata"] = {"type": "object"}
            out[f"dynatrace.com/{v['name']}"] = jsonschema.Draft7Validator(schema)
    return out


def validate_file(path: Path, by_version: dict) -> list[str]:
    errors = []
    for i, doc in enumerate(yaml.safe_load_all(path.read_text())):
        if not doc or doc.get("kind") != "DynaKube":
            continue
        api = doc.get("apiVersion")
        if api not in by_version:
            errors.append(f"{path}[{i}]: apiVersion {api!r} is not served by operator {OPERATOR_VERSION} "
                          f"(served: {', '.join(sorted(by_version))})")
            continue
        for err in sorted(by_version[api].iter_errors(doc), key=lambda e: list(e.path)):
            where = ".".join(str(p) for p in err.path) or "<root>"
            errors.append(f"{path}[{i}]: {where}: {err.message}")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--crd", help="local copy of dynatrace-operator-crd.yaml (default: download)")
    args = ap.parse_args()
    by_version = validators(load_crd(args.crd))
    problems = [e for f in args.files for e in validate_file(Path(f), by_version)]
    for p in problems:
        print(p)
    print(f"{len(args.files)} file(s) checked against DynaKube CRD {OPERATOR_VERSION}: "
          f"{'OK' if not problems else f'{len(problems)} problem(s)'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
