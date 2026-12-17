---
type: Runbook
title: Releasing the openstack-network blueprint
description: The tag rule, what release-oci does and refuses, and how to rehearse a release.
resource: openstack-network
tags:
  - krateo
  - openstack
  - release
timestamp: 2026-12-17T00:00:00+00:00
---
# Release

## The tag rule

Tag `X.Y.Z` on a commit of `main` whose `lint` run succeeded. The tag is the published chart version.
`chart/Chart.yaml` carries `CHART_VERSION` for both `version` and `appVersion`, and
`chart/compositiondefinition.yaml` carries it for `spec.chart.version`; `release-oci.yaml` stamps all of them
from the tag, so chart, composition definition and tag are one number. Nothing is hand-maintained.

## What a release does

`release-oci.yaml` calls the organisation's shared `release-oci` workflow:

1. `lint.yaml` must already have succeeded on the commit; a commit no lint run passed on is refused.
2. Before anything is pushed: the version must be a plain `X.Y.Z`, the chart-index token must be present (its value is
   never printed), and the index's own content checks run on the package.
3. The chart is pushed to `oci://ghcr.io/krateo-blueprints/charts/openstack-network:<tag>` and then indexed on the
   `blueprints` channel from the bytes the registry holds. A published version is immutable.
4. A last job asserts the package is exactly `openstack-network-<tag>.tgz` and declares that name and version.

A manual run (`workflow_dispatch`) is a dry run by default and needs `chart_version`.

## Changing the KOG version

The chart is written against `tenant.network.openstack.krateo.io/v2-0` (`kog.resourceGroup`), the served version of the Neutron KOG's OpenAPI
document (`kogVersion` in `chart/templates/_helpers.tpl`). When a KOG release serves another version, change that
helper, the apiVersion in the tests and the docs together, and release.
