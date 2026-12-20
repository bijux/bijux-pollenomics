---
title: Atlas transport compatibility
audience: maintainer
type: explanation
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2026-12-20
---

# Atlas transport compatibility

The atlas bootstrap describes physical assets; an index asset describes logical
lookup data. Their version numbers have different owners and are not
interchangeable. The asset validator and the browser both check the declared
combination before publishing a complete index.

| Bootstrap | Index payload | Logical data | Temporal contract |
| --- | --- | --- | --- |
| v1 or v2 | `atlas-static-indexes.v1` or `.v2` | legacy singleton indexes | non-negative BP |
| v1 or v2 | `atlas-static-indexes.v3`, shard v1 | bounded index shards | non-negative BP |
| v1 or v2 | `atlas-static-indexes.v5`, shard v3 | component-time index shards | non-negative BP; disjoint support remains distinct |
| v3 | `atlas-static-indexes.v4`, shard v2 | signed-calendar index shards | `calendar-bp1950-signed.v1` and `BP1950` |

A v3, v4 or v5 index can be a singleton or be carried in complete ordered
`atlas-static-index-part.v1` parts. Part assembly does not alter the logical
schema. The part declaration, reconstructed index schema, temporal identity,
source references and counts must agree; incomplete or mixed generations are
refused. Search-document transport is separately declared and cannot be inferred
from the bootstrap version.

Resource metadata has an independent version dimension. `atlas-source-resources.v1`
carries the native catalogue; v2 also declares ancillary populations. Both use
`atlas-source-resource-chunk.v1`. A resource declaration must agree with its
asset inventory and chunk schema. An absent resource domain is distinct from an
empty or malformed declared domain. Neither catalogue nor version conformance
admits a source for scientific use.

At revision `2702e15c`, the tracked Nordic, Europe-plus and world maps declare
bootstrap v2 and index v5. The two retained atlas source-view pages declare bootstrap v2 and
index v3. The retained native-view pages declare bootstrap v3/index v4, and a
retained sample-chronology page declares bootstrap v2/index v5. These
observations identify recorded formats; they do not claim that a new browser has
replayed the historical pages or that their sources are correct.

The index transport parity tests exercise independently assembled legacy,
signed and component packets through Python and the packaged JavaScript reader,
including incomplete and incompatible parts. Source-resource ownership tests
exercise both resource-domain generations through the publisher and packaged
reader. A standalone index decoder is not a bootstrap validator: callers must
validate the complete bootstrap before interpreting its indexes.
