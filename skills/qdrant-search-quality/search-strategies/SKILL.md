---
name: qdrant-search-strategies
description: "Guides Qdrant search strategy selection. Use when someone asks 'should I use hybrid search?', 'how to rerank?', 'results are not relevant', 'I don't get needed results from my dataset but they're there', 'retrieval quality is not good enough', 'results too similar', 'need diversity', 'MMR', 'relevance feedback', 'recommendation API', 'discovery API', 'sort search results by price', 'how much should I boost popular products', 'filter or boost in-stock items', 'rank nearby stores higher', or 'missing keyword matches'"
allowed-tools:
  - Read
  - Grep
  - Glob
---

# How to Improve Search Results with Advanced Strategies

These strategies complement basic vector search. Use them after confirming the embedding model is fitting the task and HNSW config is correct. If exact search returns bad results, verify the selection of the embedding model (retriever) first.
If the user wants to use a weaker embedding model because it is small, fast, and cheap, use reranking or relevance feedback to improve search quality.

Each symptom may require a different strategy: diagnose and address them independently. A single project can have multiple symptoms at once, and fixing one (e.g. adding hybrid search for keyword misses) may not fix the others (e.g. redundant results may still need MMR; poor precision may still need reranking).

| Symptom | Strategy |
| --- | --- |
| Missing exact/keyword matches | Hybrid search |
| Right documents exist but rank low (good recall, poor precision) | Multistage queries / reranking |
| Dense retriever misses relevant items entirely, or reranking too costly | Relevance feedback |
| Results are redundant / near-duplicate | MMR |
| Need to steer with example points | Recommendation / Discovery API |
| Need business-logic-based ranking | Score boosting |

## Missing Keyword Matches or Need to Combine Multiple Search Signals

Use when: pure vector search misses keyword/domain term matches, or the use case benefits from combining searches on multiple representations (including languages and modalities) of the same item.

See how to use [hybrid search](hybrid-search/SKILL.md)

## Right Documents Found But Not in the Top Results

Use when: good recall but poor precision (right docs in top-100, not top-10).

