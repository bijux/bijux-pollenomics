POLLENOMICS_VERIFICATION_PYTHON := $(abspath $(ROOT_CHECK_VENV))/bin/python
POLLENOMICS_VERIFICATION_PYTEST := $(abspath $(ROOT_CHECK_VENV))/bin/pytest
POLLENOMICS_SOURCE_ROOT := packages/bijux-pollenomics/src/bijux_pollenomics
POLLENOMICS_TEST_ROOT := packages/bijux-pollenomics/tests
POLLENOMICS_GATE_ARTIFACTS := artifacts/release-verification/gates
POLLENOMICS_SEAD_GOVERNED_RUN := sead-full-evidence-39bfff6a-ce80714e
POLLENOMICS_CLASSIFICATION_EVIDENCE := artifacts/release-verification/classification/neotoma-audit-112827bb
POLLENOMICS_PROPAGATION_EVIDENCE := artifacts/release-verification/propagation/neotoma-audit-2072b072
POLLENOMICS_RELEASE_CANDIDATE_ID ?= $(shell git rev-parse HEAD 2>/dev/null)
POLLENOMICS_RELEASE_EVIDENCE_DIRECTORY ?= artifacts/release-verification/release-evidence/$(POLLENOMICS_RELEASE_CANDIDATE_ID)
POLLENOMICS_RELEASE_EVIDENCE_REQUEST ?= $(POLLENOMICS_RELEASE_EVIDENCE_DIRECTORY)/request.json
POLLENOMICS_RELEASE_EVIDENCE_OUTPUT ?= $(POLLENOMICS_RELEASE_EVIDENCE_DIRECTORY)/manifest.json
POLLENOMICS_GATE_TIMEOUT_SECONDS ?= 540
POLLENOMICS_DOC_COUNT_REDUCER_TIMEOUT_SECONDS := 120
POLLENOMICS_REBUILD_POLICY := $(CURDIR)/configs/ci/reproducible-report-build.json
POLLENOMICS_REBUILD_PLAN ?= $(CURDIR)/artifacts/execution-control/report-rebuild-plan/plan.json
POLLENOMICS_DOC_COUNT_SHARD_COUNT := 2
POLLENOMICS_DOC_COUNT_PLAN := artifacts/execution-control/doc-count-plan/collection-plan.json
POLLENOMICS_DOC_COUNT_SHARD_ROOT := artifacts/execution-control/doc-count-shards
POLLENOMICS_NODE_DIRECTORY := $(patsubst %/,%,$(dir $(shell command -v node 2>/dev/null)))
POLLENOMICS_GATE_PATH := $(abspath $(ROOT_CHECK_VENV))/bin$(if $(POLLENOMICS_NODE_DIRECTORY),:$(POLLENOMICS_NODE_DIRECTORY)):/usr/bin:/bin
POLLENOMICS_GATE_PYTHONPATH := $(CURDIR)/packages/bijux-pollenomics/src:$(CURDIR)/packages/bijux-pollenomics-dev/src:$(CURDIR)/packages/bijux-pollenomics-lra/src:$(CURDIR)/packages/pollenomics/src
POLLENOMICS_GATE_TRUST_INPUTS := Makefile makes/pollenomics-verification.mk pyproject.toml packages/bijux-pollenomics/pyproject.toml uv.lock
POLLENOMICS_PYTHON_SOURCES = $(shell find $(1) -type f -name '*.py' -print | LC_ALL=C sort)

POLLENOMICS_SCIENCE_TESTS := \
	$(POLLENOMICS_TEST_ROOT)/unit/core/test_temporal_semantics.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/sead/evidence/test_chronology.py \
	$(POLLENOMICS_TEST_ROOT)/unit/analysis/classification/test_ecological_classification.py \
	$(POLLENOMICS_TEST_ROOT)/unit/evidence/test_classification_audit_outputs.py \
	$(POLLENOMICS_TEST_ROOT)/unit/analysis/classification/test_classification_events \
	$(POLLENOMICS_TEST_ROOT)/unit/analysis/classification/test_harmonization.py \
	$(POLLENOMICS_TEST_ROOT)/unit/core/test_temporal_overlap_consumers.py \
	$(POLLENOMICS_TEST_ROOT)/unit/analysis/fieldwork/evidence_richness \
	$(POLLENOMICS_TEST_ROOT)/unit/analysis/propagation/test_propagation_evidence_domains.py \
	$(POLLENOMICS_TEST_ROOT)/unit/evidence/test_scientific_review.py \
	$(POLLENOMICS_TEST_ROOT)/unit/evidence/scientific_review \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/catalog/spatiotemporal/test_posture.py \
	$(POLLENOMICS_TEST_ROOT)/unit/analysis/propagation/network
