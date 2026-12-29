# Scoped native cereal-window witnesses

The [declared request census](requests.json) covers three independently registered
Swedish profiles. It names Abborrtjärnen/19913 with EPD 1, Bussjösjön/53995 with
LANDCLIM, and Bökesjön/54001 with LANDCLIM. Each request identifies the physical
site, collection unit, dataset, chronology, literal taxon and two disjoint
calibrated BP windows. The original [Bökesjön witness](../native-cereal-window-witness/README.md)
retains its fixed roster, endpoints and checker.

The producer acquires matching count and chronology evidence through the
maintained private recent-age cereal-purpose guard. It reconciles registered
physical sample and analysis-unit IDs against the corresponding native source
and current publisher capture. The private result retains each native taxon
and source reporting state. Bussjösjön `Secale` (967) and `Secale cereale` (3926)
are separate queries. Hordeum-type and Triticum-type retain their literal
reported meanings.

The supported numerical domain is exact tenths of a calibrated year BP.
Endpoint membership is half-open. A negative point, uncertainty interval,
unavailable or ambiguous chronology, unsupported age convention or finer
precision receives an explicit source disposition. Positive admitted
occurrences, explicit zero and an unreported taxon remain distinguishable.
The chosen chronology is a named source model for this conditional exercise.

## Finite checkout and verification

The Lean evaluator requires unique source occurrences, the declared scope and
non-overlapping endpoint windows. The soundness proof connects its accepted
pair to two distinct admitted observations in their respective windows.
Completeness applies to eligible pairs inside the declared finite roster.
A checked no-pair result requires a nonempty admissible roster. The
empty positive roster has a separate branch. The Python consumer independently
reconstructs the candidate pair or absence branch from the authorized sample
census and requires the pinned executable to report that same branch.

The maintained tests use the compiled checker and cover exact endpoints,
alternate profiles and taxa, reidentified observations, duplicate occurrences,
empty versus nonempty unpaired rosters, and malformed requests. They also
demonstrate that an internally consistent forged occurrence can satisfy the
finite predicate while the authoritative Python source comparison rejects it.

Build `cereal-window-roster-checker` with the repository Lean toolchain. Supply
its independently recorded build digest and the retained source authority
directory. Run the release reader with the manifest digest returned by the
publisher.

```sh
route=bijux_pollenomics_dev.source_completion.neotoma.scoped_cereal_window.delivery
result=artifacts/scoped-cereal-window-witness
python -m "$route" --repository "$PWD" --authority "$SOURCE_AUTHORITY" \
  --checker "$CHECKER" --checker-sha256 "$CHECKER_SHA256" --output "$result"
python -m "$route" --repository "$PWD" --authority "$SOURCE_AUTHORITY" \
  --checker "$CHECKER" --checker-sha256 "$CHECKER_SHA256" --verify "$result" \
  --manifest-sha256 "$WITNESS_MANIFEST_SHA256"
```

The private package contains the authorized sample dispositions and the
identity of each finite request. The public plan contains only its declared
scope. See #2116 and #2117 for chronology selection and the broader time
inventory, #2118 for taxonomic review, #2142 for national execution planning,
and #1584 for runtime branch contracts.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The bounded three-profile request census classifies literal native pollen pairs, no-pair cases and withheld requests on its declared source windows.

**Unsupported claim.** National coverage, ecological absence, a scientific chronology selection, or harmonized cereal and crop taxonomy.

**Actual verification performed.** The private producer acquired matched count and chronology evidence, then checked its native occurrence roster through the compiled Lean evaluator. The reopened consumer repeats these source decisions.

**Remaining input or review.** Independently supported age uncertainties and taxonomic review are needed for broader inference. Resolver: qualified chronology and taxonomic reviewers. Reopen when: the additional sources have documented bounds and source-qualified taxon decisions for their proposed use.

**Cause category.** data|assumption|qualified review

**Consequence.** Keep each result within its declared profile, source chronology, literal taxon and exact point windows.

**Precise next acceptance route.** Extend the independent request census only after authenticating the relevant native measurements and intended chronology and count use.

**Negative or refused result.** A valid nonempty roster without a pair, an empty positive roster, unsupported source dates and malformed inputs have separate dispositions.

**Matched denominator.** Seven declared requests across three registered source profiles. Sample rows and unique profiles are separately counted because multiple requests can examine the same profile.

Retained evidence: [declared request census](requests.json) and [fixed pilot roster](../native-cereal-window-witness/roster.json).
<!-- scientific-verification-and-limits:end -->