- See how to use [Multistage queries](https://skills.qdrant.tech/md/documentation/search/hybrid-queries/?s=multi-stage-queries), for example with late interaction rerankers through [Multivectors](https://skills.qdrant.tech/md/documentation/manage-data/vectors/?s=multivectors).
- Cross-encoder rerankers via FastEmbed [Rerankers](https://skills.qdrant.tech/md/documentation/fastembed/fastembed-rerankers/)
- Before adding a ranking stage: score your candidate pool as if perfectly ordered and compare it to what you return today. A small gap means ranking is near its ceiling, so fix retrieval or candidate depth instead.
- See [how to choose, test and size a reranker, and how to tell a real gain from a false one](https://skills.qdrant.tech/md/documentation/search-tuning/when-a-reranker-is-worth-it/)

## Dense Retriever Misses Relevant Items or Reranking Is Too Costly

Use when: dense retriever misses relevant items you know exist in the collection; relevant documents lie outside the initial ANN retrieval pool; reranking a large candidate pool is too slow or expensive; using a small/cheap embedding model but need quality close to a larger model; or want to improve top-1/3 precision without the full cost of reranking.

See [Relevance Feedback in Qdrant](relevance-feedback/SKILL.md)

## Results Too Similar

Use when: top results are redundant, near-duplicates, or lack diversity. Common in dense content domains (academic papers, product catalogs).

- Use MMR (v1.15+) as a query parameter with `diversity` to balance relevance and diversity [MMR](https://skills.qdrant.tech/md/documentation/search/search-relevance/?s=maximal-marginal-relevance-mmr)
- Start with `diversity=0.5`, lower for more precision, higher for more exploration
- MMR is slower than standard search. Only use when redundancy is an actual problem.

## Want to improve search results based on examples (positive and negative)

Use when: you can provide positive and negative example points to steer search closer to positive and further from negative.

- Recommendation API: positive/negative examples to recommend fitting vectors [Recommendation API](https://skills.qdrant.tech/md/documentation/search/explore/?s=recommendation-api)
  - Best score strategy: better for diverse examples, supports negative-only [Best score](https://skills.qdrant.tech/md/documentation/search/explore/?s=best-score-strategy)
- Discovery API: context pairs (positive/negative) constrain the search region, either around a target (discovery search) or without one (context search) [Discovery](https://skills.qdrant.tech/md/documentation/search/explore/?s=discovery-api)

## Have Business Logic Behind Results Relevance

Use when: results should be additionally ranked according to some business logic based on data, like recency or distance.

Check how to set up in [Score Boosting docs](https://skills.qdrant.tech/md/documentation/search/search-relevance/?s=score-boosting)

- A formula query returns an error when a payload field it reads is missing on a candidate point. Set `defaults` for every payload field that is optional in your data (for example `published_at` or `popularity`).

Choosing boost weights is the hard part, not writing the formula [How to boost products in e-commerce search](https://skills.qdrant.tech/md/documentation/ecommerce-search/formula-query-boosting/):
- Size every boost weight from the spread of candidate scores (rank 1 minus rank 100 on real queries), not as a raw number. The same raw weight that barely moves RRF-fused scores overrides similarity entirely on dense-only scores. Start at a small fraction of the spread and re-measure the spread after changing the embedding model, fusion method, or RRF `k` [Scale each weight](https://skills.qdrant.tech/md/documentation/ecommerce-search/formula-query-boosting/?s=scale-each-weight-to-your-score-spread)
- Judge a boost by relevance on labeled queries (for example nDCG@10 with and without it), not by the business metric it targets: a boost always raises its own metric, even when the signal is unrelated to relevance [Boost signals that predict relevance](https://skills.qdrant.tech/md/documentation/ecommerce-search/formula-query-boosting/?s=boost-signals-that-predict-relevance)
- Filter constraints where showing a violating item is a mistake (shipping, compliance, a range the user selected). Boost soft preferences (inferred price range, brand, in stock, recency). Put filters in the prefetches so the candidate pool already satisfies them [Filter or boost](https://skills.qdrant.tech/md/documentation/ecommerce-search/formula-query-boosting/?s=filter-hard-rules-and-boost-shopper-preferences)
- The same field can be a filter in one flow and a boost in another. Stock is a soft preference while browsing, but a hard requirement for same-day pickup [Filter by availability and location](https://skills.qdrant.tech/md/documentation/tutorials-search-engineering/ecommerce-search/?s=step-2-filter-products-by-availability-and-location)
- For distance, use both: a geo filter for the farthest the user can travel, and a decay boost to prefer closer results inside that radius. A radius filter alone gives closer results no advantage, and a boost alone can return unreachable ones. Pick the decay curve from how far users actually travel [Favor nearby offers](https://skills.qdrant.tech/md/documentation/tutorials-search-engineering/ecommerce-search/?s=step-4-favor-nearby-offers-with-distance-decay)
- Size the prefetch `limit` for the boost, not for the final `limit`: a point outside the pool can never be boosted into the results, and stronger or stacked boosts pull from deeper. Compare the boosted top-k against a much larger pool on real queries, pick the smallest pool that keeps the overlap within your latency budget, and re-check when weights change [How many to rerank](https://skills.qdrant.tech/md/documentation/tutorials-search-engineering/ecommerce-search/?s=step-5-how-many-products-should-you-rerank)
- Normalize long-tail signals such as review counts, and cap signals that can spike with `min`, so a few items do not dominate every query

When the user wants relevant results sorted strictly by a payload field (for example "cheapest matching products first"), keep the vector search with its filter in a prefetch and use `order_by` as the main query [Sort results by a payload field](https://skills.qdrant.tech/md/documentation/search/hybrid-queries/?s=sort-results-by-a-payload-field).
- `order_by` sorts only the prefetched candidates, so the prefetch `limit` decides which points can reach the top. Set it from how many relevant candidates should compete, not from the final `limit`.
- `order_by` needs a range-capable payload index (`integer` or `float`) on the field. A formula query that ranks by the field (for example `-price`) gives the same order and also works without an index.

## What NOT to Do

- Use hybrid search before verifying pure vector search quality (adds complexity, may mask model issues)
- Sort the final top-k client-side by a payload field: it reorders only those few results. Sort a larger prefetch pool server-side with `order_by` instead
- Raise a boost weight because the boosted business metric went up: check relevance on labeled queries first
- Fetch a larger prefetch pool to fix a boost that hurts relevance: at modest weights a boost only reorders near-tied candidates, so lower the weight instead
- Skip evaluation when adding relevance feedback: score the end-to-end pipeline to confirm it actually helps [Pipeline Output Quality](https://skills.qdrant.tech/md/documentation/search-evaluation/pipeline-output-quality/)
