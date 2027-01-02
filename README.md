# openstack-network-blueprint

## What is this

A [Krateo](https://krateo.io) blueprint that lets a tenant create an OpenStack network from the portal form, in the
tenant's own OpenStack project, through the [Neutron KOG](https://github.com/krateo-blueprints/openstack-neutron-operator-kog).

- one `NeutronNetwork`
- one `NeutronSubnet` (IPv4, DHCP on, name servers of your choice)
- optionally one `NeutronRouter` with a gateway on an external network, and the `NeutronRouterInterface` that attaches the subnet

Every object is namespaced and lives in the composition's namespace. No Secret, no image, no credential.

## Read this before you install

- **It creates real OpenStack objects**, in the project of the provider configuration you reference.
- **Deleting the composition deletes them.** Anything attached to the network by hand blocks the deletion until removed.
- **It needs the Neutron KOG, release 0.2.1 or later**, and a provider configuration of one name for the four Neutron
  configuration kinds. By default the chart names `neutron-config` in `krateo-system` (`configurationRef`).
- **The project is the configuration's.** The chart takes a reference, never a credential.
- **Later objects appear after earlier ones are Ready.** The subnet waits for the network's id, the router interface for
  the router's and subnet's. See [docs/overview.md](docs/overview.md).
- **The external network is named in the form** and resolved from the `NeutronNetwork` object an administrator declared
  for it; an undeclared name fails and says so.

## Install

Published to `oci://ghcr.io/krateo-blueprints/charts/openstack-network`, on the marketplace channel `blueprints`.

```sh
helm install team-net oci://ghcr.io/krateo-blueprints/charts/openstack-network --version <version> \
  --namespace my-team --set network.name=team-net
```

As a composition, core-provider generates the `OpenstackNetwork` kind from the chart's schema; see [docs/usage.md](docs/usage.md).

## Configure

| value | default | what it is |
|---|---|---|
| `network.name` | none, required | the network's name in OpenStack |
| `network.cidr` | `192.168.100.0/24` | the subnet's IPv4 range, prefix 8 to 29; can't be changed after creation |
| `network.dnsServers` | `[]` | up to three IPv4 name servers |
| `router.enabled` | `false` | create a router with an external gateway |
| `router.externalNetwork.name` | `""` | the external network's name; required with the router unless an id is given |
| `router.externalNetwork.id` | `""` | optional UUID, wins over the name |
| `configurationRef` | `neutron-config` in `krateo-system` | the provider configuration |

The schema is closed: an unknown value is refused. See [docs/configuration.md](docs/configuration.md).

## Tags

Where the platform lists tag keys to mirror, the composition's labels with those keys are written as `key=value` Neutron tags on the
network, the subnet and the router, and follow later changes. A label that is not written is listed with its reason in the
`<release name>-tags` ConfigMap, which also names tags that OpenStack did not accept. The ConfigMap is the record; a platform may project it onto the composition's status, and finds it by the label `krateo.io/composition-report: "tags"`. See [docs/overview.md](docs/overview.md#tags-on-the-network-subnet-and-router).

Each `NeutronTag` names the tag it stands for, for status reports, in two annotations: `krateo.io/report-item` (the key,
never the value) and `krateo.io/report-resource` (`network/`, `subnet/` or `router/` and the object's name).

## Examples

[examples/basic](examples/basic) is an `OpenstackNetwork` with a subnet, two name servers and a router.

## Docs

- [docs/overview.md](docs/overview.md): how the objects depend on each other
- [docs/configuration.md](docs/configuration.md): every value, its limits and default
- [docs/usage.md](docs/usage.md): installing, what a tenant sees, limits, manual acceptance
- [docs/api.md](docs/api.md): the generated kind and served version
- [docs/examples.md](docs/examples.md): the examples
- [docs/release.md](docs/release.md): how to release, and the tag rule
- [docs/log.md](docs/log.md): what changed and why

## Develop & release

```sh
helm plugin install https://github.com/helm-unittest/helm-unittest --version 1.2.1
helm unittest "$(hack/stamp.sh)"      # the chart's tests, on a copy with the version stamped
helm lint --strict "$(hack/stamp.sh)" --set network.name=example-net
```

`lint.yaml` must pass on a commit before `release-oci.yaml` will publish it. Then tag `X.Y.Z` on `main`: the tag is
the published chart version, stamped into `Chart.yaml` and the CompositionDefinition. See [docs/release.md](docs/release.md).

Licensed under the Apache License 2.0.

## Which project

The platform assigns the project of a namespace; the application does not choose it. Set the project binding before the first network or volume is created. One that already exists under another configuration keeps running, but can't be changed any more: the render stops with "this network already exists in the project it was created in; it can't be moved to another project". Create it again in the assigned project and delete the old one.
