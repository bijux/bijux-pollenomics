# Governed SEAD relational capture replay

The retained source capture reconciles **61 tables and 522,270 source rows** to
522,270 distinct primary keys, with no duplicated primary keys. All 61 table
receipts are complete; eight tables are genuinely empty. The [table export](tables.csv)
retains each table's key field, row/key counts, minimum and maximum key, range
count, payload digest,
receipt digest and receipt status. Empty-table key endpoints remain empty.

The replay binds the normalized source-key ledger to independently admitted raw
acquisition bytes, receipt identities, relational admission and the country
boundary authority. It verifies every UUID/country binding through the existing
ledger derivation and checks the exact normalized file set and part identities.
It does not reacquire a changing provider snapshot or replace missing values.

The [summary](summary.json) retains the source run, build, scope, raw admission,
normalized manifest, source-key set and UUID-binding identities. The reviewed
bounding-box population is 2,195 sites: 2,069 assigned (SE 1,925; DK 59; NO 45;
FI 40), 103 requiring review and 23 unassigned. Review and unassigned sites remain
outside the assigned country population.

The [country discovery and retrieval ledger](../sead-country-retrieval/README.md)
checks each of those 2,195 identities against its boundary decision, the
retrieved source site row and the normalized site consumer. Its country counts
are governed boundary assignments because the source supplied no country field.

Independent acquisition admission requires both a complete manifest and a
successful recomputation of every declared join. A truthful failed join ledger
is refused even if the manifest claims no failures. Null references remain
permitted only where the declared relation makes them optional; admission still
describes the supplied capture rather than authenticating the external source.

## Scientific boundary

The raw acquisition's release and downstream statuses are preserved exactly.
Those downstream statuses describe the acquisition-time admission, before later
normalized chronology and observation materialization. They are not assertions
that the current normalized products are missing. Complete capture does not
approve cross-source taxon/parameter mappings, lake events, propagation or
independent measured vegetation accuracy. The replay does not convert refused
scientific admission into a passing scientific result.

The [pollen-named dataset screen](pollen-named-dataset-screen/README.md) exports
sample-level source observations and records why the captured rows cannot form
an admitted pollen time series or LRA input.

The [numerical analysis value review](analysis-numerical-values/README.md)
traces 60 typed source values through their parent analysis rows and normalized
components. It preserves source precision differences and keeps all rows
outside scientific event admission.

The [integer analysis value review](analysis-integer-values/README.md)
reconciles all 24,701 typed integer components with their parent observations,
source classes and chronology links while preserving qualified display text
and event refusal.

The [boolean component lineage account](analysis-boolean-values/README.md)
checks all 11,603 typed flags against their exact parent values and staged
components. Its 17 display/class groups keep true, false and source-null
states distinct without treating a flag as an admitted ecological or dated
event. This account has its own single-file producer and source-bound checks;
the six-family replay below retains its original scope.

The [categorical component lineage account](analysis-categorical-values/README.md)
reconciles 4,800 linked items, nullable component fields and parent display
strings. It preserves 2,821 display/item differences and keeps analysis
components distinct from specimens, libraries, sequencing assays and dated events.

The [complete analysis-value component census](analysis-value-components/README.md)
accounts for all 68,705 parent values, including 27,541 without a typed
component. It preserves native class/type/unit links and explicit unit gaps;
the population of this source table is governed Swedish sites, distinct from
the four-country site and chronology populations.

The [analysis-value method and type account](analysis-value-methods/README.md)
projects the 27,541 parents without typed component rows into 28 source-declared
class, type, method and unit groups. Its 27,451 Dendrochronology and 90 Ancient
DNA links are value-class metadata; they do not admit assays, dated events or
pollen observations.

The [country chronology account](chronology-country-accounting/README.md)
joins all 25,109 reviewed claims to the 2,069 assigned site decisions. It
separates source-row counts, distinct sites and chronology-display eligibility
for each country; every claim remains refused for ecological propagation.

The [country retrieval and evidence account](country-coverage/README.md)
reconciles those site decisions with source retrieval and 177,763 refused
observation dispositions. It keeps 103 review and 23 unassigned sites outside
the country totals, and records zero eligible ecological events.

The [country source-unit account](source-unit-accounting/README.md) follows
the same assigned sites through sample groups, physical samples, analysis
entities, distinct linked datasets and analysis values. Its source-unit counts
are separate from claim rows and ecological events.

## Handoff accounting