POLLENOMICS_SCIENCE_INPUTS := \
	$(POLLENOMICS_GATE_TRUST_INPUTS) \
	configs/pytest.ini \
	data/neotoma/raw \
	data/sead/raw \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/core) \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/evidence) \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/analysis) \
	$(POLLENOMICS_SCIENCE_TESTS)

POLLENOMICS_DATA_TESTS := \
	$(POLLENOMICS_TEST_ROOT)/unit/adna/workflow/adna_normalization \
	$(POLLENOMICS_TEST_ROOT)/unit/adna/governance/audit_catalogs \
	$(POLLENOMICS_TEST_ROOT)/unit/adna/species/tracked_data \
	$(POLLENOMICS_TEST_ROOT)/unit/adna/projects/evidence/test_localities.py \
	$(POLLENOMICS_TEST_ROOT)/unit/adna/workflow/test_adna_runtime.py \
	$(POLLENOMICS_TEST_ROOT)/unit/adna/projects/sample_master \
	$(POLLENOMICS_TEST_ROOT)/unit/adna/projects/registry \
	$(POLLENOMICS_TEST_ROOT)/unit/adna/sources/library \
	$(POLLENOMICS_TEST_ROOT)/unit/adna/sources/test_adna_source_recovery.py \
	$(POLLENOMICS_TEST_ROOT)/unit/adna/domain/test_adna_temporal_query.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/sead/acquisition/full \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/sead/acquisition/test_admission \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/sead/evidence/test_claims.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/sead/evidence/test_observations \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/sead/acquisition/scoped/test_materialization.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/sead/acquisition/scoped/test_refusal_boundaries.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/neotoma \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/landclim \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/raa/test_raa_data.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/raa/test_raa_authority.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/svar/test_svar_data.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/boundaries/test_boundaries.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/sources/boundaries/test_boundary_country_review.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/contracts/test_data_contract_surfaces.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/workflow/planning/test_layout.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/catalog/test_source_identity.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/contracts/test_source_family_contracts \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/contracts/test_source_layout_contract.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/catalog/test_source_provenance.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/catalog/test_source_traceability.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/catalog/test_source_validation.py
POLLENOMICS_DATA_INPUTS := \
	$(POLLENOMICS_GATE_TRUST_INPUTS) \
	configs/pytest.ini \
	data/source_family_contracts.json \
	data/source_spatiotemporal_posture_registry.json \
	data/adna/final \
	data/adna/governance \
	$(wildcard data/adna/species/*/manifests) \
	$(wildcard data/adna/species/*/normalized) \
	$(wildcard data/adna/species/*/reports) \
	$(wildcard data/adna/species/*/review) \
	data/neotoma \
	data/sead \
	data/landclim \
	data/raa \
	data/svar \
	data/boundaries \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/collection) \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/adna) \
	$(POLLENOMICS_DATA_TESTS)

POLLENOMICS_MAP_TESTS := \
	$(POLLENOMICS_TEST_ROOT)/unit/reporting \
	$(POLLENOMICS_TEST_ROOT)/unit/evidence/surfaces \
	$(POLLENOMICS_TEST_ROOT)/unit/analysis/propagation/test_propagation_outputs \
	$(POLLENOMICS_TEST_ROOT)/unit/governance/test_public_artifact_language.py
POLLENOMICS_MAP_INPUTS := \
	$(POLLENOMICS_GATE_TRUST_INPUTS) \
	configs/pytest.ini \
	docs/report \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/reporting) \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/evidence) \
	$(POLLENOMICS_MAP_TESTS)

