---
type: Architecture
title: openstack-network-blueprint architecture
description: How the openstack-network chart orders the Neutron objects it creates, how it finds the external network, and what it leaves to the provider.
resource: openstack-network
tags:
  - krateo
  - openstack
  - architecture
timestamp: 2026-12-17T00:00:00+00:00
---
# Overview

## What it renders

| kind | name | when |
|---|---|---|
| `tenant.network.openstack.krateo.io/v2-0` (`kog.resourceGroup`) `NeutronNetwork` | the release name | always |
| `NeutronSubnet` | `<release>-subnet` | once the network has an OpenStack id |
| `NeutronRouter` | `<release>-router` | `router.enabled` and the external network resolved |
| `NeutronRouterInterface` | `<release>-router-interface` | `router.enabled` and both the router and the subnet have an id |

Every object carries `spec.configurationRef`, naming one provider configuration in one namespace. The four kinds each
have a configuration kind (`NeutronNetworkConfiguration`, `NeutronSubnetConfiguration`, `NeutronRouterConfiguration`,
`NeutronRouterInterfaceConfiguration`); the chart uses the same name for all four, so a platform creates the four
objects with one name and the tenant form needs one reference.

## Why some objects appear later

OpenStack objects reference each other by the UUID OpenStack assigns, and the UUID exists only after the first object
was created. The chart cannot know it when it renders the first time, so it reads it with Helm's `lookup` from the
status of the object that came before (`status.network.id`, `status.subnet.id`, `status.router.id`) and leaves the
dependent object out until the id is there. The composition's next reconcile, once the earlier object is Ready,
renders it. The same pattern is used by other Krateo blueprints that chain provider objects.

An offline render (`helm template`, CI) has no cluster, so `lookup` returns nothing and the render holds only the
`NeutronNetwork`. The unit tests give `lookup` a fake cluster to cover the rest.

## The external network

A router's gateway names the external network by UUID. A tenant knows its name, so the chart resolves it:

1. `router.externalNetwork.id`, when given, is used as it is.
2. Otherwise the chart looks for the `NeutronNetwork` object in `router.externalNetwork.namespace` whose
   `spec.network.name` is `router.externalNetwork.name`, and reads its `status.network.id`. A platform administrator
   declares the external network once, as an object of that kind.
3. If a cluster answers and no object declares that name, the render **fails** and says which network and namespace,
   so the composition reports the reason instead of silently going without a router. While the declared object has
   no id yet, the router waits.

## What it leaves to the provider

The chart does not create ports, security groups or floating IPs, and does not attach servers. Subnet and router
attachments have no update in the provider: a change of CIDR or of the router after creation shows as a
not-up-to-date condition on the object and sends nothing. Delete and recreate the composition to change them.
Deleting the composition removes the interface, the router, the subnet and the network; the router and network
deletions retry until the objects they depend on are gone.
