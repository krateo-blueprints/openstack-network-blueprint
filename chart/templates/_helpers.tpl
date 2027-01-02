{{- /* The cut at 46 is safe: the release name is "<composition name>-" plus 8 characters and Helm allows at most 53, so the composition name (at most 44 characters, unique in its namespace) is always kept whole. */ -}}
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
{{- define "openstack-network.kogVersion" -}}{{ include "openstack-network.kogGroup" . }}/v2-0{{- end -}}

{{- /* The API group of this composition's own objects. Where the platform says so (cmp-project-binding-settings, key
       kogResourceGroup), that is the group: kog.resourceGroup stays at the default or repeats it, and any other value stops the render.
       An object that already exists is not moved: when the platform's group differs from the one that holds this composition's
       NeutronNetwork (the default group or the value's), the render stops. Without the key the value is in charge, as before. */ -}}
{{- define "openstack-network.kogGroup" -}}
{{- $v := .Values.kog.resourceGroup -}}
{{- $s := lookup "v1" "ConfigMap" "krateo-system" "cmp-project-binding-settings" -}}
{{- $p := "" -}}
{{- if and $s $s.data -}}{{- $p = get $s.data "kogResourceGroup" | default "" | toString -}}{{- end -}}
{{- if not $p -}}
{{- $v -}}
{{- else -}}
{{- if and (ne $v "tenant.network.openstack.krateo.io") (ne $v $p) -}}{{- fail "kog.resourceGroup names an API group other than the one the platform set; remove it or leave the default" -}}{{- end -}}
{{- range $g := list "tenant.network.openstack.krateo.io" $v | uniq -}}
{{- if and (ne $g $p) ($.Capabilities.APIVersions.Has (printf "%s/v2-0/NeutronNetwork" $g)) -}}
{{- $old := lookup (printf "%s/v2-0" $g) "NeutronNetwork" $.Release.Namespace (include "openstack-network.name" $) -}}
{{- if $old -}}{{- fail "this network already exists in another API group; it can't be moved" -}}{{- end -}}
{{- end -}}
{{- end -}}
{{- $p -}}
{{- end -}}
{{- end -}}

{{- /* The same version in the group of the platform instance, where an administrator declares the external network
       (router.externalNetwork.resourceGroup). Only ever READ. */ -}}
{{- define "openstack-network.externalKogVersion" -}}{{ (include "openstack-network.externalPlace" . | fromJson).group }}/v2-0{{- end -}}

{{- /* Where the external networks are declared: namespace and API group. Where the platform says so, in the same named object as the
       project settings (cmp-project-binding-settings, keys externalNetworkNamespace and externalNetworkGroup), that is the place; the
       values stay for applications that already carry them: the default is accepted, any other value that differs from the platform's
       stops the render. A key the platform does not set leaves the value in charge. Prints a JSON object {"namespace", "group"}. */ -}}
{{- define "openstack-network.externalPlace" -}}
{{- $en := .Values.router.externalNetwork -}}
{{- $s := lookup "v1" "ConfigMap" "krateo-system" "cmp-project-binding-settings" -}}
{{- $d := dict -}}
{{- if and $s $s.data -}}{{- $d = $s.data -}}{{- end -}}
{{- $ns := $en.namespace -}}
{{- $group := $en.resourceGroup -}}
{{- with get $d "externalNetworkNamespace" -}}
{{- if and (ne $ns "krateo-system") (ne $ns .) -}}{{- fail "router.externalNetwork.namespace differs from the one the platform declares external networks in; remove it or leave the default" -}}{{- end -}}
{{- $ns = . -}}
{{- end -}}
{{- with get $d "externalNetworkGroup" -}}
{{- if and (ne $group "network.openstack.krateo.io") (ne $group .) -}}{{- fail "router.externalNetwork.resourceGroup differs from the one the platform declares external networks in; remove it or leave the default" -}}{{- end -}}
{{- $group = . -}}
{{- end -}}
{{- dict "namespace" $ns "group" $group | toJson -}}
{{- end -}}