POLLENOMICS_PROVENANCE_TESTS := \
	$(POLLENOMICS_TEST_ROOT)/unit/provenance/test_release_evidence \
	$(POLLENOMICS_TEST_ROOT)/unit/provenance/release_evidence_writer \
	$(POLLENOMICS_TEST_ROOT)/unit/provenance/gates \
	$(POLLENOMICS_TEST_ROOT)/unit/provenance/recorded_gates \
	$(POLLENOMICS_TEST_ROOT)/unit/provenance/test_pollenomics_gate_runner.py
POLLENOMICS_PROVENANCE_INPUTS := \
	$(POLLENOMICS_GATE_TRUST_INPUTS) \
	configs/pytest.ini \
	configs/release_evidence_policy.json \
	configs/scientific-contracts \
	data/neotoma/relational \
	$(POLLENOMICS_CLASSIFICATION_EVIDENCE) \
	$(POLLENOMICS_PROPAGATION_EVIDENCE) \
	packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/scientific_evidence.py \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/analysis/propagation) \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/core) \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/evidence/classification) \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/evidence/sources/neotoma) \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/provenance) \
	$(POLLENOMICS_PROVENANCE_TESTS)

POLLENOMICS_DOC_COUNT_TESTS := \
	$(POLLENOMICS_TEST_ROOT)/unit/governance/country_coverage \
	$(POLLENOMICS_TEST_ROOT)/unit/governance/test_data_reference_docs.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/catalog/spatiotemporal/test_posture.py \
	$(POLLENOMICS_TEST_ROOT)/unit/collection/workflow/materialization/test_repository_snapshot.py \
	$(POLLENOMICS_TEST_ROOT)/unit/governance/repository_truth/assessments \
	$(POLLENOMICS_TEST_ROOT)/regression/test_docs_breadth.py
POLLENOMICS_DOC_COUNT_INPUTS := \
	$(POLLENOMICS_GATE_TRUST_INPUTS) \
	.github/workflows/scientific-verification.yml \
	artifacts/execution-control/doc-count-plan \
	artifacts/execution-control/doc-count-shards \
	configs/pytest.ini \
	data/collection_summary.json \
	data/country_dimension_coverage.json \
	data/boundaries/raw/source_manifest.json \
	data/boundaries/normalized/nordic_country_boundaries.geojson \
	data/landclim/normalized/nordic_pollen_site_sequences.geojson \
	data/neotoma/relational/reconciliation.json \
	data/sead/normalized/acquisitions/$(POLLENOMICS_SEAD_GOVERNED_RUN)/evidence_materialization_manifest.json \
	data/sead/normalized/nordic_environmental_sites.geojson \
	data/sead/raw/acquisitions/$(POLLENOMICS_SEAD_GOVERNED_RUN)/admission.json \
	data/sead/raw/acquisitions/$(POLLENOMICS_SEAD_GOVERNED_RUN)/country-decisions.json \
	data/sead/raw/acquisitions/$(POLLENOMICS_SEAD_GOVERNED_RUN)/payloads/tbl_sites.json \
	docs/report/regions/nordic/nordic_pollen_site_sequences.geojson \
	docs/report/regions/nordic/nordic_pollen_sites.geojson \
	docs/report/countries/sweden/sweden_aadr_v66_summary.json \
	docs/report/countries/denmark/denmark_aadr_v66_summary.json \
	docs/report/countries/norway/norway_aadr_v66_summary.json \
	docs/report/countries/finland/finland_aadr_v66_summary.json \
	docs/report/animal_country_species_coverage.json \
	data/evidence_artifact_contracts.json \
	data/source_fact_ownership_registry.json \
	data/source_family_contracts.json \
	data/source_family_evidence_stage_matrix.json \
	data/source_spatiotemporal_posture_registry.json \
	data/empd2/review/country_coverage_evidence.json \
	data/nfi/review/country_coverage_evidence.json \
	docs/public/pollenomics-data \
	packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/test_shards \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/governance) \
	$(call POLLENOMICS_PYTHON_SOURCES,$(POLLENOMICS_SOURCE_ROOT)/reporting/review) \
	$(POLLENOMICS_DOC_COUNT_TESTS)