The read-only [handoff verifier](https://github.com/bijux/bijux-pollenomics/blob/6956a977bf391b9b1de1706f4f4c0bd75e222ba2/docs/report/source-relations/sead/verify_handoff_accounting.py) binds the raw
admission and manifest to the normalized materialization, source-key summary,
86-edge public custody, age review, four-country chronology and observation
accounts, and built map audit. It checks the owned input digests and shared
denominators without copying their row-level evidence into another report. Run:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python \
  docs/report/source-relations/sead/verify_handoff_accounting.py \
  --repository .
```

A passing result means **local accounting verified** for the pinned source run.
The acquisition release remains refused, all 177,763 observation dispositions
remain refused, and no ecological event or propagation edge is admitted. This
check does not supply qualified classification or chronology authority, a new
source-owner receipt, hosted release evidence, or the handoff's command and
integration history. The admitted capture still records
`excluded_country_coordinates_lack_preserved_preflight_payload` for the 126
excluded country decisions. Its acquisition-time downstream reasons precede
the later normalized claim and refusal materialization checked here.

## Report ownership

We replayed the six source-owned report families linked above: the pollen-named
dataset screen, numerical values, integer values, country chronology, country
coverage and country source units. Their producers reproduced all **11 governed
JSON/CSV files byte for byte** from the admitted source and normalized inputs.
All 15 local links in the six explanatory pages resolved. The
[owner verifier](https://github.com/bijux/bijux-pollenomics/blob/6956a977bf391b9b1de1706f4f4c0bd75e222ba2/docs/report/source-relations/sead/verify_report_owners.py) binds each producer to its exact output
names and refuses an extra, missing or differing generated file. Run it from the
repository root with a new destination:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python \
  docs/report/source-relations/sead/verify_report_owners.py \
  --repository . --output-root artifacts/jobs/sead-report-owner-replay
```

This covers these six source-owned families. The full mixed-owner `docs/report/`
tree has other producers and requires its own assembled no-difference check.

## Reproduce

From an installed development environment at the repository root, use a new,
unoccupied destination:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python \
  -m bijux_pollenomics_dev.source_completion.sead_relations \
  --data-root "$PWD/data" \
  --output "$PWD/artifacts/sead-relations-replay"
```

The producer uses the existing independent source-key/acquisition validators and
pinned identities, not the summary as an input. It refuses an existing destination,
a changed admission, inconsistent row/table denominators or a source-key ledger
that cannot be rederived from admitted acquisition bytes. A source refresh needs
its own governed admission and identities; it cannot silently reuse this replay.


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Source-native/context/propagation evidence: source units and eligibility/refusal populations do not become pollen observations or ecological events.

**Supported claim.** The 61-table SEAD summary records complete source receipts and 522,270 distinct captured primary keys for its pinned scope.

**Unsupported claim.** Source capture completeness does not grant taxonomy, chronology, event, propagation, rights or independent vegetation admission.

**Actual verification performed.** Read the retained summary/table export and later typed-value/chronology accounts; acquisition-time downstream statuses are historical, not current missing-product claims; no 61-table replay.

**Remaining input or review.** Qualified classification/chronology/use decisions and 126 excluded-coordinate authority remain unresolved.

**Cause category.** Mechanical capture and acquisition-time admission statuses differ from later source materialization.

**Consequence.** A passing local accounting check cannot overturn refused release or 177,763 event dispositions.

**Precise next acceptance route.** Resolve source-specific scientific/refusal reasons and verify a changed source in its own capture before revising scientific admission.

**Negative or refused result.** Acquisition release refused; 8 tables genuinely empty; 126 excluded sites and all event refusals preserved.

**Matched denominator.** 61 tables/522,270 rows and distinct keys/0 duplicate keys; 2,195 discovered sites, 2,069 assigned; 177,763 refused observation dispositions remain a separate population.

- [Retained qualification evidence: docs/report/source-relations/sead/summary.json](summary.json) (SHA-256 `f9ce173a33dc76c39b56a8d79a61054c7b3c718d5e4d00557e0575589d72173b`).

- [Retained qualification evidence: docs/report/source-relations/sead/tables.csv](tables.csv) (SHA-256 `89ee2b92ff3f1a29207e9b5a907b346b554df6439972eb47aecdc991e8437c8d`).

- [Retained qualification evidence: docs/report/source-relations/sead/analysis-value-components/report.json](analysis-value-components/report.json) (SHA-256 `b7c62ea8f3552f0e50e5d55aa0091a8485eafb5ad0c012641e8f1b53f92b784f`).

- [Canonical scientific account: reports/science/source-cohorts.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/source-cohorts.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->

## Partial-period site comparison

`compare_partial_period_sites` compares the retained site layer, a refresh of
its legacy cache, and a reconciliation-derived site envelope through the
existing SEAD normalizer and map temporal admission. It returns the three
labels, popup rows and admission states without writing or publishing a map.
A reconciled envelope must have either both endpoints or neither; a partial
envelope is refused. The retained and refreshed views may still show an older
point. A complete reconciled interval remains eligible for normal admission.

The caller must validate the input acquisition, cache, reconciliation, boundary
authority and rights before interpreting the result. The comparison checks site
identities and the three stated envelopes, but does not authenticate its inputs,
prove the provider's interpretation of a null, or authorize redistribution. Its
reconciled view substitutes the site envelope in a copy of the refreshed cache;
it is not a regenerated historical evidence product.

When source calendar bounds name the younger endpoint as older than the older
endpoint, the site projection now retains both literal bounds with status
`calendar_order_conflict` and withholds a closed interval. The comparison uses
the source values before integer rounding; an encoded label does not override
the conflict. This is a check of the named field roles, not a determination of
which source value is correct or of the provider's intended meaning.

In the retained source tables, relative age 533 and relative date 45892 link
to Egtved (site 5461). An in-memory replay that joins the pinned native bounds
to that cached row preserves the claim identity and changes the contextual
site envelope from 2500–3320 BP to 3320 BP. The old cache lacks those bound
fields and is not itself rewritten or authenticated by this replay; publishing
or regenerating historical products requires separate source and rights review.
