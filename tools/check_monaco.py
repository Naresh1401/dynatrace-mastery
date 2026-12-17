"""Offline structural check for the Monaco project in Module 15.

`monaco deploy --dry-run` is the real validator; run it when you have the CLI.
This script checks the things that most often break a Monaco project and that
can be checked without the CLI:

* manifest.yaml has the documented shape and every project path exists
* every config has an id, a known `type`, and a template file that exists
* templates render to valid JSON once {{ .param }} values are substituted
* workflow templates do not contain raw Workflow expressions such as
  {{ result("task") }}. Monaco renders templates with Go templates, so a
  Workflow expression must be escaped as {{`{{`}} ... {{`}}`}}.

    python tools/check_monaco.py 15-apis-and-config-as-code/monaco
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

KNOWN_TYPES = {"api", "settings", "automation", "bucket", "document", "segment", "slo-v2", "accounts"}
GO_PARAM = re.compile(r"\{\{\s*\.(\w+)\s*\}\}")
GO_ESCAPE = re.compile(r"\{\{`\{\{`\}\}|\{\{`\}\}`\}\}")
RAW_EXPR = re.compile(r"\{\{(?!\s*\.)(?!`)")


def type_name(t) -> str:
    if isinstance(t, str):
        return t
    if isinstance(t, dict) and len(t) == 1:
        return next(iter(t))
    return "?"


def check(root: Path) -> list[str]:
    problems = []
    manifest = yaml.safe_load((root / "manifest.yaml").read_text())
    if manifest.get("manifestVersion") not in (1.0, "1.0"):
        problems.append("manifest: manifestVersion must be 1.0")
    for env_group in manifest.get("environmentGroups", []):
        for env in env_group.get("environments", []):
            if "url" not in env or "auth" not in env:
                problems.append(f"manifest: environment {env.get('name')} needs url and auth")
            auth = env.get("auth", {})
            if "platformToken" in auth and "oAuth" in auth:
                problems.append(f"manifest: {env.get('name')}: use platformToken OR oAuth, not both")
    for project in manifest.get("projects", []):
        ppath = root / project["path"]
        if not ppath.is_dir():
            problems.append(f"manifest: project path {project['path']} does not exist")
            continue
        for cfg_file in sorted(ppath.rglob("*.yaml")):
            doc = yaml.safe_load(cfg_file.read_text()) or {}
            for cfg in doc.get("configs", []):
                where = f"{cfg_file.relative_to(root)}:{cfg.get('id')}"
                t = type_name(cfg.get("type"))
                if t not in KNOWN_TYPES:
                    problems.append(f"{where}: unknown type {t!r}")
                if t == "settings":
                    s = cfg["type"]["settings"]
                    if not s.get("schema") or not s.get("scope"):
                        problems.append(f"{where}: settings type needs schema and scope")
                if t == "automation" and cfg["type"]["automation"].get("resource") not in (
                    "workflow", "business-calendar", "scheduling-rule"
                ):
                    problems.append(f"{where}: automation.resource must be workflow, business-calendar or scheduling-rule")
                config = cfg.get("config", {})
                template = cfg_file.parent / config.get("template", "")
                if not template.is_file():
                    problems.append(f"{where}: template {config.get('template')} not found")
                    continue
                text = template.read_text()
                if t == "automation" and RAW_EXPR.search(GO_ESCAPE.sub("", text)):
                    problems.append(f"{where}: raw '{{{{' in a workflow template; escape Workflow expressions for Go templates")
                params = {"name": config.get("name", cfg.get("id")), **config.get("parameters", {})}
                missing = sorted(set(GO_PARAM.findall(text)) - set(params))
                if missing:
                    problems.append(f"{where}: template uses undefined parameters {missing}")
                    continue
                rendered = GO_PARAM.sub(lambda m: str(params[m.group(1)]), GO_ESCAPE.sub("", text))
                try:
                    json.loads(rendered)
                except json.JSONDecodeError as exc:
                    problems.append(f"{where}: rendered template is not valid JSON: {exc}")
    return problems


def main(argv: list[str]) -> int:
    root = Path(argv[0] if argv else "15-apis-and-config-as-code/monaco")
    problems = check(root)
    for p in problems:
        print(p)
    print(f"monaco project {root}: {'OK' if not problems else f'{len(problems)} problem(s)'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
