#!/usr/bin/env python3
"""Every use of `lookup` in the templates must be one of the lines listed here, exactly. The ConfigMaps the chart reads from the
platform namespace are named by this chart: the binding by the release's own namespace, the others by a literal. A name taken from a
value, directly or through a variable set earlier, is not on the list and fails the check.

Template comments are blanked out over the whole text first; after that every remaining word `lookup` is a call, whatever the form
(`:=`, `with`, `if`, `range`, `(`, no space, a continuation line), and the line that holds it must be on the list.

Usage: check-lookups.py --self-test    planted forms must be refused, the listed lines accepted
       check-lookups.py <templates dir>   (all files below it)
"""
import pathlib, re, sys

ALLOWED = {
    '{{- $live := lookup .apiVersion .kind .root.Release.Namespace .objectName -}}',
    '{{- $tagObj := lookup (include "openstack-network.kogVersion" $) "NeutronTag" $.Release.Namespace (include "openstack-network.tagObjectName" (dict "root" $ "target" $target "tag" $tag.tag)) }}',
    '{{- $old := lookup (printf "%s/v2-0" $g) "NeutronNetwork" $.Release.Namespace (include "openstack-network.name" $) -}}',
    '{{- $b := lookup "v1" "ConfigMap" "krateo-system" (printf "project-binding-%s" .Release.Namespace) -}}',
    '{{- $cm := lookup "v1" "ConfigMap" "krateo-system" "cmp-tag-properties" }}',
    '{{- $live := lookup (include "openstack-network.kogVersion" .) "NeutronSubnet" .Release.Namespace (printf "%s-subnet" (include "openstack-network.name" .)) -}}',
    '{{- $list := lookup (include "openstack-network.externalKogVersion" .) "NeutronNetwork" $place.namespace "" -}}',
    '{{- $live := lookup (include "openstack-network.kogVersion" .) "NeutronNetwork" .Release.Namespace (include "openstack-network.name" .) -}}',
    '{{- $obj := lookup (include "openstack-network.kogVersion" .root) .kind .root.Release.Namespace .objectName -}}',
    '{{- $s := lookup "v1" "ConfigMap" "krateo-system" "cmp-project-binding-settings" -}}',
    '{{- $self := lookup $g.compositionApiVersion $g.compositionKind $.Release.Namespace $g.compositionName }}',
    '{{- if and (not $found) (lookup "v1" "Service" "default" "kubernetes") -}}',
}

COMMENT = re.compile(r"\{\{-?\s*/\*.*?\*/\s*-?\}\}", re.S)
WORD = re.compile(r"\blookup\b")


def blank_comments(text):
    # keep the line count: a comment is replaced by as many newlines as it holds
    return COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def bad_lines(text):
    out = []
    for n, line in enumerate(blank_comments(text).splitlines(), 1):
        s = line.strip()
        if WORD.search(s) and s not in ALLOWED:
            out.append((n, s))
    return out


def self_test():
    ok_line = sorted(ALLOWED)[0]
    planted = {
        "a name from a value on the same line": '{{- $b := lookup "v1" "ConfigMap" "krateo-system" (printf "project-binding-%s" .Values.something) -}}',
        "a name from a variable set one line earlier": '{{- $n := .Values.x -}}\n{{- $b := lookup "v1" "ConfigMap" "krateo-system" $n -}}',
        "another namespace": '{{- $b := lookup "v1" "ConfigMap" "other" "cmp-project-binding-settings" -}}',
        "with": '{{- with lookup "v1" "ConfigMap" "krateo-system" .Values.n }}{{ end }}',
        "if": '{{- if lookup "v1" "ConfigMap" "krateo-system" .Values.n }}{{ end }}',
        "range": '{{- range lookup "v1" "ConfigMap" "krateo-system" .Values.n }}{{ end }}',
        "no space after the braces": '{{lookup "v1" "ConfigMap" "krateo-system" .Values.n}}',
        "no space after the assignment": '{{- $b :=lookup "v1" "ConfigMap" "krateo-system" .Values.n -}}',
        "a lookup on a continuation line": '{{- $b := include "x" (dict\n  "o" (lookup "v1" "ConfigMap" "krateo-system" .Values.n)) -}}',
        "a lookup that follows a comment on the same line": '{{- /* fine */ -}}{{ $b := lookup "v1" "ConfigMap" "krateo-system" .Values.n }}',
    }
    for what, text in planted.items():
        if not bad_lines(text):
            sys.exit(f"FAIL the check does not catch: {what}")
        print(f"PASS planted and refused: {what}")
    commented = "{{- /* a prose line that says lookup and\n   goes on over several lines with lookup again */ -}}\n" + ok_line
    if bad_lines(commented):
        sys.exit("FAIL a template comment that mentions lookup is refused")
    print("PASS a template comment that mentions lookup is ignored, also over several lines")
    for s in sorted(ALLOWED):
        if bad_lines(s):
            sys.exit(f"FAIL a listed line is refused: {s}")
    print("PASS every listed line is accepted")
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        sub = pathlib.Path(t, "a", "b"); sub.mkdir(parents=True)
        (sub / "x.tpl").write_text(planted["if"])
        if not scan(pathlib.Path(t)):
            sys.exit("FAIL a planted lookup in a subfolder is not found")
    print("PASS a planted lookup in a subfolder is found")


def scan(root):
    return [(str(f), n, s) for f in sorted(root.rglob("*")) if f.is_file() for n, s in bad_lines(f.read_text())]


if sys.argv[1:] == ["--self-test"]:
    self_test()
    sys.exit(0)
bad = scan(pathlib.Path(sys.argv[1]))
for f, n, s in bad:
    print(f"::error file={f},line={n}::a lookup that is not on the list of allowed lines: {s}")
sys.exit(1 if bad else 0)