{{- /* An object that already exists stays in the project it was created in: when the configuration this render assigns is not the one
       the live NeutronNetwork carries (read by its own name, in the release namespace), the render stops. A render with no cluster finds no
       object and goes on. */ -}}
{{- define "openstack-network.sameProject" -}}
{{- $want := (include "openstack-network.configurationRef" .) | fromYaml -}}
{{- $live := lookup (include "openstack-network.kogVersion" .) "NeutronNetwork" .Release.Namespace (include "openstack-network.name" .) -}}
{{- if and $live (hasKey $live "spec") (hasKey $live.spec "configurationRef") -}}
{{- $have := $live.spec.configurationRef -}}
{{- if or (ne ($have.name | default "") $want.configurationRef.name) (ne ($have.namespace | default "krateo-system") $want.configurationRef.namespace) -}}
{{- fail "this network already exists in the project it was created in; it can't be moved to another project" -}}
{{- end -}}
{{- end -}}
{{- end -}}

{{- /* Which provider configuration authenticates the objects, and so which OpenStack project they land in. The person does not choose it:
       the platform decides it from the namespace the application is in, by one named object in krateo-system,
       project-binding-<namespace> (a ConfigMap the platform writes). The namespace is .Release.Namespace, never a value.
       The configurationRef values stay for applications that already carry them: today's default is accepted; any other value that
       is not what the binding assigns stops the render. With no binding the default is used only while the platform's own switch
       (cmp-project-binding-settings, fallbackToDefault) is not "false"; otherwise the render stops. A render with no cluster
       (helm template, CI) finds no object and behaves as the fallback. The binding is read by name (one object), never listed. */ -}}
{{- define "openstack-network.configurationRef" -}}
{{- $v := .Values.configurationRef -}}
{{- $isDefault := and (eq $v.name "neutron-config") (eq $v.namespace "krateo-system") -}}
{{- $b := lookup "v1" "ConfigMap" "krateo-system" (printf "project-binding-%s" .Release.Namespace) -}}
{{- $s := lookup "v1" "ConfigMap" "krateo-system" "cmp-project-binding-settings" -}}
{{- $fallback := true -}}
{{- if and $s $s.data (eq (get $s.data "fallbackToDefault" | default "" | toString) "false") -}}{{- $fallback = false -}}{{- end -}}
{{- $name := "" -}}{{- $ns := "" -}}
{{- if $b -}}
{{- $name = get ($b.data | default dict) "neutronConfiguration" | default "" | toString -}}
{{- $ns = get ($b.data | default dict) "configurationNamespace" | default "krateo-system" | toString -}}
{{- if not $name -}}{{- fail "the project set up for this namespace names no provider configuration for this kind of object" -}}{{- end -}}
{{- if and (not $isDefault) (or (ne $v.name $name) (ne $v.namespace $ns)) -}}{{- fail "configurationRef names a provider configuration other than the one the platform assigned to this namespace; remove it or leave the default" -}}{{- end -}}
{{- else if $fallback -}}
{{- if not $isDefault -}}{{- fail "configurationRef names a provider configuration, and this namespace has no project set up; leave the default" -}}{{- end -}}
{{- $name = $v.name -}}{{- $ns = $v.namespace -}}
{{- else -}}
{{- fail "no project is set up for this namespace" -}}
{{- end -}}
configurationRef:
  name: {{ $name | quote }}
  namespace: {{ $ns | quote }}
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
       - otherwise the NeutronNetwork object in the namespace of openstack-network.externalPlace whose spec.network.name is the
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
{{- $place := include "openstack-network.externalPlace" . | fromJson -}}
{{- $list := lookup (include "openstack-network.externalKogVersion" .) "NeutronNetwork" $place.namespace "" -}}
{{- range ($list.items | default list) -}}
{{- if eq (dig "spec" "network" "name" "" .) $en.name -}}
{{- $found = true -}}
{{- $id = dig "status" "network" "id" "" . -}}
{{- end -}}
{{- end -}}
{{- if and (not $found) (lookup "v1" "Service" "default" "kubernetes") -}}
{{- fail "the network in router.externalNetwork.name is not declared as a NeutronNetwork object where external networks are declared (router.externalNetwork.namespace, or the place the platform sets): ask a platform administrator to declare it, or set router.externalNetwork.id" -}}
{{- end -}}
{{- end -}}
{{- dict "id" $id "resolved" (ne $id "") | toJson -}}
{{- end -}}

