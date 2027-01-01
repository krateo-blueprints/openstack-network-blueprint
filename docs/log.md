---
type: Log
title: openstack-network changelog
description: Notable changes to the openstack-network blueprint, with the decisions behind each.
resource: openstack-network
tags:
  - krateo
  - openstack
  - changelog
timestamp: 2026-12-17T00:00:00+00:00
---
# Log

## Unreleased: the status names tags that OpenStack did not accept

Each `NeutronTag` the chart renders is read back by name. One that is not accepted gives a line `<key>: not allowed`, `not found` or `other (<type>/<object name>)` in `notHeld` of the `<release name>-tags` ConfigMap, and `state` is then `partial`. Condition messages are never copied. CI renders the chart against a throwaway API server (`hack/check-tag-refusals.py`).

## Unreleased: each tag object names its tag

Every `NeutronTag` carries `krateo.io/report-item` (the tag key, never the value) and `krateo.io/report-resource` (`<network|subnet|router>/<object name>`), for status reports. Object names and specs are unchanged.

## Unreleased: tags on the subnet and the router, and what cannot be written

The subnet and the router get the same `NeutronTag` objects as the network. A label that is not written (not on the platform's key list, no list, empty value, over 50, characters or length Neutron refuses) no longer stops the render: it is listed in `notHeld` of the `<release name>-tags` ConfigMap, and The ConfigMap is the record; a platform may project it onto the composition's status, and finds it by the label `krateo.io/composition-report: "tags"`.

## Unreleased: the operator for the tenant group

usage.md now has a complete example. It names every kind of the operator, because a kind that is left out goes to the platform's own group.

## Unreleased: tags on the network

`templates/tag-properties.yaml` renders one `NeutronTag` per mirrored tag the composition carries (see overview). Written only where the platform serves the `NeutronTag` kind (Neutron KOG provider 0.6.0 or later).

## Unreleased: runs-on and the vocabulary check

`krateo.io/runs-on: openstack` (PUBLISHING.md rule 24: the result runs on an OpenStack cloud). New `hack/check_marketplace.py` holds kind, category,
maturity and runs-on to the Marketplace vocabulary, which lint fetches from the charts repository at a pinned commit; an outcome without a runs-on fails
it. The Chart.yaml comment about `krateo.io/creates` no longer says release-oci stamps it (it does not): the key is the author's, and absent means unknown.

## Unreleased: initial

A blueprint that creates a tenant network through the Neutron KOG.

### Decisions

**The kinds come from a released KOG.** `NeutronNetwork`, `NeutronSubnet`, `NeutronRouter` and `NeutronRouterInterface`
are all in openstack-neutron-operator-kog 0.2.1, the latest release. Nothing is pinned to a pre-release.

**Dependent objects are rendered from the earlier object's id with `lookup`.** The provider has no reference field
between objects, only UUIDs. The subnet waits for the network's id, the interface for the router's and the subnet's.

**The external network is named, not numbered.** A tenant knows the name. It is resolved from the `NeutronNetwork`
object an administrator declared for it, with an optional UUID for a network nobody declared. A name nobody declared
fails the render when a cluster answers, so the reason is visible.

**One provider configuration name for four kinds.** The configuration kinds differ per object kind, so one name
works for all of them, and the form carries one reference.

**No credential, no Secret.** The chart takes a reference to the provider configuration and never a credential.

**No status projection.** The Neutron objects expose their ids and state in their own status, which a tenant reads on
the objects. The sibling blueprints project nothing into the composition's status, and projecting the KOG objects needs
an extra RESTAction and a grant, so it is left out until it is asked for.

**`krateo.io/creates` is not written.** The release stamps it from a render (publishing rule 20), and an offline
render holds only the network.

**No install test in CI.** The Neutron CRDs are generated at runtime from the KOG's OpenAPI document and nothing
here can run a Neutron, so CI runs the unit tests and the acceptance in usage.md is manual.
