---
type: Configuration
title: openstack-network configuration
description: Every value of the openstack-network blueprint with its type, limits and default. The schema is closed: an unknown key is refused.
resource: openstack-network
tags:
  - krateo
  - openstack
  - configuration
timestamp: 2026-12-17T00:00:00+00:00
---
# Configuration

The schema (`chart/values.schema.json`) is closed at every level. `network` is required, and inside it `name`.

| value | type | default | limits |
|---|---|---|---|
| `network.name` | string | none, required | 1 to 255 characters, letters, digits, `.`, `_`, `-`, starting with a letter or digit |
| `network.cidr` | string | `192.168.100.0/24` | IPv4 address range in CIDR form, prefix length 8 to 29; can't be changed after creation |
| `network.dnsServers` | list of strings | `[]` | at most 3 distinct IPv4 addresses; empty uses the cloud's default |
| `router.enabled` | boolean | `false` | create a router with an external gateway and attach the subnet |
| `router.externalNetwork.name` | string | `""` | the external network's OpenStack name; required with the router unless an id is given |
| `router.externalNetwork.namespace` | string | `krateo-system` | where the `NeutronNetwork` object declaring it lives |
| `router.externalNetwork.id` | string | `""` | optional UUID; wins over the name |
| `configurationRef.name` | string | `neutron-config` | the provider configuration, same name for all four kinds |
| `configurationRef.namespace` | string | `krateo-system` | where the configuration lives |
| `enabled` | boolean | `true` | only the blueprint sandbox sets it `false` |
| `global` | object | injected | set by Krateo, not by hand |

`network.name` has no default on purpose: it is the name you will see in OpenStack. Rendering the chart needs it, so
every command in these docs sets it. The subnet is named `<network.name>-subnet` and the router `<network.name>-router`.

`chart/sandbox-values.yaml` is read by the blueprint sandbox only: a placeholder name and `enabled: false`, because the
objects need the Neutron KOG and a provider configuration the sandbox does not have. `chart/ci/default-values.yaml`
is the minimal values for the release's render gate. Neither is a default and neither is in the published package.

## The provider configuration and the project

The chart takes a reference to a provider configuration and nothing else about authentication. Which OpenStack
project the objects land in is decided by that configuration: the Neutron KOG's auth bridge signs in with the
credentials of one project, and every `Neutron*Configuration` that points at that bridge acts in it. A tenant's own
project therefore needs its own bridge and configuration. The chart neither creates them nor takes a credential.