{{- /* The composition's tags, sorted once so that the NeutronTag objects and the status ConfigMap agree.
       Prints a JSON object {"tags": [{"key","tag"}], "notHeld": [{"key","reason"}]}:
       - the keys are those the platform lists (ConfigMap krateo-system/cmp-tag-properties, key `keys`, split at commas, blanks
         and line breaks) that the composition carries as a label;
       - tags: what can be written, "<key>=<value>", in the list's order, at most 50 (Neutron's limit per resource);
       - notHeld: the labels that are not written, each with its reason: listed keys that cannot be written, then every label
         without a prefix (no "/") whose key is not listed, so that nothing is dropped silently. Without the list there is one
         entry "(all)" instead of one per label. None of them stops the render. The reasons hold no colon: the ConfigMap keeps
         one "<key>: <reason>" line per entry.
       The namespace is cross-checked against the release's; a render with no cluster finds nothing. */ -}}
{{- define "openstack-network.tags" -}}
{{- $g := .Values.global }}
{{- $keys := list }}
{{- $haveList := false }}
{{- $labels := dict }}
{{- /* The ConfigMap is read from the platform namespace only, never from a value: a tenant can edit its own composition. */}}
{{- $cm := lookup "v1" "ConfigMap" "krateo-system" "cmp-tag-properties" }}
{{- if and $cm (hasKey $cm "data") (hasKey $cm.data "keys") }}
{{- $haveList = true }}
{{- $keys = regexSplit "[,\\s]+" (trim $cm.data.keys) -1 | compact | uniq }}
{{- end }}
{{- if and $g.compositionApiVersion $g.compositionKind $g.compositionName (eq ($g.compositionNamespace | default "") $.Release.Namespace) }}
{{- $self := lookup $g.compositionApiVersion $g.compositionKind $.Release.Namespace $g.compositionName }}
{{- if and $self (hasKey $self "metadata") (hasKey $self.metadata "labels") }}{{ $labels = $self.metadata.labels }}{{ end }}
{{- end }}
{{- $tags := list }}
{{- $notHeld := list }}
{{- range $key := $keys }}
{{- if hasKey $labels $key }}
{{- $value := get $labels $key | default "" }}
{{- $tag := printf "%s=%s" $key $value }}
{{- $reason := "" }}
{{- if not (regexMatch "^[A-Za-z0-9_-]+$" $key) }}
{{- $reason = "the key has characters other than letters, digits, - and _" }}
{{- else if not $value }}
{{- $reason = "the value is empty" }}
{{- else if not (regexMatch "^[A-Za-z0-9._:=-]+$" $value) }}
{{- $reason = "the value has characters Neutron does not take in a tag" }}
{{- else if gt (len $tag) 255 }}
{{- $reason = "key and value together are longer than 255 characters" }}
{{- else if ge (len $tags) 50 }}
{{- $reason = "over the limit of 50 tags on one resource" }}
{{- end }}
{{- if $reason }}
{{- $notHeld = append $notHeld (dict "key" $key "reason" $reason) }}
{{- else }}
{{- $tags = append $tags (dict "key" $key "tag" $tag) }}
{{- end }}
{{- end }}
{{- end }}
{{- $unlisted := list }}
{{- range $key := keys $labels | sortAlpha }}
{{- if and (not (contains "/" $key)) (not (has $key $keys)) }}{{ $unlisted = append $unlisted $key }}{{ end }}
{{- end }}
{{- if and $unlisted (not $haveList) }}
{{- $notHeld = append $notHeld (dict "key" "(all)" "reason" "the platform's key list was not found") }}
{{- else }}
{{- range $key := $unlisted }}
{{- $notHeld = append $notHeld (dict "key" $key "reason" "not on the platform's key list") }}
{{- end }}
{{- end }}
{{- dict "tags" $tags "notHeld" $notHeld | toJson -}}
{{- end -}}

