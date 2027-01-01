#!/usr/bin/env python3
"""The names of the tags that were not accepted, read by the chart's own `lookup`s from a real API server.

The chart is rendered with `helm install --dry-run=server` against a throwaway kind cluster that holds stand-in CRDs and objects:
`helm template` cannot feed `lookup`. The tag objects' names are taken from a render of the chart itself, then written to the
cluster with the conditions a provider would set, and the chart is rendered again. Every case is then run against a copy of the
chart with one planted fault, which it must refuse.

Usage: check-tag-refusals.py <stamped chart directory>     (the current kubectl context must be a kind cluster)
"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, time

import yaml

CHART = pathlib.Path(sys.argv[1])
NAME = yaml.safe_load((CHART / "Chart.yaml").read_text())["name"]
URL = "https://leak.example/policy?token=abc123"
KEYS = ["billing", "owner", "team", "cost", "env", "zone"]
UNLISTED = "unrelated: not on the platform's key list"

if NAME == "openstack-network":
    GROUP, VERSION, TAG_KIND, TAG_PLURAL = "tenant.network.openstack.krateo.io", "v2-0", "NeutronTag", "neutrontags"
    KINDS = {"NeutronNetwork": "neutronnetworks", "NeutronSubnet": "neutronsubnets", "NeutronRouter": "neutronrouters",
             "NeutronRouterInterface": "neutronrouterinterfaces", TAG_KIND: TAG_PLURAL}
    ORDER_KIND, ORDER_PLURAL = "OpenstackNetwork", "openstacknetworks"
    SETS = ["network.name=demo-net", "router.enabled=true", "router.externalNetwork.id=44444444-2222-3333-4444-555555555555"]
    # what is tagged: (report-resource type, kind, object name suffix, status key)
    RESOURCES = [("network", "NeutronNetwork", "", "network"), ("subnet", "NeutronSubnet", "-subnet", "subnet"),
                 ("router", "NeutronRouter", "-router", "router")]
else:
    GROUP, VERSION, TAG_KIND, TAG_PLURAL = "tenant.blockstorage.openstack.krateo.io", "v3-0", "VolumeMetadataItem", "volumemetadataitems"
    KINDS = {"Volume": "volumes", TAG_KIND: TAG_PLURAL}
    ORDER_KIND, ORDER_PLURAL = "OpenstackVolume", "openstackvolumes"
    SETS = ["volume.name=demo-vol"]
    RESOURCES = [("volume", "Volume", "", "volume")]


def run(*args, stdin=None, env=None, check=True):
    p = subprocess.run(args, input=stdin, capture_output=True, text=True, env=env)
    if check and p.returncode:
        sys.exit(f"::error::{' '.join(args[:4])} failed: {p.stderr.strip()[-1500:]}")
    return p


def apply(*objects):
    run("kubectl", "apply", "-f", "-", stdin=json.dumps({"apiVersion": "v1", "kind": "List", "items": list(objects)}))


def crd(group, version, kind, plural):
    schema = {"type": "object", "x-kubernetes-preserve-unknown-fields": True}
    return {"apiVersion": "apiextensions.k8s.io/v1", "kind": "CustomResourceDefinition", "metadata": {"name": f"{plural}.{group}"},
            "spec": {"group": group, "scope": "Namespaced", "names": {"kind": kind, "plural": plural, "singular": kind.lower()},
                     "versions": [{"name": version, "served": True, "storage": True, "schema": {"openAPIV3Schema": schema}}]}}


def setup():
    context = run("kubectl", "config", "current-context").stdout.strip()
    if not context.startswith("kind-"):
        sys.exit(f"::error::refusing to write stand-ins to the context {context!r}: a kind cluster is needed")
    crds = [crd(GROUP, VERSION, k, p) for k, p in KINDS.items()] + [crd("composition.krateo.io", "v0-1-0", ORDER_KIND, ORDER_PLURAL)]
    apply(*crds)
    run("kubectl", "wait", "--for=condition=Established", "--timeout=60s", *[f"crd/{c['metadata']['name']}" for c in crds])
    apply({"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "krateo-system"}},
          {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "cmp-tag-properties", "namespace": "krateo-system"},
           "data": {"keys": ",".join(KEYS)}})


def order(ns, release, keys):
    """The composition with its labels, and its own resources with the id the cloud would have assigned."""
    labels = {k: "v-" + k for k in keys}
    labels["unrelated"] = "x"
    objects = [{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": ns}},
               {"apiVersion": "composition.krateo.io/v0-1-0", "kind": ORDER_KIND,
                "metadata": {"name": release, "namespace": ns, "labels": labels}}]
    for n, (_, kind, suffix, status_key) in enumerate(RESOURCES):
        objects.append({"apiVersion": f"{GROUP}/{VERSION}", "kind": kind, "metadata": {"name": release + suffix, "namespace": ns},
                        "status": {status_key: {"id": f"{ns}-{release}-{n}"}}})
    apply(*objects)


def render(chart, ns, release):
    sets = SETS + ["global.compositionId=uid-" + release, "global.compositionApiVersion=composition.krateo.io/v0-1-0",
                   "global.compositionKind=" + ORDER_KIND, "global.compositionNamespace=" + ns, "global.compositionName=" + release]
    with tempfile.TemporaryDirectory() as cache:  # no discovery answer of an earlier render
        p = run("helm", "install", release, str(chart), "-n", ns, "--dry-run=server", "--take-ownership", "-o", "json",
                *[a for s in sets for a in ("--set", s)], env=dict(os.environ, KUBECACHEDIR=cache), check=False)
    if p.returncode:
        return None, p.stderr.strip()
    return [d for d in yaml.safe_load_all(json.loads(p.stdout)["manifest"]) if d], p.stdout + p.stderr


def tag_objects(ns, release):
    """(resource type, key) -> the tag object as the chart itself renders it."""
    docs, out = render(CHART, ns, release)
    if docs is None:
        sys.exit(f"::error::the chart does not render: {out[-1500:]}")
    found = {(d["metadata"]["annotations"]["krateo.io/report-resource"].split("/")[0],
              d["metadata"]["annotations"]["krateo.io/report-item"]): d for d in docs if d["kind"] == TAG_KIND}
    if not found:
        sys.exit("::error::the chart rendered no tag object, so there is nothing to stand in for")
    return found


def cond(type_, status, reason):
    return {"type": type_, "status": status, "reason": reason, "message": "refused, see " + URL, "lastTransitionTime": "2027-01-01T00:00:00Z"}


def both(reason):
    return [cond("Ready", "False", reason), cond("Synced", "False", reason)]


READY = [cond("Ready", "True", "Available"), cond("Synced", "True", "ReconcileSuccess")]
REFUSED = both("AuthorizationDenied")


def stand(ns, obj, conditions):
    live = dict(obj, metadata=dict(obj["metadata"], namespace=ns))
    if conditions is not None:
        live["status"] = {"conditions": conditions}
    apply(live)


def verify(chart, ns, release, state, rows, unlisted=True):
    """The problems of one render: the status ConfigMap must hold exactly this state and these rows, and no condition message."""
    docs, out = render(chart, ns, release)
    if docs is None:
        return [f"the render failed: {out[-600:]}"]
    maps = [d for d in docs if d["kind"] == "ConfigMap" and d["metadata"]["name"].endswith("-tags")]
    if len(maps) != 1:
        return [f"expected one status ConfigMap, got {len(maps)}"]
    data, problems = maps[0]["data"], []
    got = [line for line in data["notHeld"].split("\n") if line]
    want = rows + ([UNLISTED] if unlisted else [])
    if data["state"] != state:
        problems.append(f"state is {data['state']!r}, expected {state!r}")
    if got != want:
        problems.append(f"notHeld is {got}, expected {want}")
    if "leak.example" in out:
        problems.append("a condition message (leak.example) reached the render")
    return problems


# ---- the cases; each writes its stand-ins and returns the check of a chart, so that a planted fault can run the same case
def row(key, verdict, rtype, release):
    suffix = next(s for t, _, s, _ in RESOURCES if t == rtype)
    return f"{key}: {verdict} ({rtype}/{release}{suffix})"


FIRST = RESOURCES[0][0]


def case_refused():
    order("t1", "shop", ["billing", "owner"])
    tags = tag_objects("t1", "shop")
    for where, obj in tags.items():
        stand("t1", obj, REFUSED if where == (FIRST, "billing") else READY)
    return lambda c: verify(c, "t1", "shop", "partial", [row("billing", "not allowed", FIRST, "shop")])


def case_reasons():
    order("t6", "shop", ["billing", "owner", "team", "cost"])
    tags = tag_objects("t6", "shop")
    states = {"billing": (both("RemoteNotFound"), "not found"),
              "owner": ([cond("Ready", "False", "Creating"), cond("Synced", "False", "ReconcileError")], "other"),
              "team": ([cond("Ready", "False", "CreateRefusedPersistently"), cond("Synced", "True", "ReconcileSuccess")], "other"),
              "cost": ([cond("Ready", "False", "CreateUnreachable")], "other")}
    for (rtype, key), obj in tags.items():
        stand("t6", obj, states[key][0] if rtype == FIRST else READY)
    rows = [row(k, states[k][1], FIRST, "shop") for k in KEYS if k in states]
    return lambda c: verify(c, "t6", "shop", "partial", rows)


def case_quiet():
    order("t2", "shop", KEYS)
    tags = tag_objects("t2", "shop")
    states = {"billing": READY,
              "owner": [cond("Ready", "False", "Pending"), cond("Synced", "False", "ReconcileError")],
              "team": [],                                             # no conditions yet
              "cost": "absent",                                       # not there yet
              "env": [cond("Ready", "False", "Creating"), cond("Synced", "True", "ReconcileSuccess")],
              "zone": [cond("Ready", "Unknown", "ObserveFailed"), cond("Synced", "False", "ReconcileError")]}
    for (_, key), obj in tags.items():
        if states[key] != "absent":
            stand("t2", obj, states[key])
    return lambda c: verify(c, "t2", "shop", "requested", [])


def case_two_releases():
    last = RESOURCES[1 % len(RESOURCES)][0]
    for release in ("shop", "depot"):
        order("t4", release, ["billing", "owner"])
    refused = {"shop": (FIRST, "billing"), "depot": (last, "owner")}
    for release, which in refused.items():
        for where, obj in tag_objects("t4", release).items():
            stand("t4", obj, REFUSED if where == which else READY)
    return lambda c: [f"{release}: {p}" for release, (rtype, key) in refused.items()
                      for p in verify(c, "t4", release, "partial", [row(key, "not allowed", rtype, release)])]


def case_one_resource():
    order("t5", "shop", ["billing", "owner"])
    # the network chart: one key refused on the subnet only; the volume chart has one resource, so one key of two
    rtype = RESOURCES[1 % len(RESOURCES)][0]
    for where, obj in tag_objects("t5", "shop").items():
        stand("t5", obj, REFUSED if where == (rtype, "owner") else READY)
    return lambda c: verify(c, "t5", "shop", "partial", [row("owner", "not allowed", rtype, "shop")])


def case_not_served():
    run("kubectl", "delete", "crd", f"{TAG_PLURAL}.{GROUP}", "--wait=true", "--timeout=120s")
    for _ in range(60):
        if TAG_PLURAL not in run("kubectl", "get", "--raw", f"/apis/{GROUP}/{VERSION}", check=False).stdout:
            break
        time.sleep(1)
    else:
        sys.exit("::error::the deleted kind is still served")
    order("t3", "shop", ["billing", "owner"])
    return lambda c: verify(c, "t3", "shop", "not-served", [])


# ---- one fault per case: (file, the text taken out, what is put in, what the case must then say)
TAGS_STATUS, HELPERS = "templates/tags-status.yaml", "templates/_helpers.tpl"


def lines_with(file, text):
    return [l for l in (CHART / file).read_text().split("\n") if text in l]


def faults():
    lookup = lines_with(TAGS_STATUS, "$tagObj := lookup ")[0]
    kind = lookup.split("$tagObj := lookup ")[1].split(f' "{TAG_KIND}"')[0]
    every = (f'{{{{- $tagObj := dict }}}}{{{{- range (lookup {kind} "{TAG_KIND}" $.Release.Namespace "").items }}}}'
             f'{{{{ if include "{NAME}.tagRefusal" . }}}}{{{{ $tagObj = . }}}}{{{{ end }}}}{{{{ end }}}}')
    status_ref = "$target.resource)" if NAME == "openstack-network" else f'(include "{NAME}.name" $))'
    result = {
        case_refused: (TAGS_STATUS, status_ref, status_ref[:-1] + ")) }}{{- $notHeld = append $notHeld (dict \"key\" \"message\" \"reason\" (toJson $tagObj.status)", "leak.example"),
        case_reasons: (HELPERS, 'contains "NotFound" $reason', 'contains "NeverThere" $reason', "notHeld is"),
        case_quiet: (HELPERS, ' (ne $reason "Pending")', "", "notHeld is"),
        case_two_releases: (TAGS_STATUS, lookup, every, "notHeld is"),
        case_one_resource: (TAGS_STATUS, '(dict "key" $tag.key "reason"', '(dict "key" "another-key" "reason"', "notHeld is"),
        case_not_served: (TAGS_STATUS, 'ternary "requested" "not-served" $served', '"requested"', "state is"),
    }
    if NAME == "openstack-network":
        subnet = lines_with(HELPERS, '"type" "subnets"')[0]
        result[case_one_resource] = (HELPERS, subnet, "", "notHeld is")
    return result


def main():
    setup()
    planted = faults()
    failed = 0
    # not-served last: it removes the kind
    for case in (case_refused, case_reasons, case_quiet, case_two_releases, case_one_resource, case_not_served):
        check = case()
        label = case.__name__[len("case_"):].replace("_", " ")
        problems = check(CHART)
        for p in problems:
            print(f"::error::{label}: {p}")
        failed += bool(problems)
        print(f"{'FAIL' if problems else 'PASS'} {label}")
        file, old, new, says = planted[case]
        with tempfile.TemporaryDirectory() as tmp:
            mutant = pathlib.Path(tmp, NAME)
            shutil.copytree(CHART, mutant)
            text = (mutant / file).read_text()
            if text.count(old) != 1:
                sys.exit(f"::error::{label}: nothing to take out for the planted fault ({text.count(old)} matches of {old!r})")
            (mutant / file).write_text(text.replace(old, new))
            problems = check(mutant)
        if any(says in p for p in problems):
            print(f"PASS planted and refused: {label}")
        else:
            failed += 1
            print(f"::error::{label}: the planted fault was not refused as expected ({says!r}): {problems}")
    sys.exit(1 if failed else 0)


main()
