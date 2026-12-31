#!/usr/bin/env python3
"""The path from the status ConfigMap to the composition's status: the filter of chart/tags-restaction.yaml and the expressions of
chart/compositiondefinition.yaml are run with jq on ConfigMaps as templates/tags-status.yaml writes them.

Usage: check-tags-status.py <chart dir> [--self-test]     --self-test plants defects, each must be refused
"""
import json, pathlib, subprocess, sys
import yaml


def jq(program, data):
    r = subprocess.run(["jq", "-c", program], input=json.dumps(data), capture_output=True, text=True)
    if r.returncode != 0:
        raise ValueError(r.stderr.strip())
    return [json.loads(x) for x in r.stdout.splitlines()]


def cm(name, **data):
    return {"metadata": {"name": name}, "data": data}


def problems(ra, cd):
    out = []
    stage = ra["spec"]["api"][0]
    ref = cd["spec"].get("apiRef") or {}
    if (ref.get("name"), ref.get("namespace")) != (ra["metadata"]["name"], ra["metadata"]["namespace"]):
        out.append("spec.apiRef does not name the RESTAction")
    mappings = {m["forPath"]: m["expression"].strip()[2:-1] for m in cd["spec"].get("statusDataTemplate") or []}

    def status(items):
        api = {stage["name"]: jq(stage["filter"], {stage["name"]: {"items": items}})[0]}
        got = {}
        for path, program in mappings.items():
            values = jq(program, {"api": api})
            if values:
                got[path] = values[0]
        return got

    cases = [
        ("two labels not held", [cm("other", state="x"), cm("shop-abc-tags", state="requested", notHeld="owner: the value is empty\nteam: not on the platform's key list")],
         {"tags.state": "requested", "tags.notHeld": [{"key": "owner", "reason": "the value is empty"}, {"key": "team", "reason": "not on the platform's key list"}]}),
        ("the list is missing", [cm("shop-abc-tags", state="none", notHeld="(all): the platform's key list was not found")],
         {"tags.state": "none", "tags.notHeld": [{"key": "(all)", "reason": "the platform's key list was not found"}]}),
        ("nothing left over", [cm("shop-abc-tags", state="requested", notHeld="")], {"tags.state": "requested", "tags.notHeld": []}),
        ("no ConfigMap yet", [], {}),
    ]
    try:
        for what, items, want in cases:
            got = status(items)
            if got != want:
                out.append(f"{what}: status is {got}, expected {want}")
    except ValueError as e:
        out.append(f"jq failed: {e}")
    return out


chart = pathlib.Path(sys.argv[1])
ra = yaml.safe_load((chart / "tags-restaction.yaml").read_text())
cd = yaml.safe_load((chart / "compositiondefinition.yaml").read_text())
if sys.argv[2:] == ["--self-test"]:
    def planted(what, change_ra=None, change_cd=None):
        a, b = json.loads(json.dumps(ra)), json.loads(json.dumps(cd))
        if change_ra:
            change_ra(a)
        if change_cd:
            change_cd(b)
        if not problems(a, b):
            sys.exit(f"FAIL the check does not catch: {what}")
        print(f"PASS planted and refused: {what}")
    planted("notHeld left off the status", change_cd=lambda b: b["spec"]["statusDataTemplate"].pop())
    planted("no apiRef", change_cd=lambda b: b["spec"].pop("apiRef"))
    planted("a filter that drops the entries", change_ra=lambda a: a["spec"]["api"][0].update(filter=a["spec"]["api"][0]["filter"].replace("select(length > 0)", "select(length < 0)")))
found = problems(ra, cd)
for p in found:
    print(f"::error::{p}")
if not found:
    print("notHeld and state reach the composition's status")
sys.exit(1 if found else 0)
