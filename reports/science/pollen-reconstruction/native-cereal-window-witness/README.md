# Native cereal observations across two point-age windows

The [finite source roster](roster.json) describes one Bökesjön profile in the
retained Neotoma source: site 28872, collection unit 39241, pollen dataset
54001 and LANDCLIM chronology 38422. Its deliberately narrow taxon policy
admits only the native pollen occurrence named *Secale cereale*, taxon 3926,
reported in NISP. An occurrence is identified by the source, dataset, physical
sample and native taxon; an alias is not a new physical occurrence.

All 52 native samples in this profile are represented. Fifteen have a positive
reported occurrence under this policy; 37 have no reported cell and remain
unreported rather than zero. The selected younger witness is sample 552391,
with 11 reported grains and point age 10 BP. The older witness is sample
552394, with eight reported grains and point age 110.8 BP. The declared
half-open point-age windows are `[0,100)` and `[100,350)` calibrated years BP.
The source does not report age bounds for these samples. Point membership is
a conditional classification, not proof that an uncertain date lies wholly
within either window.

The `CerealWindowWitness` Lean checker accepts the selected pair only when the
supplied positive roster has unique native samples, the declared common
source/profile/chronology/taxon identities, positive counts, and distinct
sample occurrences in the two fixed windows. The soundness theorem decodes an
accepted pair into admitted positive observations. Completeness applies only
to pairs within the supplied finite roster satisfying its declared admission
conditions. The Python bridge separately reconstructs the full 52-sample
roster from the pinned source and refuses a changed request before calling the
checker. Lean does not prove that source decoding, the selected executable,
taxonomy, chronology or the underlying measurements are correct.
In particular, the formal predicate cannot recognize a forged but internally
consistent new sample ID; the source-bound bridge rejects that changed roster.
The bridge independently checks point-window membership, verifies a caller-pinned
checker digest before and after execution, and requires a changed-boundary
request to be refused. A caller-supplied digest and behavioral challenge do not
authenticate a malicious executable or its runtime. The repository formal gate
separately validates its build receipt and loader environment.
The finite existence theorem characterizes pairs in the supplied roster, and
the checker reports `no-pair-in-roster` without interpreting ecological absence.
The Lean 4.28 axiom audits report `propext` for the pair theorems and
`propext` plus `Quot.sound` for the finite existence equivalence.

Controls exercise a changed chronology, an alias with a different sample ID
but the same native occurrence, an unmapped taxon or policy, a point moved to
the exclusive upper boundary, and an accepted source pair. An absent source
cell or absent witness does not establish ecological absence. This is not a
complete Swedish pollen inventory, a full cereal/rye parameter mapping, or a
reconstruction of vegetation.

The public source is attributed to the Neotoma Paleoecology Database, the
European Pollen Database and Marie-José Gaillard-Lemdahl; the selected
LANDCLIM chronology is attributed to Anna-Kari Trondman. The [source packet](../../../../data/neotoma/raw/bokesjon-core-sources/README.md)
records the public pollen metadata's [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
declaration and additional notices. No private workbook is used.

To regenerate a new copy using the pinned Lean 4.28 checker built by the formal
gate, set `CHECKER` to that executable and `CHECKER_SHA256` to its independently
verified build digest, then run from the repository root:

```sh
python -m bijux_pollenomics_dev.source_completion.neotoma.cereal_window_witness \
  --repository "$PWD" --checker "$CHECKER" --checker-sha256 "$CHECKER_SHA256" \
  --output "$PWD/artifacts/native-cereal-window-witness/roster.json"
BIJUX_LRA_CEREAL_WINDOW_WITNESS_CHECKER="$CHECKER" \
  python -m pytest -c configs/pytest.ini -q \
  packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_cereal_window_witness.py
```

The proof source, checker source and bridge identities appear in the roster.
Their hashes and the retained source hash identify supplied bytes; they do not
authenticate provider truth or establish an independent vegetation result.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The source-bound finite roster contains the two stated positive native pollen occurrences in the declared point-age windows.

**Unsupported claim.** This does not establish bounded ages, ecological absence, national coverage, an admitted regional taxon profile or vegetation accuracy.

**Actual verification performed.** The pinned source was reconstructed, the Lean checker accepted the selected pair, and source-identity, chronology, alias, taxon and boundary refusals were exercised.

**Remaining input or review.** Age bounds and a wider scientifically admitted taxon policy are unavailable. Resolver: qualified chronology and taxonomic reviewers. Reopen when: source-bound uncertainty and policy decisions are available.

**Cause category.** data|assumption|qualified review

**Consequence.** Interpret the pair only as conditional native point-age pollen evidence.

**Precise next acceptance route.** Qualify sample ages and taxon concepts against the relevant reconstruction protocol.

**Negative or refused result.** Unreported occurrences remain distinct from reported zero; changed identities and window-boundary controls are refused.

**Matched denominator.** The retained source profile contains 52 samples, 15 reported-positive native occurrences and 37 unreported cells under this one-taxon policy.

Retained evidence: [source roster and request](roster.json).
<!-- scientific-verification-and-limits:end -->
