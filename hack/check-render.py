#!/usr/bin/env python3
"""The render of the chart with its default values holds exactly two objects: the one object this blueprint is for (MAIN) and ONE
ConfigMap named <release name>-tags that carries exactly the keys state, message and notHeld, and the label krateo.io/composition-report: "tags". The CompositionDefinition names no apiRef and
no statusDataTemplate: the platform that registers the blueprint decides what reaches the status. Any other kind, any other ConfigMap, a ConfigMap
of another name, one with another or fewer keys, a third object, a missing one, the label missing: red.

Usage: check-render.py --self-test
       check-render.py <render.yaml> <release name> <main kind> <compositiondefinition.yaml>
"""
import sys
import yaml

TAG_KEYS = {"state", "message", "notHeld"}
REPORT_LABEL = "krateo.io/composition-report"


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
        if ((d.get("metadata") or {}).get("labels") or {}).get(REPORT_LABEL) != "tags":
            out.append(f"the ConfigMap {name} lacks the label {REPORT_LABEL}: tags")
        for extra in ("binaryData", "immutable"):
            if extra in d:
                out.append(f"the ConfigMap {name} has {extra}")
    return out


def definition_problems(cd):
    spec = (cd or {}).get("spec") or {}
    if not spec.get("chart"):
        return ["this is not a CompositionDefinition with spec.chart"]
    return [f"the CompositionDefinition sets spec.{k}" for k in ("apiRef", "statusDataTemplate") if k in spec]


def self_test():
    ok = [{"kind": "NeutronNetwork", "metadata": {"name": "r"}},
          {"kind": "ConfigMap", "metadata": {"name": "r-tags", "labels": {REPORT_LABEL: "tags"}},
           "data": {"state": "none", "message": "", "notHeld": ""}}]
    if problems(ok, "r", "NeutronNetwork"):
        sys.exit("FAIL the expected render is refused: " + "; ".join(problems(ok, "r", "NeutronNetwork")))
    print("PASS the expected render (the object and r-tags with state, message and notHeld) is accepted")
    cm = lambda name="r-tags", data=None, labels=None: {"kind": "ConfigMap", "metadata": {"name": name, "labels": {REPORT_LABEL: "tags"} if labels is None else labels}, "data": {"state": "none", "message": "", "notHeld": ""} if data is None else data}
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
        "the report label removed": [net, cm(labels={})],
        "the report label with another value": [net, cm(labels={REPORT_LABEL: "other"})],
        "two of the main kind": [net, dict(net)],
        "the main object missing": [cm()],
    }
    for what, docs in planted.items():
        if not problems(docs, "r", "NeutronNetwork"):
            sys.exit(f"FAIL the check does not catch: {what}")
        print(f"PASS planted and refused: {what}")
    cd = {"spec": {"chart": {"url": "u"}}}
    if definition_problems(cd):
        sys.exit("FAIL the expected CompositionDefinition is refused")
    for key in ("apiRef", "statusDataTemplate"):
        if not definition_problems({"spec": dict(cd["spec"], **{key: {}})}):
            sys.exit(f"FAIL the check does not catch: a CompositionDefinition with {key}")
        print(f"PASS planted and refused: a CompositionDefinition with {key}")


if sys.argv[1:] == ["--self-test"]:
    self_test()
    sys.exit(0)
render, release, main, definition = sys.argv[1:5]
found = problems(list(yaml.safe_load_all(open(render))), release, main)
found += definition_problems(yaml.safe_load(open(definition)))
for p in found:
    print(f"::error::{p}")
if not found:
    print(f"the render is exactly {main} and the ConfigMap {release}-tags")
sys.exit(1 if found else 0)
