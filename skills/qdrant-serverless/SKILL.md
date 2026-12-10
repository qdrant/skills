---
name: qdrant-serverless
description: "Guides building on Qdrant Serverless once it's chosen: designing a collection whose schema can't change after creation, precision tiers, delayed write visibility, rejected requests, cost limits, connecting and securing a space, and moving cluster collections into a space. Use when someone says 'Qdrant Serverless', 'serverless space', 'QdrantServerless client', 'which precision tier', 'add a payload index to my serverless collection', 'upserted points not showing up in search', 'serverless request rejected', 'spend limit reached', or 'move my cluster collection to Serverless'."
---

# Building on Qdrant Serverless

Serverless is not a small cluster. It has no nodes, shards, replicas, HNSW or quantization settings, or version to manage, so cluster advice on sizing, scaling, and index tuning doesn't apply. Two things decide whether it works: a collection's schema is final once it's created, and writes become searchable after a delay. Get the schema right before the first upload. Serverless is in beta, so check the docs before stating a limit or a default [Qdrant Serverless](https://skills.qdrant.tech/md/documentation/serverless/).


## Serverless or a Dedicated Cluster?

Use when: picking a deployment for a new project, or checking whether an existing workload fits Serverless.

- Choose Serverless for many tenants of uneven size, low or bursty query traffic, or data volumes that keep changing [When to use Serverless](https://skills.qdrant.tech/md/documentation/serverless/?s=when-to-use-serverless)
- Choose a dedicated cluster for large single-tenant or latency-critical workloads, or when the user needs a specific cloud provider, index or quantization control, update or delete by filter, lookups, aliases, snapshots, backups, audit logs, private links, or customer-managed keys [Limitations and differences](https://skills.qdrant.tech/md/documentation/serverless/?s=limitations-and-differences)
- To compare with Edge and self-hosted options, use the [deployment options skill](../qdrant-deployment-options/SKILL.md) [Deployment options](https://skills.qdrant.tech/md/documentation/deployment-options/)


## Designing a Collection You Can't Change Later

Use when: creating a collection, or the user wants to add a vector or payload index, or change vector settings, on an existing one.

- Declare every dense and sparse vector and every payload index at creation. None can be added, removed, or changed later. The only path is a new collection, a full re-upload, and deleting the old one [Not supported](https://skills.qdrant.tech/md/documentation/serverless/?s=not-supported)
- Index every field the application filters on. A filter on an unindexed field is rejected, not slow, and the index can't be added afterward [Payload indexes](https://skills.qdrant.tech/md/documentation/serverless/collections/?s=payload-indexes)
- Choose a precision tier per vector instead of HNSW and quantization settings. The tier configurations aren't published, so benchmark recall on the user's own data, starting from the default `High` [Precision tiers](https://skills.qdrant.tech/md/documentation/serverless/?s=precision-tiers)
- Give each tenant its own collection with the same configuration, and scope each tenant's API key to its collection. This reverses the payload-partitioning default on clusters [Multitenancy on Serverless](https://skills.qdrant.tech/md/documentation/manage-data/multitenancy/?s=multitenancy-on-serverless)
- Swapping embedding models means a new collection and a full re-upload. There are no aliases, so the application switches collection names itself [API differences](https://skills.qdrant.tech/md/documentation/interfaces/?s=api-differences)


## Points Not Searchable Yet

Use when: a search right after an upsert misses the point or returns its old version, or the point count is missing or stale.

- Writes are queued, applied in the background, and picked up by search workers later. A miss right after a write is expected, not a failed write [Delayed update visibility](https://skills.qdrant.tech/md/documentation/serverless/?s=delayed-update-visibility)
- Set `wait=true` when the next step needs the point searchable, and always set `wait` explicitly: defaults differ by client, and the Python Serverless client defaults to `false` while the Python cluster client defaults to `true` [Updates](https://skills.qdrant.tech/md/documentation/interfaces/?s=updates)
- Under heavy writes, new points stay hidden until they're indexed. A `wait=true` write that adds such points waits, then returns the status `wait_timeout`, or a timeout error if no `timeout` is set. The write is stored either way: don't retry it as failed [Delayed update visibility](https://skills.qdrant.tech/md/documentation/serverless/?s=delayed-update-visibility) [Updates](https://skills.qdrant.tech/md/documentation/interfaces/?s=updates)
- A missing point count on a new collection, or a stale one, is normal [With the API](https://skills.qdrant.tech/md/documentation/serverless/collections/?s=with-the-api)


## Requests Rejected

Use when: a write or search fails on Serverless, especially one that works on a cluster.

- Update and delete by filter are rejected. Find the point IDs first, then update or delete by ID [Update and delete by filter](https://skills.qdrant.tech/md/documentation/interfaces/?s=update-and-delete-by-filter)
- Searches that would scan the whole collection are rejected: a filter on a field with no compatible payload index, or `exact=true` except when rescoring prefetch results. The fix is a new collection with the index, not a query flag [Exact search and unindexed filters](https://skills.qdrant.tech/md/documentation/interfaces/?s=exact-search-and-unindexed-filters)
- Requests, payloads, results, prefetches, and filters have hard caps. Check them before sizing batches or nesting queries [Quotas and limits](https://skills.qdrant.tech/md/documentation/serverless/quotas-and-limits/)
- Writes rejected while searches work: a collection reached Max Storage per Collection (2 GiB on a new space) or the space reached its storage limit. Reads and writes rejected, deletes included: the monthly spend limit is set to block and was reached, so the space stays blocked until the month ends in UTC, unless the user raises the limit or switches it to alert only. For what a space costs, link the pricing docs instead of quoting rates [Cost control and quotas](https://skills.qdrant.tech/md/documentation/serverless/spaces/?s=cost-control-and-quotas) [What you pay for](https://skills.qdrant.tech/md/documentation/serverless/architecture/?s=what-you-pay-for)
- Requests from one machine rejected: check the space's allowed IP ranges. The Console's Collections and Points tabs also need the user's own IP on the list [Allowed IP ranges](https://skills.qdrant.tech/md/documentation/serverless/security/?s=allowed-ip-ranges)
- Errors rise while the space's own metrics look normal: check the Qdrant Cloud status page [Space health and platform health](https://skills.qdrant.tech/md/documentation/serverless/monitoring/?s=space-health-and-platform-health)


## Connecting and Securing a Space

Use when: connecting an application to a space, or handing out access.

- Use the Serverless client, not the cluster client: `QdrantServerless` in Python and Rust, the `serverless` package in Go, `QdrantServerlessClient` in Java and .NET. Queries carry over unchanged, collection management doesn't. Connect over HTTPS on port 443, with no separate REST and gRPC ports. The docs list no JavaScript or TypeScript Serverless client [Connect to a space](https://skills.qdrant.tech/md/documentation/serverless/connect/)
- Give each application its own space API key with the narrowest scope: collection access where possible, read-only for query-only apps, metrics-only for a Prometheus scraper of `/sys_metrics` [Space API keys](https://skills.qdrant.tech/md/documentation/serverless/security/?s=space-api-keys)
- To create spaces, keys, and limits from scripts or an agent, use `qcloud serverless` or the Qdrant Cloud MCP; see the [Cloud skill](../qdrant-cloud/SKILL.md) [Manage spaces](https://skills.qdrant.tech/md/documentation/serverless/spaces/)


## Moving a Cluster Collection to Serverless

Use when: migrating data from a dedicated cluster into a space.

- Use the Migration Tool with `--target.serverless`. HNSW, quantization, shards, and shard keys don't carry over, and every vector gets the `High` tier [Migrate to Serverless](https://skills.qdrant.tech/md/documentation/serverless/migrate/)
- To choose tiers or a different set of payload indexes, create the target collection first. The tool then copies only the points [Custom configuration](https://skills.qdrant.tech/md/documentation/serverless/migrate/?s=custom-configuration)
- To split a shared multitenant collection into one collection per tenant, put a `{field}` placeholder in `--target.collection`. The tool then skips its point-count check, so verify each tenant's count once writes settle [Migrate multitenant collections](https://skills.qdrant.tech/md/documentation/serverless/migrate/?s=migrate-multitenant-collections) [After the migration](https://skills.qdrant.tech/md/documentation/serverless/migrate/?s=after-the-migration)


## What NOT to Do

- Size, scale, or tune Serverless like a cluster: there are no node, shard, replica, HNSW, quantization, or version settings
- Create a collection before its schema is final, expecting to add a vector or payload index later
- Leave a filtered field without a payload index: the search is rejected, and the index can't be added later
- Put many tenants in one shared collection, the cluster default: give each tenant its own collection
- Treat a missing point right after an upsert, a missing point count, or a `wait_timeout` as a failed write and retry it
- Rely on a client's default `wait`: it differs between clients, and between cluster and Serverless clients
- Port cluster code that uses update or delete by filter, lookups, aliases, or snapshots without replacing those calls
- Promise backups or snapshots: Serverless doesn't support them [Not supported](https://skills.qdrant.tech/md/documentation/serverless/?s=not-supported)
