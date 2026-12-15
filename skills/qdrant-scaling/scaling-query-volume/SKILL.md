---
name: qdrant-scaling-query-volume
description: "Guides Qdrant query volume scaling. Use when someone asks 'query returns too many results', 'scroll performance', 'large limit values', 'paginating search results', 'fetching many vectors', or 'high cardinality results'."
---

# Scaling for Query Volume

Problem: When a query has a large limit (e.g. 1000) and there are multiple shards (e.g. 10), naively each shard must return the full 1000 results, totaling 10,000 scored points transferred and merged. This is wasteful since data is randomly distributed across auto-shards.

## Core idea

Instead of asking every shard for the full limit, ask each shard for a smaller limit computed via Poisson distribution statistics, then merge. This is safe because auto-sharding guarantees random, independent data distribution.

## When it activates

- More than 1 shard
- Auto-sharding is in use (all queried shards share the same shard key)
- The request's limit + offset >= SHARD_QUERY_SUBSAMPLING_LIMIT (128)
- The query is not exact (`exact=true` turns subsampling off, so every shard returns its full limit)

It is automatic: there is no setting to enable or tune. If a query meets these conditions, Qdrant is already doing it, so do not recommend turning it on, and do not treat a slow large-limit query as a throughput problem that needs more shards or replicas.

## Key tradeoff

 The strategy trades a small probability of slightly incomplete results for a large reduction in inter-shard data transfer, especially for high-limit queries across many shards. The 1.2x safety factor and the 99.9% Poisson threshold keep the error rate very low, comparable to inaccuracies already introduced by approximate vector indices like HNSW.

## What subsampling does not fix

A top-2000 query is still much heavier than a top-10 query after subsampling, because the work that scales with the result size remains:

- Scoring more candidates in each shard
- Merging the per-shard lists into one ranked list
- Fetching payloads and vectors for every returned point (hydration)
- Serializing and transferring all of the returned points to the client

To reduce that cost, shrink what is returned: lower `limit`, set `with_payload: false` and `with_vectors: false` or select only the fields needed, and paginate with `offset` (or fetch one larger batch and paginate client-side) instead of one very large query. Scroll is not a substitute here: it has no query vector and returns points unranked, so it drops the similarity ranking a search query provides.

## What NOT to Do

- Do not present per-shard subsampling as something to enable, configure, or tune; it is automatic when its conditions are met.
- Do not set `exact=true` to "fix" a large-limit query; it disables subsampling and brings back the full cross-shard transfer.
- Do not treat a slow large-limit query as a QPS or throughput problem and add shards or replicas; the cost comes from the result size.
