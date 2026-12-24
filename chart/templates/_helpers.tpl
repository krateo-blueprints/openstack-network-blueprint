{{- define "openstack-network.name" -}}
{{- .Release.Name | trunc 46 | trimSuffix "-" -}}
{{- end -}}

{{- define "openstack-network.labels" -}}
app.kubernetes.io/name: openstack-network
app.kubernetes.io/instance: {{ .Release.Name | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
# The composition's UID (global.compositionId, injected by Krateo). Read with a default and never `required`: the render
# that records the chart's images does not inject global.*.
krateo.io/composition-id: {{ .Values.global.compositionId | default "" | quote }}
{{- end -}}

{{- /* The served version of the Neutron KOG's kinds (openstack-neutron-operator-kog, OpenAPI document version 2.0), in
       the API group of the KOG instance that creates this composition's own objects (kog.resourceGroup). */ -}}
{{- define "openstack-network.kogVersion" -}}{{ .Values.kog.resourceGroup }}/v2-0{{- end -}}

{{- /* The same version in the group of the platform instance, where an administrator declares the external network
       (router.externalNetwork.resourceGroup). Only ever READ. */ -}}
{{- define "openstack-network.externalKogVersion" -}}{{ .Values.router.externalNetwork.resourceGroup }}/v2-0{{- end -}}

{{- define "openstack-network.configurationRef" -}}
configurationRef:
  name: {{ .Values.configurationRef.name | quote }}
  namespace: {{ .Values.configurationRef.namespace | quote }}
{{- end -}}

{{- /* The id the cloud assigned to one of this composition's own objects, read from the object's status, or "" while
       the object does not exist or has no id yet. Arguments: root context, kind, object name, status key (the
       envelope the KOG keeps the id under, e.g. "network"). A render with no cluster (helm template, CI) returns "". */ -}}
{{- define "openstack-network.ownId" -}}
{{- $obj := lookup (include "openstack-network.kogVersion" .root) .kind .root.Release.Namespace .objectName -}}
{{- if $obj -}}{{- dig "status" .key "id" "" $obj -}}{{- end -}}
{{- end -}}

{{- /* Resolves the external network to its UUID. Prints a JSON object {"id": "...", "resolved": true|false}:
       - router.externalNetwork.id, when given, wins and needs no lookup;
       - otherwise the NeutronNetwork object in router.externalNetwork.namespace whose spec.network.name is the
         external network's name, and the id in its status (empty while that object has no id yet);
       - with a cluster reachable and no such object, the render FAILS naming the network, so the composition says
         why there is no router instead of silently going without one. With no cluster (an offline render) the
         lookup cannot tell "absent" from "not asked", so it does not fail. */ -}}
{{- define "openstack-network.externalNetwork" -}}
{{- $en := .Values.router.externalNetwork -}}
{{- $id := "" -}}
{{- if $en.id -}}
{{- $id = $en.id -}}
{{- else -}}
{{- if not $en.name -}}
{{- fail "router.externalNetwork.name is required when router.enabled is true (or give router.externalNetwork.id)" -}}
{{- end -}}
{{- $found := false -}}
{{- $list := lookup (include "openstack-network.externalKogVersion" .) "NeutronNetwork" $en.namespace "" -}}
{{- range ($list.items | default list) -}}
{{- if eq (dig "spec" "network" "name" "" .) $en.name -}}
{{- $found = true -}}
{{- $id = dig "status" "network" "id" "" . -}}
{{- end -}}
{{- end -}}
{{- if and (not $found) (lookup "v1" "Service" "default" "kubernetes") -}}
{{- fail "the network in router.externalNetwork.name is not declared as a NeutronNetwork object in router.externalNetwork.namespace: ask a platform administrator to declare it, or set router.externalNetwork.id" -}}
{{- end -}}
{{- end -}}
{{- dict "id" $id "resolved" (ne $id "") | toJson -}}
{{- end -}}

{{- /* The oldest openstack-nova-operator-kog (neutron) that serves the NeutronTag kind, as the chart of that KOG
       numbers it. OPEN: empty until the kind has been proved against a real OpenStack. While it is empty the chart
       writes no tag at all, so a platform whose KOG does not serve the kind is never sent an object it cannot store.
       It is a constant of this chart, not a value: a tenant cannot set it. The only other way to switch the tags
       on is global.tagKogMin, which Krateo replaces on every render, so it exists for the chart's own tests. */ -}}
{{- define "openstack-network.tagKogMin" -}}
{{- /* set this to the first KOG version that serves NeutronTag */ -}}
{{- end -}}