define prepare_pollenomics_temporary_directory
	@PYTHONPATH="$(POLLENOMICS_GATE_PYTHONPATH)" \
	PYTHONDONTWRITEBYTECODE=1 \
	"$(POLLENOMICS_VERIFICATION_PYTHON)" -m bijux_pollenomics.provenance.gates.temporary \
		--repository-root "$(CURDIR)" \
		--directory "$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/$(1)/tmp" \
		$(if $(2),--directory "$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/$(1)/pytest")
endef

define run_pollenomics_pytest_gate
	@PYTHONPATH="$(POLLENOMICS_GATE_PYTHONPATH)" \
	PYTHONPYCACHEPREFIX="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/runner-pycache/$(1)" \
	"$(POLLENOMICS_VERIFICATION_PYTHON)" -m bijux_pollenomics.provenance.gate_runner \
		--repository-root "$(CURDIR)" \
		--gate-id "$(1)" \
		--artifacts-directory "$(POLLENOMICS_GATE_ARTIFACTS)" \
		--junit-path "$(POLLENOMICS_GATE_ARTIFACTS)/$(1).junit.xml" \
		--timeout-seconds "$(POLLENOMICS_GATE_TIMEOUT_SECONDS)" \
		$(foreach input,$(3),--input "$(input)") \
		--environment "PATH=$(POLLENOMICS_GATE_PATH)" \
		--environment "PYTHONPATH=$(POLLENOMICS_GATE_PYTHONPATH)" \
		--environment "PYTHONPYCACHEPREFIX=$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/pycache/$(1)" \
		--environment "PYTHONDONTWRITEBYTECODE=1" \
		--environment "PYTHONIOENCODING=utf-8" \
		--environment "HYPOTHESIS_DATABASE_DIRECTORY=$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/hypothesis/$(1)" \
		--environment "LANG=C" \
		--environment "LC_ALL=C" \
		--environment "TMPDIR=$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/$(1)/tmp" \
		-- \
		"$(POLLENOMICS_VERIFICATION_PYTEST)" \
		--rootdir "$(CURDIR)" \
		-c "$(CURDIR)/configs/pytest.ini" \
		-q \
		-o "cache_dir=$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/pytest-cache/$(1)" \
		--junitxml="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/$(1).junit.xml" \
		--basetemp "$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/$(1)/pytest" \
		$(2)
endef

.PHONY: materialize-scientific-evidence verify-science verify-data verify-map verify-provenance verify-doc-counts collect-doc-count-universe verify-doc-count-shard attest-doc-count-shards verify-rebuild plan-report-rebuild build-report-rebuild-partition build-report-rebuild-owner assemble-report-rebuild verify-partitioned-report-rebuild verify-sead-evidence-fixed-point refresh-release-gates release-evidence-request release-evidence verify-release-candidate

materialize-scientific-evidence: root-check-env ## Recreate policy-owned classification and propagation evidence
	$(call prepare_pollenomics_temporary_directory,scientific-evidence)
	@TMPDIR="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/scientific-evidence/tmp" \
	PYTHONPATH="$(POLLENOMICS_GATE_PYTHONPATH)" \
	PYTHONDONTWRITEBYTECODE=1 \
	"$(POLLENOMICS_VERIFICATION_PYTHON)" -m bijux_pollenomics_dev.ci.scientific_evidence \
		--repository-root "$(CURDIR)"

verify-rebuild: root-check-env ## Prove tracked reports rebuild deterministically
	@mkdir -p "$(CURDIR)/artifacts/execution-control"; \
	evidence_parent="$$(mktemp -d "$(CURDIR)/artifacts/execution-control/reproducible-report-build.XXXXXX")"; \
	$(DEV_RUN) -m bijux_pollenomics_dev.ci.rebuild_reports \
		--repo-root "$(CURDIR)" \
		--policy "$(CURDIR)/configs/ci/reproducible-report-build.json" \
		--evidence-root "$$evidence_parent/evidence"

