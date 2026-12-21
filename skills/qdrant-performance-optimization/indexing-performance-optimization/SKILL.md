---
name: qdrant-indexing-performance-optimization
description: "Diagnoses and fixes slow Qdrant indexing and data ingestion. Use when someone reports 'uploads are slow', 'indexing takes forever', 'optimizer is stuck', 'HNSW build time too long', or 'data uploaded but search is bad'. Also use when optimizer status shows errors, segments won't merge, or indexing threshold questions arise."
---

# What to Do When Qdrant Indexing Is Too Slow

Qdrant does NOT build HNSW indexes immediately. Small segments use brute-force until they exceed `indexing_threshold_kb` (default: 10000 KB, about 10 MB). Search during this window is slower by design, not a bug.

- Understand the indexing optimizer [Indexing optimizer](https://skills.qdrant.tech/md/documentation/ops-optimization/optimizer/?s=indexing-optimizer)


## Search Is Slow or Uneven After a Bulk Load

Use when: the upload finished but search is slow or inconsistent for minutes or hours, for example while the optimizer is still catching up.

- This is expected, not a bug or a misconfiguration. Segments below `indexing_threshold_kb` have no HNSW graph and are searched by brute force, and segments that just crossed it are queued for the optimizer, so some segments are indexed and others are not. Latency evens out once the optimizer finishes.
- Confirm it is progress and not a failure: `optimizer_status` only reports errors and stays `ok` the whole time optimization runs, so it is not the progress signal. Wait for the collection's `status` to go from `yellow` to `green` and for the indexed point count to approach the total [Collection info](https://skills.qdrant.tech/md/documentation/manage-data/collections/?s=collection-info)
- Tell the user how long it should last: large merges and HNSW rebuilds legitimately take hours on big datasets (see below), so judge it by optimizer progress, not wall-clock time.


## Uploads/Ingestion Too Slow

Use when: upload or upsert API calls are slow.
Identify bottleneck: client-side (network, batching) vs server-side (CPU, disk I/O)

For client-side, optimize batching and parallelism:

- Use batch upserts (64-256 points per request) and 2-4 parallel upload streams [Bulk upload](https://skills.qdrant.tech/md/documentation/manage-data/bulk-upload/)

For server-side, optimize Qdrant configuration and indexing strategy:

- Create 2 to 4 shards per machine; each shard has an independent update worker, so give each one its own upload stream [Multiple shards](https://skills.qdrant.tech/md/documentation/manage-data/bulk-upload/?s=create-collections-with-multiple-shards)
- Create payload indexes before HNSW builds (needed for filterable vector index) [Payload index](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=payload-index)


## Optimizer Stuck or Taking Too Long

Use when: optimizer running for hours, not finishing.

- Check actual progress via optimizations endpoint (v1.17+) [Optimization monitoring](https://skills.qdrant.tech/md/documentation/ops-optimization/optimizer/?s=optimization-monitoring)
- Large merges and HNSW rebuilds legitimately take hours on big datasets
- Check CPU and disk I/O (HNSW is CPU-bound, merging is I/O-bound, HDD is not viable)
- If `optimizer_status` shows an error, check logs for disk full or corrupted segments


## HNSW Build Time Too High

Use when: HNSW index build dominates total indexing time.

- Reduce `m` (default 16, good for most cases, 32+ rarely needed) [HNSW params](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=vector-index)
- Reduce `ef_construct` (100-200 sufficient) [HNSW params](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=vector-index). On Qdrant 1.21 or newer, segments of 30,000+ points built from scratch use PiPNN by default, which is faster than HNSW insertion and ignores `ef_construct`. Lower `indexing_effort` instead, which applies to both builders, and keep `indexing_algorithm` at `auto` [Indexing effort](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=indexing-effort) [PiPNN](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=indexing-algorithm-and-pipnn)
- Leave `max_indexing_threads` at 0 (auto) or cap it; the configuration reference suggests 8 to 16 [Configuration](https://skills.qdrant.tech/md/documentation/ops-configuration/configuration/)
- Use [GPU for indexing](https://skills.qdrant.tech/md/documentation/ops-configuration/running-with-gpu/) (v1.13+), which helps most with write-heavy workloads such as a large initial upload or frequent updates to a big collection.

## HNSW Index for Multi-Tenant Collections

Use when: every query filters by a tenant field and the global HNSW build dominates indexing time.

- Skip the global HNSW and build per-tenant graphs: at collection creation, set `payload_m` to a non-zero value, then `m: 0`. Queries without a tenant filter get slower, so only do this when cross-tenant search is rare [Calibrate performance](https://skills.qdrant.tech/md/documentation/manage-data/multitenancy/?s=calibrate-performance)
- On 1.21 or newer, a full-text index or another payload index with many values per point can still make Qdrant build the main graph with `m: 0`. Set `enable_hnsw: false` on that index if the build time comes back [Disable extra edges](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=disable-the-creation-of-extra-edges-for-payload-fields)

## Additional Payload Indexes Are Too Slow

Use when: HNSW builds slowly after adding payload indexes, especially on high-cardinality fields such as long `text`.

- Qdrant adds extra HNSW links for every payload index so filtered search keeps its quality. For a field with many unique values per point, disable those links and rely on the slower query-time [ACORN](https://skills.qdrant.tech/md/documentation/search/search/?s=acorn-search-algorithm) strategy instead [Disable extra edges](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=disable-the-creation-of-extra-edges-for-payload-fields)


## What NOT to Do

- Do not create payload indexes AFTER HNSW is built without triggering a re-index afterward -- filterable HNSW edges won't exist for the new index until segments are re-optimized
- Do not use `m=0` for bulk uploads into an existing collection, it might drop the existing HNSW and cause long reindexing 
- Do not diagnose slow or uneven search right after a bulk load as a defect or tune search parameters for it; check optimizer progress first, because unindexed segments are brute-forced by design
- Do not upload one point at a time (per-request overhead dominates)
