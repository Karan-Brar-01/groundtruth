# Network mining

The network layer produces descriptive relationship evidence for human review. It does not infer
intent, coordination, or legal wrongdoing. Every derived edge can be traced to the normalized
projects, bids, awards, and agencies that produced it.

## Graphs

Two sparse graphs serve different questions:

1. The organization–project evidence graph contains `BID_ON`, `AWARDED`, and `ISSUED` relations.
   It is used for degree, weighted degree, and PageRank. Multiple relation types between the same
   organization and project increase edge weight, while degree still counts the neighbor once.
2. The weighted co-bid graph connects resolved bidder organizations observed in the same tender.
   Edge weight is the count of distinct tenders containing that pair. Pairs are generated only
   within each tender, never across the global organization set.

Entity-resolution clusters define graph identity, but database rows retain the canonical source
organization UUID and the resolution-cluster UUID. Missing bidder sections produce no co-bid
edges; the pipeline never invents participants.

## Defensible features

- **Repeated co-bidding:** for an edge with `n` distinct same-tender appearances, the repeat count
  is `max(n - 1, 0)`. Organization values sum repeat counts on adjacent co-bid edges.
- **Weighted co-bid graph:** edge weight is the number of source tenders and evidence stores their
  stable project IDs.
- **Supplier–agency concentration:** a supplier's `agency_concentration` is its largest share of
  observed awards going to one agency. An agency's `supplier_concentration` is the Herfindahl index
  of its observed award counts by supplier.
- **Degree / weighted degree:** computed on the organization–project evidence graph. Degree is the
  unique neighbor count; weighted degree is the sum of observed relation-type weights.
- **PageRank:** weighted PageRank on the organization–project evidence graph with fixed,
  versioned convergence parameters. It describes structural prominence within a run and is not
  comparable across independently built graphs without calibration.
- **Community membership:** weighted greedy-modularity membership on the co-bid graph. Community
  IDs are deterministic hashes of sorted resolved member IDs.
- **Recurring bidder groups:** connected components formed only from co-bid edges appearing in at
  least two tenders. Each group retains members, qualifying edges, projects, and the threshold.

Betweenness is deliberately not computed. It is not needed for the current evidence questions and
would add a costly all-pairs-style operation. The database field remains null with provenance
recording that decision.

## Persistence

Migration `0004_network_mining.sql` adds internal, RLS-protected tables:

- `organization_project_edges`
- `organization_cobid_edges`
- `recurring_bidder_groups`
- `recurring_bidder_group_members`

Node metrics continue to use the canonical `graph_features` table. All outputs carry
`feature_version`, optional `pipeline_run_id`, computation time, and structured evidence. Browser
roles receive no direct grants on these tables; a later publication phase can expose a curated
read-only view after review.

## Offline command

```bash
pnpm analyze:network --demo --computed-at 2025-01-01T00:00:00Z
```

The credential-free demo writes database-ready bundles and `network_summary.json` to
`artifacts/demo/network-features-v1`. A normalized provider-neutral bundle may replace `--demo`.
The command does not load a database or calculate RGS.

The dashboard prototype uses a small, clearly synthetic subset of the same evidence pattern. It
supports selecting a project or organization and inspecting its one-hop evidence without running
analytics in a page request.