plan-report-rebuild: root-check-env ## Bind the report partition plan to repository inputs
	@test -n "$(POLLENOMICS_REBUILD_PLAN)"
	@$(DEV_RUN) -m bijux_pollenomics_dev.ci.report_rebuild.scheduling \
		--repository "$(CURDIR)" \
		--output "$(dir $(POLLENOMICS_REBUILD_PLAN))owner-schedule.json" \
		$(if $(REBUILD_SOURCE_ROOT),--source-root "$(REBUILD_SOURCE_ROOT)") \
		--check-only
	@$(DEV_RUN) -m bijux_pollenomics_dev.ci.report_rebuild plan \
		--repo-root "$(CURDIR)" \
		--policy "$(POLLENOMICS_REBUILD_POLICY)" \
		--output "$(POLLENOMICS_REBUILD_PLAN)" \
		$(if $(GITHUB_OUTPUT),--github-output "$(GITHUB_OUTPUT)")
	@$(DEV_RUN) -m bijux_pollenomics_dev.ci.report_rebuild.scheduling \
		--repository "$(CURDIR)" \
		--output "$(dir $(POLLENOMICS_REBUILD_PLAN))owner-schedule.json" \
		$(if $(REBUILD_SOURCE_ROOT),--source-root "$(REBUILD_SOURCE_ROOT)") \
		$(if $(GITHUB_OUTPUT),--github-output "$(GITHUB_OUTPUT)")

build-report-rebuild-partition: root-check-env ## Materialize one evidence-bound report partition
	@test -n "$(REBUILD_LANE)" && test -n "$(REBUILD_PARTITION_ID)" && test -n "$(REBUILD_EVIDENCE_ROOT)"
	@$(DEV_RUN) -m bijux_pollenomics_dev.ci.report_rebuild build \
		--repo-root "$(CURDIR)" \
		--policy "$(POLLENOMICS_REBUILD_POLICY)" \
		--plan "$(POLLENOMICS_REBUILD_PLAN)" \
		--lane "$(REBUILD_LANE)" \
		--partition-id "$(REBUILD_PARTITION_ID)" \
		--evidence-root "$(REBUILD_EVIDENCE_ROOT)" \
		$(if $(REBUILD_SCOPE_ARTIFACTS_ROOT),--scope-artifacts-root "$(REBUILD_SCOPE_ARTIFACTS_ROOT)")

build-report-rebuild-owner: root-check-env ## Reproduce one configured report owner with declared inputs
	@test -n "$(REBUILD_LANE)" && test -n "$(REBUILD_OWNER_ID)" && test -n "$(REBUILD_EVIDENCE_ROOT)"
	@$(DEV_RUN) -m bijux_pollenomics_dev.ci.report_rebuild.configured_owner \
		--repository "$(CURDIR)" \
		--plan "$(POLLENOMICS_REBUILD_PLAN)" \
		--lane "$(REBUILD_LANE)" \
		--owner-id "$(REBUILD_OWNER_ID)" \
		$(if $(REBUILD_SOURCE_ROOT),--source-root "$(REBUILD_SOURCE_ROOT)") \
		--evidence-root "$(REBUILD_EVIDENCE_ROOT)"

assemble-report-rebuild: root-check-env ## Assemble one complete report tree from exact partitions
	@test -n "$(REBUILD_LANE)" && test -n "$(REBUILD_PARTITION_ARTIFACTS_ROOT)" && test -n "$(REBUILD_EVIDENCE_ROOT)"
	@$(DEV_RUN) -m bijux_pollenomics_dev.ci.report_rebuild assemble \
		--repo-root "$(CURDIR)" \
		--policy "$(POLLENOMICS_REBUILD_POLICY)" \
		--plan "$(POLLENOMICS_REBUILD_PLAN)" \
		--lane "$(REBUILD_LANE)" \
		--partition-artifacts-root "$(REBUILD_PARTITION_ARTIFACTS_ROOT)" \
		--evidence-root "$(REBUILD_EVIDENCE_ROOT)" \
		--retain-maintained-report-sources \
		--retain-original-r-reference --retain-native-r-reference \
		$(if $(REBUILD_SOURCE_ROOT),--source-root "$(REBUILD_SOURCE_ROOT)") \
		$(foreach owner,$(REBUILD_OWNER_IDS),--owner-id "$(owner)") \
		$(if $(REBUILD_OWNER_ARTIFACTS_ROOT),--owner-artifacts-root "$(REBUILD_OWNER_ARTIFACTS_ROOT)")