{{- /* The resources of this composition that are tagged: each one that has an id (the router only while router.enabled). Prints a
       JSON object {"targets": [{"type","id","resource"}]}; resource is "<network|subnet|router>/<object name>". */ -}}
{{- define "openstack-network.tagTargets" -}}
{{- $name := include "openstack-network.name" . }}
{{- $targets := list }}
{{- $networkId := include "openstack-network.ownId" (dict "root" . "kind" "NeutronNetwork" "objectName" $name "key" "network") }}
{{- if $networkId }}{{ $targets = append $targets (dict "type" "networks" "id" $networkId "resource" (printf "network/%s" $name)) }}{{ end }}
{{- $subnetId := include "openstack-network.ownId" (dict "root" . "kind" "NeutronSubnet" "objectName" (printf "%s-subnet" $name) "key" "subnet") }}
{{- if $subnetId }}{{ $targets = append $targets (dict "type" "subnets" "id" $subnetId "resource" (printf "subnet/%s-subnet" $name)) }}{{ end }}
{{- if .Values.router.enabled }}
{{- $routerId := include "openstack-network.ownId" (dict "root" . "kind" "NeutronRouter" "objectName" (printf "%s-router" $name) "key" "router") }}
{{- if $routerId }}{{ $targets = append $targets (dict "type" "routers" "id" $routerId "resource" (printf "router/%s-router" $name)) }}{{ end }}
{{- end }}
{{- dict "targets" $targets | toJson -}}
{{- end -}}

{{- /* The name of the NeutronTag of one tag on one resource. Arguments: root, target (one of tagTargets), tag ("<key>=<value>"). */ -}}
{{- define "openstack-network.tagObjectName" -}}
{{- printf "%s-tag-%s" (include "openstack-network.name" .root | trunc 40 | trimSuffix "-") (sha256sum (printf "%s/%s/%s" .target.type .target.id .tag) | trunc 10) -}}
{{- end -}}

{{- /* What a live tag object says about its tag: "not allowed", "not found", "other", or "" (held, pending, being deleted or not there
       yet). Read from the status and reason of its conditions only: no condition message, and no text from OpenStack, is ever copied. */ -}}
{{- define "openstack-network.tagRefusal" -}}
{{- $ready := dict -}}{{- $synced := dict -}}
{{- range dig "status" "conditions" (list) . -}}
{{- if eq .type "Ready" -}}{{- $ready = . -}}{{- end -}}
{{- if eq .type "Synced" -}}{{- $synced = . -}}{{- end -}}
{{- end -}}
{{- $reason := $ready.reason | default "" -}}
{{- if and (eq ($ready.status | default "") "False") (ne $reason "Pending") (not (dig "metadata" "deletionTimestamp" "" .)) -}}
{{- if eq $reason "AuthorizationDenied" -}}not allowed
{{- else if contains "NotFound" $reason -}}not found
{{- else if or (eq ($synced.status | default "") "False") (regexMatch "Failed|Refused|Unreachable" $reason) -}}other
{{- end -}}
{{- end -}}
{{- end -}}

{{- /* The sentence for tags that are set on a platform that does not serve the NeutronTag kind. */ -}}
{{- define "openstack-network.notServedMessage" -}}
Tags are set, but this platform can't write them to the network yet. They stay on this object until the network provider is updated.
{{- end -}}

{{- /* The name of the status ConfigMap. */ -}}
{{- define "openstack-network.tagsName" -}}
{{- printf "%s-tags" (include "openstack-network.name" . | trunc 57 | trimSuffix "-") -}}
{{- end -}}

{{- /* The global request id for the calls that create, change and delete one object of this composition: req-<the composition's UID>.
       OpenStack writes it into its own records, so they can be found by the composition's UID. It names the composition, not one
       change of it, and proves nothing about who asked. Arguments: root context, apiVersion, kind, object name.
       It is decided when the object is created, and only where the platform says its provider knows the field
       (cmp-project-binding-settings, key sendRequestId: "true"). An object that already exists keeps what it has, with or without:
       the provider can't apply a later change of this field and would report the object as not up to date. */ -}}
{{- define "openstack-network.requestId" -}}
{{- $live := lookup .apiVersion .kind .root.Release.Namespace .objectName -}}
{{- if $live -}}
{{- dig "spec" "X-Openstack-Request-Id" "" $live -}}
{{- else -}}
{{- $s := lookup "v1" "ConfigMap" "krateo-system" "cmp-project-binding-settings" -}}
{{- $uid := .root.Values.global.compositionId | default "" | toString -}}
{{- if and $s $s.data (eq (get $s.data "sendRequestId" | default "" | toString) "true") (regexMatch "^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$" $uid) -}}
req-{{ $uid }}
{{- end -}}
{{- end -}}
{{- end -}}
