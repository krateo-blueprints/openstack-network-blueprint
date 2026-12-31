#!/usr/bin/env python3
"""The render of the chart with its default values holds exactly two objects: the one object this blueprint is for (MAIN) and ONE
ConfigMap named <release name>-tags that carries exactly the keys state, message and notHeld. Any other kind, any other ConfigMap, a ConfigMap
of another name, one with another or fewer keys, a third object, a missing one: red.

Usage: check-render.py --self-test
       check-render.py <render.yaml> <release name> <main kind>
"""
import sys
import yaml

TAG_KEYS = {"state", "message", "notHeld"}


def problems(docs, release, main):
    docs = [d for d in docs if d]
    out = []
    if len(docs) != 2:
        out.append(f"the chart rendered {len(docs)} objects, expected exactly 2 ({main} and the ConfigMap {release}-tags)")
    kinds = sorted(d.get("kind", "?") for d in docs)
    if kinds != sorted([main, "ConfigMap"]):
        out.append(f"the kinds rendered are {kinds}, expected exactly [{main}, ConfigMap]")
    for d in docs:
        if d.get("kind") != "ConfigMap":
            continue
        name = (d.get("metadata") or {}).get("name")
        if name != f"{release}-tags":
            out.append(f"a ConfigMap is named {name!r}, the only one allowed is {release}-tags")
        keys = set((d.get("data") or {}).keys())
        if keys != TAG_KEYS:
            out.append(f"the ConfigMap {name} carries the keys {sorted(keys)}, expected exactly {sorted(TAG_KEYS)}")
        for extra in ("binaryData", "immutable"):
            if extra in d:
                out.append(f"the ConfigMap {name} has {extra}")
    return out


def self_test():
    ok = [{"kind": "NeutronNetwork", "metadata": {"name": "r"}},
          {"kind": "ConfigMap", "metadata": {"name": "r-tags"}, "data": {"state": "none", "message": "", "notHeld": ""}}]
    if problems(ok, "r", "NeutronNetwork"):
        sys.exit("FAIL the expected render is refused: " + "; ".join(problems(ok, "r", "NeutronNetwork")))
    print("PASS the expected render (the object and r-tags with state, message and notHeld) is accepted")
    cm = lambda name="r-tags", data=None: {"kind": "ConfigMap", "metadata": {"name": name}, "data": {"state": "none", "message": "", "notHeld": ""} if data is None else data}
    net = {"kind": "NeutronNetwork", "metadata": {"name": "r"}}
    planted = {
        "a second ConfigMap": [net, cm(), cm("other")],
        "a ConfigMap of another name": [net, cm("something-else")],
        "a ConfigMap with an extra key": [net, cm(data={"state": "none", "message": "", "notHeld": "", "extra": "x"})],
        "a ConfigMap with one key missing": [net, cm(data={"state": "none", "message": ""})],
        "a ConfigMap with binaryData": [net, dict(cm(), binaryData={"a": "b"})],
        "a Secret instead of the ConfigMap": [net, {"kind": "Secret", "metadata": {"name": "r-tags"}}],
        "a third object of another kind": [net, cm(), {"kind": "NetworkPolicy", "metadata": {"name": "x"}}],
        "no ConfigMap at all": [net],
        "two of the main kind": [net, dict(net)],
        "the main object missing": [cm()],
    }
    for what, docs in planted.items():
        if not problems(docs, "r", "NeutronNetwork"):
            sys.exit(f"FAIL the check does not catch: {what}")
        print(f"PASS planted and refused: {what}")


if sys.argv[1:] == ["--self-test"]:
    self_test()
    sys.exit(0)
render, release, main = sys.argv[1:4]
found = problems(list(yaml.safe_load_all(open(render))), release, main)
for p in found:
    print(f"::error::{p}")
if not found:
    print(f"the render is exactly {main} and the ConfigMap {release}-tags")
sys.exit(1 if found else 0)
