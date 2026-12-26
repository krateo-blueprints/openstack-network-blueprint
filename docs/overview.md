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

## Tags on the network

A composition's tags are Kubernetes labels. Where the platform lists the tag keys it mirrors (the ConfigMap `krateo-system/cmp-tag-properties`, key `keys`, split at commas, blanks and line breaks), the chart renders one `NeutronTag` per mirrored key the composition carries with a value: `resource_type: networks`, `resource_id` the network's id, `tag: "<key>=<value>"`. They are read with `lookup`, so a plain `helm template` renders none, and none are rendered while the ConfigMap is missing, the composition carries no mirrored key, or the network has no id yet (the next reconcile, once the `NeutronNetwork` has one, renders them).

Only keys in that list are written; ordinary labels such as `app.kubernetes.io/name` never are. A listed key outside the list's own rule (letters, digits, `-` and `_`) is left out and the others are still written: the list belongs to the platform, so a mistake in it never stops an order. A label value Neutron would refuse (a value with other characters, or one that makes the tag longer than 255 characters) stops the render with a sentence naming the label and how to fix it, because the composition's owner can.

A tag set by hand on the network with the same name is taken over by the platform and removed with the network.

The chart writes a tag only where the platform serves the `NeutronTag` kind (it checks the API version of the chart's own `kog.resourceGroup`). That kind comes with the Neutron KOG provider 0.6.0 or later; with an older provider the chart keeps working and only the tags in OpenStack are missing. The kind has its own `NeutronTagConfiguration`, of the same name as the other configurations (`configurationRef.name`), which the platform creates with the provider.

## The external network

A router's gateway names the external network by UUID. A tenant knows its name, so the chart resolves it:

1. `router.externalNetwork.id`, when given, is used as it is.
2. Otherwise the chart looks for the `NeutronNetwork` object in `router.externalNetwork.namespace` whose
   `spec.network.name` is `router.externalNetwork.name`, and reads its `status.network.id`. A platform administrator
   declares the external network once, as an object of that kind.
3. If a cluster answers and no object declares that name, the render **fails** and says which network and namespace,
   so the composition reports the reason instead of silently going without a router. While the declared object has
   no id yet, the router waits.

The platform can say where external networks are declared: keys `externalNetworkNamespace` and `externalNetworkGroup` of
the ConfigMap `cmp-project-binding-settings` in `krateo-system`. A key that is set decides: the composition leaves the default
(or repeats the same value), and any other value stops the render. A key that is not set leaves the value in charge.

The same ConfigMap can say which API group the composition's own objects are in (key `kogResourceGroup`). Set, it decides:
`kog.resourceGroup` stays at the default or repeats it, and a composition whose objects already exist in another group stops
instead of moving them.

## What it leaves to the provider

The chart does not create ports, security groups or floating IPs, and does not attach servers. Subnet and router
attachments have no update in the provider: a change of CIDR or of the router after creation shows as a
not-up-to-date condition on the object and sends nothing. Delete and recreate the composition to change them.
Deleting the composition removes the interface, the router, the subnet and the network; the router and network
deletions retry until the objects they depend on are gone.

Whether the tags were taken up is always visible: the chart renders a small ConfigMap `<release name>-tags` (the Helm release's name, which is the composition's name with a short ending from its UID; find it by the label `krateo.io/composition-id`, whose value is the composition's UID) whose `state` is `requested` (tags are set and the platform serves the `NeutronTag` kind, so the tag objects are requested from the provider; the objects themselves show whether they arrived), `not-served` (tags are set but the kind is not served, for instance a provider older than the one that has it, or one whose `NeutronTag` kind sits in another API group than `kog.resourceGroup`) or `none` (no tag is set). `message` is one sentence for the person and is empty unless the state is `not-served`.