verify-partitioned-report-rebuild: root-check-env ## Compare two complete partitioned builds with tracked reports
	@test -n "$(REBUILD_REFERENCE_MANIFEST)" && test -n "$(REBUILD_REPLAY_MANIFEST)" && test -n "$(REBUILD_EVIDENCE_ROOT)"
	@$(DEV_RUN) -m bijux_pollenomics_dev.ci.report_rebuild verify \
		--repo-root "$(CURDIR)" \
		--policy "$(POLLENOMICS_REBUILD_POLICY)" \
		--plan "$(POLLENOMICS_REBUILD_PLAN)" \
		--reference-manifest "$(REBUILD_REFERENCE_MANIFEST)" \
		--replay-manifest "$(REBUILD_REPLAY_MANIFEST)" \
		--evidence-root "$(REBUILD_EVIDENCE_ROOT)" \
		--retain-original-r-reference --retain-native-r-reference \
		--retain-maintained-report-sources \
		$(if $(REBUILD_SOURCE_ROOT),--source-root "$(REBUILD_SOURCE_ROOT)") \
		$(foreach owner,$(REBUILD_OWNER_IDS),--owner-id "$(owner)") \
		$(if $(REBUILD_REFERENCE_OWNERS_ROOT),--reference-owners-root "$(REBUILD_REFERENCE_OWNERS_ROOT)") \
		$(if $(REBUILD_REPLAY_OWNERS_ROOT),--replay-owners-root "$(REBUILD_REPLAY_OWNERS_ROOT)")

verify-sead-evidence-fixed-point: root-check-env ## Prove governed SEAD evidence rebuilds byte-identically without network
	@mkdir -p "$(CURDIR)/artifacts/execution-control"; \
	evidence_parent="$$(mktemp -d "$(CURDIR)/artifacts/execution-control/sead-evidence-fixed-point.XXXXXX")"; \
	$(DEV_RUN) -m bijux_pollenomics_dev.ci.rebuild_sead_evidence \
		--repo-root "$(CURDIR)" \
		--evidence-root "$$evidence_parent/evidence"

verify-science: root-check-env ## Record focused scientific-semantics verification
	$(call run_pollenomics_pytest_gate,science,$(POLLENOMICS_SCIENCE_TESTS),$(POLLENOMICS_SCIENCE_INPUTS))

verify-data: root-check-env ## Record source, relation, and data-contract verification
	$(call run_pollenomics_pytest_gate,data,$(POLLENOMICS_DATA_TESTS),$(POLLENOMICS_DATA_INPUTS))

verify-map: root-check-env ## Record map and publication-surface verification
	$(call run_pollenomics_pytest_gate,map,$(POLLENOMICS_MAP_TESTS),$(POLLENOMICS_MAP_INPUTS))

verify-provenance: materialize-scientific-evidence ## Record provenance and release-evidence verification
	$(call run_pollenomics_pytest_gate,provenance,$(POLLENOMICS_PROVENANCE_TESTS),$(POLLENOMICS_PROVENANCE_INPUTS))

verify-doc-counts: root-check-env ## Record documentation and governed-count verification
	@set -eu; \
	revision="$${GITHUB_SHA:-$$(git rev-parse HEAD)}"; \
	$(MAKE) collect-doc-count-universe GITHUB_SHA="$$revision"; \
	pids=""; \
	for shard in $$(seq 0 $$(( $(POLLENOMICS_DOC_COUNT_SHARD_COUNT) - 1 ))); do \
		$(MAKE) verify-doc-count-shard GITHUB_SHA="$$revision" DOC_COUNT_SHARD_INDEX="$$shard" & \
		pids="$$pids $$!"; \
	done; \
	status=0; \
	for pid in $$pids; do \
		if wait "$$pid"; then :; else status=1; fi; \
	done; \
	if test "$$status" -ne 0; then \
		echo "one or more doc-count shards failed" >&2; \
		exit 1; \
	fi; \
	$(MAKE) attest-doc-count-shards

