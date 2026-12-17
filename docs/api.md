---
type: API
title: openstack-network API
description: The OpenstackNetwork CRD that core-provider generates from this chart's values.schema.json, and how its served version follows the chart version.
resource: openstack-network
tags:
  - krateo
  - openstack
  - api
timestamp: 2026-12-17T00:00:00+00:00
---
# API

core-provider reads `chart/compositiondefinition.yaml`, pulls the chart and generates a CRD from
`values.schema.json`:

| | |
|---|---|
| group | `composition.krateo.io` |
| kind | `OpenstackNetwork` (the chart name, `openstack-network`, in Pascal case) |
| version | the chart version with dots as dashes: `0.1.0` is `v0-1-0` |
| scope | namespaced |

`spec` holds the chart's values: `network.name` is required. The composition creates, in its own namespace,
`tenant.network.openstack.krateo.io/v2-0` (`kog.resourceGroup`) `NeutronNetwork`, `NeutronSubnet`, and with the router `NeutronRouter` and
`NeutronRouterInterface`.
