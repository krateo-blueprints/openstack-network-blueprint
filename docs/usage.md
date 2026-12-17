---
type: Usage
title: Using the openstack-network blueprint
description: Installing the openstack-network blueprint as a composition or with helm, what it needs first, what a tenant sees, deleting, and the manual acceptance.
resource: openstack-network
tags:
  - krateo
  - openstack
  - usage
timestamp: 2026-12-17T00:00:00+00:00
---
# Usage

## Needs first

- [openstack-neutron-operator-kog](https://github.com/krateo-blueprints/openstack-neutron-operator-kog) 0.2.1 or
  later installed, so that `neutronnetworks`, `neutronsubnets`, `neutronrouters` and `neutronrouterinterfaces` in
  `network.openstack.krateo.io` exist. Released tags only; a pre-release is not supported.
- The four provider configurations of one name (`neutron-config` in `krateo-system` by default), each with the
  bearer-token Secret the KOG documents. The Secret holds a placeholder: the KOG's auth bridge injects the real token.
  The bridge decides the OpenStack project.
- For a router: a `NeutronNetwork` object that declares the external network (see the KOG's
  `chart/samples/external-network.yaml`), or the network's UUID.

## As a composition

```yaml
apiVersion: composition.krateo.io/v0-1-0   # v<chart version, dots as dashes>
kind: OpenstackNetwork
metadata:
  name: team-net
  namespace: my-team
spec:
  network:
    name: team-net
    cidr: 10.20.0.0/24
    dnsServers: ["1.1.1.1"]
  router:
    enabled: true
    externalNetwork:
      name: public
```

## With helm

```sh
helm install team-net oci://ghcr.io/krateo-blueprints/charts/openstack-network --version 0.1.0 \
  --namespace my-team --set network.name=team-net --set network.cidr=10.20.0.0/24
kubectl -n my-team get neutronnetworks.network.openstack.krateo.io,neutronsubnets.network.openstack.krateo.io
```

Helm itself renders once, so with plain `helm install` only the network is created; the rest appears when the release
is upgraded after the network has an id. A composition does this by itself.

## What a tenant sees

In the portal: a form with the network name, the address range, the name servers and a router switch with the
external network name. After creating it, the composition lists the Neutron objects it made. The network appears
first; the subnet follows within a reconcile once the network is Ready; with a router, the router and then the
attachment follow. Each object's own status carries the OpenStack id (`status.network.id`, `status.subnet.id`,
`status.router.id`) and the network's state (`status.network.status`). This blueprint does not project those into the
composition's own status. In OpenStack the objects appear under Network, Networks and Routers, in the project of the
configuration.

## Limits

- IPv4 only, one subnet, DHCP on.
- Prefix length 8 to 29; at most three name servers.
- The CIDR, the router and the external network cannot be changed in place; delete and recreate the composition.
- The chart does not check that the CIDR overlaps nothing in the project; OpenStack refuses an overlap with an
  attached network when the router interface is added.
- A name that the cloud already uses in the project is not refused by Neutron (network names are not unique).

## Deleting

Deleting the composition deletes the network, subnet, router and attachment in OpenStack. Anything a tenant attached
to the network by hand (servers, ports, floating IPs) makes the deletion wait until it is removed.

## Testing

A render and unit test needs no cluster: `helm unittest "$(hack/stamp.sh)"`. The Neutron kinds are generated at
runtime by oasgen-provider from the KOG's OpenAPI document, so their CRDs are not in any chart that CI could apply,
and a faithful install test needs a Neutron. Acceptance is therefore manual, on a platform with the KOG and a
project:

1. Create the composition above with the router off. Expect `NeutronNetwork` Ready, then a `NeutronSubnet` Ready
   with the CIDR, and both visible in OpenStack in the right project.
2. Update the composition to `router.enabled: true` with the external network name. Expect a `NeutronRouter` with the
   gateway on that network and a `NeutronRouterInterface` Ready.
3. Name an external network nobody declared. Expect the composition to report that the network is not declared.
4. Delete the composition. Expect every object gone in OpenStack.
