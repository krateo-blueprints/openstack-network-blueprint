---
type: ExampleIndex
title: openstack-network examples
description: Index of runnable examples for the openstack-network blueprint.
resource: openstack-network
tags:
  - krateo
  - openstack
  - examples
timestamp: 2026-12-17T00:00:00+00:00
---
# Examples

- [examples/basic](../examples/basic): an `OpenstackNetwork` with a subnet, two name servers and a router to the external
  network `public`.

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
```