collect-doc-count-universe: root-check-env ## Collect the independent complete doc-count test universe
	@test -n "$(GITHUB_SHA)"
	$(call prepare_pollenomics_temporary_directory,doc-count-plan,pytest)
	@mkdir -p "$(dir $(POLLENOMICS_DOC_COUNT_PLAN))"
	@PYTHONPATH="$(POLLENOMICS_GATE_PYTHONPATH)" \
	PYTHONPYCACHEPREFIX="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/runner-pycache/doc-count-plan" \
	GITHUB_SHA="$(GITHUB_SHA)" \
	TMPDIR="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/doc-count-plan/tmp" \
	"$(POLLENOMICS_VERIFICATION_PYTEST)" \
		--rootdir "$(CURDIR)" \
		-c "$(CURDIR)/configs/pytest.ini" \
		-q \
		-o "cache_dir=$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/pytest-cache/doc-count-plan" \
		--collect-only \
		--basetemp "$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/doc-count-plan/pytest" \
		-p bijux_pollenomics_dev.ci.test_shards.plugin \
		--bijux-shard-count=1 \
		--bijux-shard-index=0 \
		--bijux-shard-receipt="$(CURDIR)/$(POLLENOMICS_DOC_COUNT_PLAN)" \
		$(POLLENOMICS_DOC_COUNT_TESTS)

verify-doc-count-shard: root-check-env ## Execute one exact partition of the doc-count tests
	@test -n "$(GITHUB_SHA)" && test -n "$(DOC_COUNT_SHARD_INDEX)"
	$(call prepare_pollenomics_temporary_directory,doc-count-$(DOC_COUNT_SHARD_INDEX),pytest)
	@mkdir -p "$(CURDIR)/$(POLLENOMICS_DOC_COUNT_SHARD_ROOT)/$(DOC_COUNT_SHARD_INDEX)"
	@PYTHONPATH="$(POLLENOMICS_GATE_PYTHONPATH)" \
	PYTHONPYCACHEPREFIX="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/runner-pycache/doc-count-$(DOC_COUNT_SHARD_INDEX)" \
	GITHUB_SHA="$(GITHUB_SHA)" \
	TMPDIR="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/doc-count-$(DOC_COUNT_SHARD_INDEX)/tmp" \
	"$(POLLENOMICS_VERIFICATION_PYTEST)" \
		--rootdir "$(CURDIR)" \
		-c "$(CURDIR)/configs/pytest.ini" \
		-q \
		-o "cache_dir=$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/pytest-cache/doc-count-$(DOC_COUNT_SHARD_INDEX)" \
		--junitxml="$(CURDIR)/$(POLLENOMICS_DOC_COUNT_SHARD_ROOT)/$(DOC_COUNT_SHARD_INDEX)/results.junit.xml" \
		--basetemp "$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/doc-count-$(DOC_COUNT_SHARD_INDEX)/pytest" \
		-p bijux_pollenomics_dev.ci.test_shards.plugin \
		--bijux-shard-count=$(POLLENOMICS_DOC_COUNT_SHARD_COUNT) \
		--bijux-shard-index=$(DOC_COUNT_SHARD_INDEX) \
		--bijux-shard-receipt="$(CURDIR)/$(POLLENOMICS_DOC_COUNT_SHARD_ROOT)/$(DOC_COUNT_SHARD_INDEX)/shard-receipt.json" \
		$(POLLENOMICS_DOC_COUNT_TESTS)

