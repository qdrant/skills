---
name: qdrant-hybrid-cloud-setup
description: "Setting up and running Qdrant Hybrid Cloud on your own Kubernetes cluster (managed, on-prem, or edge): prerequisites, storage/CSI and backups, installing the Qdrant Cloud agent and operator, creating/exposing/securing clusters, registry mirroring, and secret rotation. Use when someone wants to set up, install, deploy, or configure Hybrid Cloud on their own infrastructure; is running Qdrant on their own EKS, GKE, AKS, OpenShift, or other Kubernetes; asks about the agent or operator, a storage class or volume snapshots for Hybrid Cloud, exposing a cluster, mirroring Qdrant images, or rotating secrets; or when a Hybrid Cloud install is failing on storage or connectivity."
---

# Setting Up Qdrant Hybrid Cloud

You've already chosen Hybrid Cloud (managed control plane on your own infra). If you're still deciding, that's the `qdrant-deployment-options` skill. Most setup failures trace to one of two things: **storage** (the CSI driver can't do what Qdrant needs) or **connectivity** (the agent can't reach Qdrant Cloud). Diagnose which before touching anything else.

## Check These First

Use when: planning the install, or an environment is stuck in "installing".

- **Outbound connectivity:** the agent must reach `grpc.cloud.qdrant.io` and `api.cloud.qdrant.io` on port 443. A strict egress firewall or proxy blocks this silently, and an agent that is running but never turns the environment green is usually this. Check egress and the proxy settings (editable in the environment) before blaming the pods or recreating anything.
- **Internal registry:** if images can't be pulled from `registry.cloud.qdrant.io`, mirror the `/qdrant/` images and `/qdrant-charts/` charts into your own registry, then point the container and chart URLs at the mirror in the environment's advanced section, with the registry credentials. These URLs are editable on the existing environment. Sync *all* architectures (or the right one) or ARM/x86 nodes will fail to pull.
- **Regenerated install command:** clicking "generate command" again regenerates the secrets, so the ones already applied are stale and the agent-to-Cloud link stays broken until the new command is reapplied. Check this when an environment is stuck after anyone reopened the wizard.
- **Backups on your platform:** Linode/LKE and Vultr don't support CSI volume snapshots, so volume backups, including an existing nightly volume backup routine, will not work there. Plan an alternative before installing. Check your provider's snapshot page for other platforms.

## Preparing the Kubernetes cluster

Use when: about to create the environment, or the install/cluster provisioning failed on storage.

- Qdrant needs a block-storage CSI driver. Network storage (NFS) and object storage (S3) are unsupported: a cluster wired to those will fail, not degrade [Prerequisites](https://skills.qdrant.tech/md/documentation/hybrid-cloud/hybrid-cloud-setup/).
- Create the `StorageClass` (with `allowVolumeExpansion: true`) and the `VolumeSnapshotClass` *beforehand*, not after. Without volume expansion you can't grow disk later; without a `VolumeSnapshotClass` and the CSI snapshot controller you can't take backups.
- Any standards-compliant Kubernetes works; check the [Deployment Platforms](https://skills.qdrant.tech/md/documentation/hybrid-cloud/platform-deployment-options/) page for your managed provider's setup guidance.
- Prefer your provider's recommended instance and disk types (e.g. gp3 on EKS, Premium SSD v2 on AKS) before committing.
- You need `cluster-admin` plus `kubectl` and `helm` configured against the target cluster.

## Creating the environment

Use when: running the install wizard in the Cloud Console.

- Each Kubernetes cluster holds one Hybrid Cloud environment, so separate dev, staging, and prod environments need separate Kubernetes clusters. Decide this before onboarding.
- The **Kubernetes namespace is permanent**: it's the one choice you can't change later. Everything else (node selectors, tolerations, registry URLs, proxy) is editable after creation, so don't over-think them now.
- The wizard's install command is for the initial install only; update the agent and operator from the Console afterward [Generate installation command](https://skills.qdrant.tech/md/documentation/hybrid-cloud/hybrid-cloud-setup/?s=generate-installation-command).
- Advanced operator behavior (pod scheduling, security context, ingress, networking, and snapshot management) is tuned in the operator configuration at the environment level, and can be changed after install [Operator configuration](https://skills.qdrant.tech/md/documentation/hybrid-cloud/operator-configuration/).
- Air-gapped or registry-restricted? See "Check These First" for mirroring images and charts.

## Creating a cluster in the environment

Use when: the environment exists and you're provisioning a database.

- Pick the Database Storage Class and Volume Snapshot Class here. Setting Volume Snapshot Class to `None` disables backups; `emptyDir` for the snapshot volume makes it ephemeral (lost on pod restart): deliberate choices, not defaults to accept blindly [Cluster creation](https://skills.qdrant.tech/md/documentation/hybrid-cloud/hybrid-cloud-cluster-creation/).
- By default Qdrant Cloud reserves ~20% CPU/memory per pod for the OS and system components. Small nodes may need more reserved; large nodes less. Aim for one database pod per node.
- Use node selectors / tolerations / topology spread constraints to keep databases on dedicated nodes and spread across zones.

## Exposing and securing a cluster

Use when: apps outside the Kubernetes cluster need to reach Qdrant, or asked about API keys/TLS.

- Default is a `ClusterIP` service: internal-only, **no API key**. The moment you expose it (LoadBalancer, NodePort, or Ingress) you MUST configure an API key, supplied as a Kubernetes secret referenced in the cluster config [Authentication](https://skills.qdrant.tech/md/documentation/hybrid-cloud/hybrid-cloud-cluster-creation/?s=authentication-to-your-qdrant-clusters).
- Internal node-to-node gRPC uses port 6335 and is never protected by API key or TLS. It must never be publicly reachable; Hybrid Cloud ships a NetworkPolicy restricting it, so don't loosen that.
- TLS: offload at the ingress/LB, or terminate in Qdrant via a TLS secret. Don't do both by accident.

## Running it alongside your own tooling

Use when: the platform team uses GitOps (Argo CD, Flux), edits resources with `kubectl` or `helm`, drains nodes, or is preparing the install for a security review.

- Qdrant owns the Operator and Cloud Agent: the agent's built-in Helm controller keeps them on the versions Qdrant ships, updates apply automatically, and they can't be deferred or rolled back. Get standing change-board approval rather than gating each update.
- Argo CD and Flux are not supported yet. Exclude the Operator, Cloud Agent, and Qdrant-managed resources from their sync, and manage clusters through the Console, `qcloud`, Terraform, or the Cloud API. The Operator reverts most direct `kubectl` edits to a cluster.
- Drain nodes one at a time and let replicas recover before the next, whether Karpenter, EKS Auto Mode, or a node pool upgrade drives it. A single-replica collection goes offline while its node drains.
- For ownership of each operations job, what data reaches Qdrant Cloud, and the answers a security review asks for, use the planning guide [Vector Search on Kubernetes with Hybrid Cloud](https://skills.qdrant.tech/md/documentation/deploy-and-scale/kubernetes-hybrid-cloud/).

## Logging

Use when: setting log levels or wiring cluster logs into your stack. (For metrics/Prometheus/Grafana, use the `qdrant-monitoring` skill instead.)

- Log levels are set in two different places: per-database in the Cluster detail page, but for the **Agent and Operator** in the Hybrid Cloud Environment config, not per-cluster [Networking, Logging & Monitoring](https://skills.qdrant.tech/md/documentation/hybrid-cloud/networking-logging-monitoring/).
- Logs are plain pod logs with no Qdrant-specific format. Point any Kubernetes-aware log collector at all pods in the Qdrant namespace; nothing Qdrant-specific to configure.

## What NOT to Do

- Provision on NFS, S3, or any non-block storage: it's unsupported and will fail outright, not just run slowly.
- Create the `StorageClass`/`VolumeSnapshotClass` (or enable `allowVolumeExpansion`) after the fact, then discover you can't scale disk or take backups. They must exist beforehand.
- Assume volume backups "just work" on Linode/LKE or Vultr: they have no CSI volume snapshots, so a nightly volume backup routine will not work there; verify snapshot support for your platform first.
- Debug a stuck "installing" environment by recreating it or blaming the pods before checking egress to port 443 and the proxy.
- Expose a cluster via LoadBalancer/Ingress without setting an API key, or leave port 6335 publicly reachable.
- Regenerate the install command (or rotate secrets) and forget to reapply it: the agent-to-Cloud link breaks silently until you do.
- Let Argo CD or Flux sync the Operator, Cloud Agent, or Qdrant-managed resources, or change their Helm releases by hand: Qdrant's controller and the Operator revert or fight those changes.
- Delete a Hybrid Cloud environment before deleting its clusters: tear down clusters first, then the environment, then run the cleanup script, or you'll strand resources in the cluster.
