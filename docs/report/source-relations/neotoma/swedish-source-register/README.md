# Frozen Swedish Neotoma source register

The first register retains the union of source-labelled and country-assigned Swedish records in the identified Neotoma snapshot, together with separately marked members of the captured Swedish query. It is a source inventory, not a list of independent physical cores, an LRA-ready cohort or a complete census. Country, owner and physical-group uncertainties remain explicit.

The retained 1 October 2026 query and relational snapshot produce 98 assigned Swedish sites, 101 units, 103 datasets and 5,764 samples, plus three unassigned query sites with 162 samples. The union has 101 sites and 5,926 samples. The query contains 99 sites: 96 overlap the assigned set, two are assigned-only and three are query-only. A query label does not resolve geography. The 24 December provider case captures have their own dates; empty responses do not establish deletion or explain the earlier query.

The retained geopolitical field is a list of native text labels; the register refuses other encodings rather than coercing them or discarding their structure. A missing label does not establish a non-Swedish source.

The current native source inventory reconciles 209 selected dataset owners locally. This check does not authenticate the original acquisition. The register records historical screen outcomes separately from current source-owner disposition: accepted ownership still requires LRA reassessment, while quarantined ownership refuses current admission. No physical group is inferred. Source permissions and rights for public redistribution remain unassessed.

## Private products and reproduction

The source query and provider-case captures are retained separately and are not redistributed here. The private products are `register.parquet`, `coverage-flow.svg`, `country-difference.csv`, `provider-case-review.json` and `coastal-leads.json`. Their producing commands write new mode-restricted files under the repository's ignored `artifacts/` directory and refuse replacement. Access to the retained inputs does not itself establish permission to redistribute them.

With the locked `source-register` extra installed, set `SWEDISH_QUERY_CAPTURE` to the separately retained query file and run from the repository root:

```sh
mkdir -p artifacts/swedish-source-register
uv run --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.swedish_register.capture \
  --repository . --query "$SWEDISH_QUERY_CAPTURE" \
  --screen-sha256 ffecf23d5f1eb9e7287b418b70a140daa1d30d8c9648672f32b37a47dbbf7b31 \
  --availability-sha256 189282f0e37b22b2e875ca8ea5b783a58ac148c38bbea05a1f86cae29427df16 \
  --output artifacts/swedish-source-register/register.parquet
```

For the retained source edition, the query SHA-256 is `f792b798c9c0eeca1954abbb6adc5e49571b6f0b686e3f439f288376294774b8` and the relational manifest SHA-256 is `6f6777a40b67bd0704eb1a982f19e6d451cad0d6e4a41dfebf5e3f28be33105b`. A local PyArrow 23.0.1 replay produced register SHA-256 `bd5a94a57196551f9b9cace8c865e2af25e85ec6f8ba97b4bd8b661c7cbfd296`, and a second replay was byte-identical. This hash identifies that serialization, not permission, accuracy or a national boundary.

With `REGISTER_SHA` set to the resulting Parquet SHA-256, run:

```sh
uv run --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.swedish_register.coverage \
  --repository . --input artifacts/swedish-source-register/register.parquet --input-sha256 "$REGISTER_SHA" --output artifacts/swedish-source-register/coverage-flow.svg
uv run --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.swedish_register.country_difference \
  --repository . --input artifacts/swedish-source-register/register.parquet --input-sha256 "$REGISTER_SHA" --output artifacts/swedish-source-register/country-difference.csv
uv run --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.swedish_register.coastal_leads \
  --repository . --register artifacts/swedish-source-register/register.parquet --register-sha256 "$REGISTER_SHA" --output artifacts/swedish-source-register/coastal-leads.json
```

The five-case provider review additionally requires the separately retained `case-sources.json` and its captured source files. With `PROVIDER_CASE_MANIFEST` and `PROVIDER_CASE_SHA` identifying those exact bytes:

```sh
uv run --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.swedish_register.provider_cases \
  --repository . --register artifacts/swedish-source-register/register.parquet --register-sha256 "$REGISTER_SHA" --manifest "$PROVIDER_CASE_MANIFEST" --manifest-sha256 "$PROVIDER_CASE_SHA" --output artifacts/swedish-source-register/provider-case-review.json
```

The coastal screen is a literal text search over the retained site and unit source payloads. Three site leads contain a matching term; their receptor type and source rights are unresolved. A coastal term, a local mention of the sea or a lake/mire source label does not establish a marine or estuarine reconstruction site. The bounded screen is not an independent archive search.

A separately signed source-search boundary is required before any completeness claim. Alternative archives, newly qualified source editions, physical-core grouping and affected-result refreshes require their own source and rights decisions; an identical replay is not a new source edition. The earlier private v1 Parquet format remains readable without adding v2 owner or physical-identity claims to it.

## Occurrence ownership and country disposition

The register producer checks a separately constructed roster of the identified relational site, collection-unit, dataset and sample rows before writing. Every input key has one disposition: the recorded Swedish country assignment, unresolved geography, or a recorded other-country assignment outside the Swedish frame. Register membership is separate: source-labelled or queried records can be retained when geography is unresolved. Duplicate input or output keys, substitutions and changed parent paths are refused. Country assignments are source/producer decisions, not independent verification of location.

The separate occurrence audit starts from a pinned dataset manifest and assesses current public source metadata, query membership and boundary-derived country use separately. A refused or unavailable dataset remains in the declared frame with unknown owner and sample support; it is not counted as having zero samples. If dataset editions for one native site have different country evidence or permissions, the shared site remains unassigned while the separate dataset decisions are retained. The resulting identity-only selection is **not scientifically screened** and is not an LRA input. The audit does not authenticate the original network acquisition, prove equivalence to another edition, establish a correct physical location or demonstrate national completeness. Its private-use decisions do not grant public redistribution.

To run the private audit, prepare a source configuration with absolute paths and exact pins for the source manifest, reviewed policy, query manifest and query response, boundary authority, and each public-capture receipt and response directory. The configuration schema is defined by `occurrence_ownership.source_transaction.capture_sources`. With `OCCURRENCE_CONFIG` and `OCCURRENCE_CONFIG_SHA` identifying those exact bytes, run:

```sh
uv run --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.audit \
  --repository . --configuration "$OCCURRENCE_CONFIG" \
  --configuration-sha256 "$OCCURRENCE_CONFIG_SHA" \
  --output artifacts/swedish-source-register/occurrence-audit
```

The command prints the manifest SHA-256. `occurrence_ownership.reader.read_audit` takes the private output directory and that separately retained digest, checks its peers and recomputes the occurrence dispositions and conditional alias summary. This establishes consistency with the retained projections; it does not authenticate arbitrary external source data. The Python publisher accepts verified reviewer decisions and their verifier. The command-line invocation supplies no such records, which must not be read as evidence that no other denial exists.

Physical-equivalence hypotheses remain separate from source occurrences. Controlled tests show that a declared resolved group with an equivalent second export retains two occurrence identities while counting one hypothesized owner; unresolved and contradictory links stay separate. This conditional invariant does not determine that any two real records belong to the same physical core.