attest-doc-count-shards: root-check-env ## Record one doc-count gate after exact shard reconciliation
	@revision="$${GITHUB_SHA:-$$(git rev-parse HEAD)}"; \
	PYTHONPATH="$(POLLENOMICS_GATE_PYTHONPATH)" \
	"$(POLLENOMICS_VERIFICATION_PYTHON)" -m bijux_pollenomics.provenance.gate_runner \
		--repository-root "$(CURDIR)" \
		--gate-id doc-counts \
		--artifacts-directory "$(POLLENOMICS_GATE_ARTIFACTS)" \
		--junit-path "$(POLLENOMICS_GATE_ARTIFACTS)/doc-counts.junit.xml" \
		--timeout-seconds "$(POLLENOMICS_DOC_COUNT_REDUCER_TIMEOUT_SECONDS)" \
		$(foreach input,$(POLLENOMICS_DOC_COUNT_INPUTS),--input "$(input)") \
		--environment "PATH=$(POLLENOMICS_GATE_PATH)" \
		--environment "PYTHONPATH=$(POLLENOMICS_GATE_PYTHONPATH)" \
		--environment "PYTHONPYCACHEPREFIX=$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/pycache/doc-counts" \
		--environment "PYTHONDONTWRITEBYTECODE=1" \
		--environment "PYTHONIOENCODING=utf-8" \
		--environment "LANG=C" \
		--environment "LC_ALL=C" \
		--environment "TMPDIR=$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/doc-counts/tmp" \
		-- \
		"$(POLLENOMICS_VERIFICATION_PYTHON)" \
		-m bijux_pollenomics_dev.ci.test_shards \
		--receipt-root "$(CURDIR)/$(POLLENOMICS_DOC_COUNT_SHARD_ROOT)" \
		--count "$(POLLENOMICS_DOC_COUNT_SHARD_COUNT)" \
		--revision "$$revision" \
		--expected-universe-file "$(CURDIR)/$(POLLENOMICS_DOC_COUNT_PLAN)" \
		--junit-output "$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/doc-counts.junit.xml"

refresh-release-gates: verify-science verify-data verify-map verify-provenance verify-doc-counts ## Force-run and record every required local gate

release-evidence-request: root-check-env ## Derive a request only from fresh existing gate records and governed inputs
	$(call prepare_pollenomics_temporary_directory,release-evidence)
	@PYTHONPATH="$(POLLENOMICS_GATE_PYTHONPATH)" \
	TMPDIR="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/release-evidence/tmp" \
	PYTHONPYCACHEPREFIX="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/runner-pycache/release-evidence" \
	"$(POLLENOMICS_VERIFICATION_PYTHON)" -m bijux_pollenomics.provenance request \
		--repository-root "$(CURDIR)" \
		--output "$(POLLENOMICS_RELEASE_EVIDENCE_REQUEST)"

release-evidence: release-evidence-request ## Build canonical evidence without rerunning recorded gates
	@PYTHONPATH="$(POLLENOMICS_GATE_PYTHONPATH)" \
	TMPDIR="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/release-evidence/tmp" \
	PYTHONPYCACHEPREFIX="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/runner-pycache/release-evidence" \
	"$(POLLENOMICS_VERIFICATION_PYTHON)" -m bijux_pollenomics.provenance write \
		--repository-root "$(CURDIR)" \
		--request "$(POLLENOMICS_RELEASE_EVIDENCE_REQUEST)" \
		--output "$(POLLENOMICS_RELEASE_EVIDENCE_OUTPUT)"

verify-release-candidate: release-evidence ## Refuse a candidate unless canonical release evidence validates as ready
	@PYTHONPATH="$(POLLENOMICS_GATE_PYTHONPATH)" \
	TMPDIR="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/temporary/release-evidence/tmp" \
	PYTHONPYCACHEPREFIX="$(CURDIR)/$(POLLENOMICS_GATE_ARTIFACTS)/runner-pycache/release-evidence" \
	"$(POLLENOMICS_VERIFICATION_PYTHON)" -m bijux_pollenomics.provenance validate \
		--repository-root "$(CURDIR)" \
		--manifest "$(POLLENOMICS_RELEASE_EVIDENCE_OUTPUT)"

# Sparse worktrees may invoke the same module directly when root make cannot
# discover unmaterialized package directories. Use the candidate source on
# PYTHONPATH and pass --repository, --package and (before review) --pr.
.PHONY: delivery-preflight
delivery-preflight: root-check-env ## Check changelog, source lock, and affected package lint before delivery
	@PYTHONDONTWRITEBYTECODE=1 $(DEV_RUN) -m bijux_pollenomics_dev.ci.delivery_preflight \
		--repository "$(CURDIR)" $(if $(PR),--pr "$(PR)") \
		$(foreach package,$(PACKAGES),--package "$(package)")
