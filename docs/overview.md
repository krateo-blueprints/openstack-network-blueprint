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

## Tags on the network, subnet and router

A composition's tags are Kubernetes labels. Where the platform lists the tag keys it mirrors (the ConfigMap `krateo-system/cmp-tag-properties`, key `keys`, split at commas, blanks and line breaks), the chart renders one `NeutronTag` per mirrored key the composition carries, `tag: "<key>=<value>"`, on each of the network (`resource_type: networks`), the subnet (`subnets`) and, while `router.enabled`, the router (`routers`), with the resource's id as `resource_id`. They are read with `lookup`, so a plain `helm template` renders none. None are rendered while the ConfigMap is missing or the composition carries no mirrored key, and a resource is tagged once it has an id (the next reconcile, once its object has one). Changing a label replaces the tag; removing it removes the tag.

Only keys in that list are written. No label stops an order: what is not written is listed with its reason in `notHeld` (below). That covers every label without a prefix (a key with no `/`) whose key is not on the list (`not on the platform's key list`; prefixed labels such as `app.kubernetes.io/name` are not tags and are never listed), and listed keys that cannot be written: the value is empty; the key has characters other than letters, digits, `-` and `_`; the value has characters other than letters, digits and `- _ . : =`; key and value together are longer than 255 characters (the `=` counted); more than 50 tags (Neutron's limit per resource; the first 50 in the list's order are written, and tags set by hand also count against the limit in Neutron). Where the list itself is missing, `notHeld` has the single entry `(all)`, saying that the platform's key list was not found.

A tag set by hand on one of these resources with the same name is taken over by the platform and removed with the resource.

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

And it can switch on a request id (key `sendRequestId`, value `"true"`): objects are then created with
`spec.X-Openstack-Request-Id: req-<the composition's UID>`, which OpenStack records for the calls that create, change and
delete them. An object that already exists keeps what it has. The provider must have the field first.

## What it leaves to the provider

The chart does not create ports, security groups or floating IPs, and does not attach servers. A changed
CIDR stops the render and names the field: OpenStack can't change the range of a subnet that exists.
Deleting the composition removes the interface, the router, the subnet and the network; the router and network
deletions retry until the objects they depend on are gone.

Whether the tags were taken up is always visible: the chart renders a small ConfigMap `<release name>-tags` (the Helm release's name, which is the composition's name with a short ending from its UID; find it by the label `krateo.io/composition-id`, whose value is the composition's UID) whose `state` is `requested` (tags are set and the platform serves the `NeutronTag` kind, so the tag objects are requested from the provider; the objects themselves show whether they arrived), `partial` (as `requested`, and OpenStack did not accept at least one of them), `not-served` (tags are set but the kind is not served, for instance a provider older than the one that has it, or one whose `NeutronTag` kind sits in another API group than `kog.resourceGroup`) or `none` (no tag is set). `message` is one sentence for the person and is empty unless the state is `not-served`. `notHeld` has one `<key>: <reason>` line per tag that OpenStack did not accept, then one per label that is not written, and is empty when there is none.

**Tags that OpenStack did not accept.** The chart reads each `NeutronTag` it renders, by name, and names the ones whose `Ready` condition says so: `<key>: not allowed (<type>/<object name>)`, `not found` or `other`, with `network`, `subnet` or `router` as the type. Only the status and reason of the conditions are read; no condition message and no text from OpenStack is copied. A tag that is pending, has no condition yet or does not exist yet gives no line. A refusal shows at the controller's next pass and the line goes once the provider has written the tag; allow about one to two minutes after each. These lines come first, so that a platform that shows only the first lines of `notHeld` keeps them.

The ConfigMap is the record; a platform may project it onto the composition's status, and finds it by the label `krateo.io/composition-report: "tags"`. The blueprint itself writes nothing to the status.
