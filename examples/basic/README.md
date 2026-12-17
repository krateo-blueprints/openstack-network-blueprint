---
type: Example
title: Basic openstack-network example
description: An OpenstackNetwork composition with a subnet, two name servers and a router to an external network.
resource: openstack-network
tags:
  - krateo
  - openstack
  - example
timestamp: 2026-12-17T00:00:00+00:00
---
# Basic example

[composition.yaml](composition.yaml) is an `OpenstackNetwork` named `team-net`. It needs the Neutron KOG, the provider
configuration `neutron-config` in `krateo-system`, and an external network named `public` declared as a
`NeutronNetwork` object in `krateo-system`. Applying it creates real OpenStack objects in the configuration's project.

```sh
kubectl apply -f composition.yaml
kubectl -n my-team get neutronnetworks.tenant.network.openstack.krateo.io,neutronsubnets.tenant.network.openstack.krateo.io,neutronrouters.tenant.network.openstack.krateo.io,neutronrouterinterfaces.tenant.network.openstack.krateo.io
```

Replace `v0-1-0` with the served version of the release you installed (the chart version with dots as dashes).
