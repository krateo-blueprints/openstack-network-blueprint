---
type: Component
title: openstack-network-blueprint
description: A Krateo blueprint that creates a tenant network, its subnet and an optional router to an external network in the tenant's own OpenStack project, through the Neutron KOG.
resource: openstack-network
tags:
  - krateo
  - openstack
  - network
timestamp: 2026-12-17T00:00:00+00:00
---
# openstack-network-blueprint

A Krateo blueprint for a tenant to create an OpenStack network from the portal form.

| | |
|---|---|
| published | `oci://ghcr.io/krateo-blueprints/charts/openstack-network` |
| channel | blueprints |
| chart version | the release tag (`CHART_VERSION` in the source, stamped at release) |
| generated kind | `OpenstackNetwork`, served at `composition.krateo.io/v<version, dots as dashes>` |
| needs | [openstack-neutron-operator-kog](https://github.com/krateo-blueprints/openstack-neutron-operator-kog) 0.2.1 or later (0.6.6 or later to change a subnet or send a request id) |

It creates, in the OpenStack project the referenced provider configuration belongs to: one `NeutronNetwork`, one
`NeutronSubnet` (IPv4, DHCP on), and, if asked, one `NeutronRouter` with a gateway on an external network and one
`NeutronRouterInterface` that attaches the subnet to it. It stores no credential.

## Where to go next

- [overview.md](overview.md): how the objects depend on each other and why some appear after a delay
- [configuration.md](configuration.md): every value, its limits and its default
- [usage.md](usage.md): what it needs first, installing, what a tenant sees, deleting, manual acceptance
- [api.md](api.md): the generated `OpenstackNetwork` CRD
- [examples.md](examples.md): compositions to copy
- [release.md](release.md): how a version is released
- [log.md](log.md): what changed and why
