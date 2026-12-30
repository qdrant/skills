---
name: qdrant-search-speed-optimization
description: "Diagnoses and fixes slow Qdrant search. Use when someone reports 'search is slow', 'high latency', 'queries take too long', 'low QPS', 'throughput too low', 'filtered search is slow', 'facet counts are slow', 'filter panel is slow on large categories', or 'search was fast but now it's slow'. Also use when search performance degrades after config changes or data growth."
---

# Diagnose a problem

There are multiple possible reasons for search performance degradation. The most common ones are:

* Memory pressure: if the working set exceeds available RAM
* Complex requests (e.g. high `hnsw_ef`, complex filters without payload index)
* Competing background processes (e.g. optimizer still running after bulk upload)
* Problem with the cluster (e.g. network issues, hardware degradation)


## Single Query Too Slow (Latency)

Use when: individual queries take too long regardless of load.

### Diagnostic steps:

- Read the slow request log (v1.16+, always on, per node) to find the slowest unique operations over 50 ms [Slow request log](https://skills.qdrant.tech/md/documentation/ops-monitoring/slow-request-log/)
- Check if second run of the same request is significantly faster (indicates memory pressure: the working set no longer fits in RAM, so keep quantized vectors in RAM, see the fixes below)
- Try the same query with `with_payload: false` and `with_vectors: false` to see if payload retrieval is the bottleneck. If it is much faster, return less payload (see the fixes below)
- If request uses filters, try to remove them one by one to identify if a specific filter condition is the bottleneck

### Common fixes:

- Tune HNSW parameters: [Fine-tuning search](https://skills.qdrant.tech/md/documentation/ops-optimization/optimize/?s=fine-tuning-search-parameters)
- Enable in-memory quantization and keep the quantized vectors in RAM (`memory: pinned` on 1.19 or newer, `always_ram: true` on 1.18 or older) so the working set fits: [Scalar quantization](https://skills.qdrant.tech/md/documentation/manage-data/quantization/?s=scalar-quantization)
- Return less payload per hit: request only the fields the client needs with `with_payload` (a list of fields, or include/exclude), leave `with_vectors` off unless needed, and keep large blobs outside Qdrant. Payload is read for every returned point, so a lot of metadata per hit adds latency, especially when payload isn't held in RAM
- On v1.19+, store vectors as `datatype: turbo4` (4-bit, about 8x smaller) to cut disk reads. Lossy: the originals are no longer full precision, so check recall. Set it when creating the collection or adding a new named vector, so existing data must be re-ingested [turbo4](https://skills.qdrant.tech/md/documentation/manage-data/vectors/?s=turbo4)
- Reduce Vector Dimensionality with Matryoshka Models: [Matryoshka Models](https://skills.qdrant.tech/md/documentation/inference/matryoshka-models/?s=reduce-vector-dimensionality-with-matryoshka-models)
- Use oversampling + rescore for high-dimensional vectors [Search with quantization](https://skills.qdrant.tech/md/documentation/manage-data/quantization/?s=searching-with-quantization)
- Enable async I/O (`io_uring`) for disk-heavy workloads on Linux: `storage.performance.io_uring: auto` on Qdrant 1.19 or newer, `async_scorer: true` on 1.18 or older. Managed Qdrant Cloud enables it automatically from 1.20, so there is nothing to set there [Async I/O](https://skills.qdrant.tech/md/documentation/ops-configuration/memory-tiers/?s=async-io)


## Can't Handle Enough QPS (Throughput)

Use when: system can't serve enough queries per second under load.

- Reduce segment count (`default_segment_number` to 2) [Maximizing throughput](https://skills.qdrant.tech/md/documentation/ops-optimization/optimize/?s=maximizing-throughput)
- Use batch search API instead of single queries [Batch search](https://skills.qdrant.tech/md/documentation/search/search/?s=batch-search-api)
- Enable quantization to reduce CPU cost [Scalar quantization](https://skills.qdrant.tech/md/documentation/manage-data/quantization/?s=scalar-quantization)
- Add replicas to distribute read load [Replication](https://skills.qdrant.tech/md/documentation/scaling/distributed_deployment/?s=replication)


## Filtered Search Is Slow

Use when: filtered search is significantly slower than unfiltered. Most common SA complaint after memory.

- Create payload index on the filtered field [Payload index](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=payload-index)
- Use `is_tenant=true` for primary filtering condition: [Tenant index](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=tenant-index)
- Try ACORN algorithm for complex filters: [ACORN](https://skills.qdrant.tech/md/documentation/search/search/?s=acorn-search-algorithm)
- `nested` filter conditions check each remaining candidate's payload element by element, which is slow when many candidates remain. On Qdrant 1.20 or newer, create per-element indexes (the `nested` parameter of the payload index) on every field the nested filter uses, so Qdrant answers it from the indexes without reading payload [Per-element index](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=per-element-index-for-arrays-of-objects).
- Substring match (`match` with `substring`, 1.20+) is expensive: it checks every distinct value of the field, and Qdrant rejects it whenever strict mode is enabled (the Qdrant Cloud default). Prefer prefix match (keyword index with `prefix: true`) or full-text match where the use case allows. A keyword index, especially with `prefix`, speeds it up; a full-text index doesn't help [Substring match](https://skills.qdrant.tech/md/documentation/search/filtering/?s=substring-match)
- If payload index was added after HNSW build, trigger re-index to create filterable subgraph links


## Facet Counts Are Slow

Use when: a filter panel or other facet request is slow, especially on large categories, or someone asks how to store product attributes for faceting.

- Check how attributes are stored first. One list of `Name=Value` tags makes every request count all attributes of every matching product. Give each attribute its own indexed field and send one facet request per attribute in parallel [Store attributes for faceting](https://skills.qdrant.tech/md/documentation/ecommerce-search/facets-performance/?s=how-to-store-product-attributes-for-fast-faceting)
- Index only the attributes that panels show. If those don't fit in memory, let attributes that never appear on the same page share a field. Don't start there: shared fields are no faster, and they make writes and attribute changes harder [Share fields](https://skills.qdrant.tech/md/documentation/ecommerce-search/facets-performance/?s=reduce-memory-usage-by-sharing-attribute-fields)
- Set `limit` on every facet request: the default returns only 10 values, with no sign that the rest were cut off. For an attribute field, use the number of values the panel displays. For a shared field, set it high enough to return every value of the field on that page, because other attributes' values count toward the limit too [Facet counts](https://skills.qdrant.tech/md/documentation/manage-data/payload/?s=facet-counts)
- Keep the default approximate counts, and use `exact: true` only where a number must be guaranteed. Compare both on a sample of your own pages first [Approximate counts](https://skills.qdrant.tech/md/documentation/ecommerce-search/facets-performance/?s=are-approximate-facet-counts-accurate-enough)
- For a panel next to vector search results, decide what it must describe. For the whole neighborhood of the query, facet the most common category of the top results. For exactly the results shown, count their payload values in the application [Facets for search results](https://skills.qdrant.tech/md/documentation/ecommerce-search/facets-performance/?s=how-to-add-facets-to-vector-search-results)


## Optimize search performance with parallel updates

### Diagnostic steps

- Try to run the same query with `indexed_only=true` parameter, if the query is significantly faster, it means that the optimizer is still running and has not yet indexed all segments.
- If CPU or IO usage is high even with no queries, it also indicates that the optimizer is still running.

### Recommended configuration changes

- reduce `optimizer_cpu_budget` to reserve more CPU for queries
- As an alternative to `indexed_only`, set `prevent_unoptimized: true` (v1.17.1+, experimental) to prevent searching over unindexed data. When it's on, set `wait=false` on all write requests, or writes block until indexing catches up.

Learn more in the [read-write contention guide](https://skills.qdrant.tech/md/documentation/ops-optimization/read-write-contention/)


## What NOT to Do

- Set quantization to not stay in RAM (disk thrashing on every search): avoid `memory: cold`/`cached` on Qdrant 1.19 or newer; on 1.18 or older, avoid leaving `always_ram` false or unset while the original vectors are `on_disk: true`
- Put HNSW on disk for latency-sensitive production (only for cold storage)
- Increase segment count for throughput (opposite: fewer = better)
- Create payload indexes on every field (wastes memory)
- Merge all attributes into one tag list to save on facet requests or indexes (slower and more CPU per panel than one request per attribute)
- Blame Qdrant before checking optimizer status
