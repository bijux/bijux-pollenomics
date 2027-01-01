ROOT_MAKEFILE_DIR := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))

include $(ROOT_MAKEFILE_DIR)/bijux-py/root/env.mk
include $(ROOT_MAKEFILE_DIR)/env.mk
include $(ROOT_MAKEFILE_DIR)/packages.mk

ROOT_DEV_PYTHONPATH := $(CURDIR)/packages/bijux-pollenomics-dev/src
BIJUX_PY_SYSTEM_REL ?= .bijux/shared/bijux-makes-py
ROOT_CHECK_VENV := $(ROOT_ARTIFACTS_DIR)/check-venv
ROOT_DOCS_DEV_ADDR ?= 127.0.0.1:8000
UV_SYNC := UV_PROJECT_ENVIRONMENT="$(ROOT_CHECK_VENV)" $(UV) sync --frozen --group dev --python "$(PYTHON)"
CLI := $(ROOT_CHECK_VENV)/bin/bijux-pollenomics
DEV_RUN = PYTHONPATH="$(CURDIR)/packages/bijux-pollenomics-dev/src$${PYTHONPATH:+:$$PYTHONPATH}" "$(ROOT_CHECK_PYTHON)"
DOCS_RENDER_SERVE_CONFIG := 0
ROOT_PACKAGE_TARGETS += test-all-plus-run-time
ROOT_TARGET_GROUPS_test-all-plus-run-time ?= check
ROOT_TARGET_SHARED_ENV_test-all-plus-run-time ?= 1

include $(ROOT_MAKEFILE_DIR)/pollenomics-verification.mk

include $(ROOT_MAKEFILE_DIR)/bijux-py/repository/root.mk

include $(ROOT_MAKEFILE_DIR)/bijux-py/root/package-dispatch.mk
ROOT_TARGET_PACKAGES_test-all := $(CHECK_PACKAGES)
ROOT_TARGET_PACKAGES_test-all-plus-run-time := $(CHECK_PACKAGES)
include $(ROOT_MAKEFILE_DIR)/bijux-docs.mk

$(BIJUX_UI_ROOT)/v1/makes/python/root/docs.mk:
	@bash "$(BIJUX_UI_MATERIALIZER)"

include $(ROOT_MAKEFILE_DIR)/bijux-py/root/docs.mk
include $(ROOT_MAKEFILE_DIR)/bijux-std.mk
include $(ROOT_MAKEFILE_DIR)/bijux-py/repository/config-layout.mk
include $(ROOT_MAKEFILE_DIR)/bijux-py/repository/make-layout.mk
include $(ROOT_MAKEFILE_DIR)/bijux-py/bijux.mk

DOCS_BUILD_PREPARE_TARGETS := bijux-docs-sync docs-prepare-source
DOCS_CHECK_PREPARE_TARGETS := bijux-docs-sync docs-prepare-source
DOCS_SERVE_PREPARE_TARGETS := bijux-docs-sync docs-render-serve-config

.PHONY: \
	help list list-all install lock lock-check lint quality security test test-all test-all-plus-run-time docs docs-check docs-serve api build sbom clean all \
	check app-state data-prep aadr-source-accountability reports package-check package-smoke package-source-smoke package-verify sync-badges sync-license-assets \
	clean-root-artifacts root-check-env check-shared-bijux-py

check: sync-license-assets lock-check lint test quality security docs build sbom api ## Run the full repository verification flow
test-all: ## Run every repository test surface, including slow, evaluation, and real-local tests
test-all-plus-run-time: ## Run every repository test surface and report per-test durations

sync-badges: root-check-env ## Render shared badge blocks into managed README surfaces
	@$(DEV_RUN) -m bijux_pollenomics_dev.docs.badge_sync sync

check-badges: root-check-env ## Verify README badge blocks match docs/badges.md
	@$(DEV_RUN) -m bijux_pollenomics_dev.docs.badge_sync check

sync-license-assets: root-check-env ## Sync package LICENSE and NOTICE files from root sources
	@$(DEV_RUN) -m bijux_pollenomics_dev.release.license_assets sync

data-prep: root-check-env ## Refresh tracked source data under data/
	@env -u BIJUX_POLLENOMICS_ALLOW_INSECURE_TLS "$(CLI)" collect-data all --version "$$($(ROOT_CHECK_PYTHON) -c 'from bijux_pollenomics.config import DEFAULT_AADR_VERSION; print(DEFAULT_AADR_VERSION)')" --output-root "$(CURDIR)/data"
	@"$(CLI)" refresh-aadr-source-accountability --data-root "$(CURDIR)/data" --version "$$($(ROOT_CHECK_PYTHON) -c 'from bijux_pollenomics.config import DEFAULT_AADR_VERSION; print(DEFAULT_AADR_VERSION)')"
	@"$(CLI)" refresh-data-contract-surfaces --data-root "$(CURDIR)/data" --version "$$($(ROOT_CHECK_PYTHON) -c 'from bijux_pollenomics.config import DEFAULT_AADR_VERSION; print(DEFAULT_AADR_VERSION)')"

aadr-source-accountability: root-check-env ## Refresh the compact tracked AADR source-accountability receipt
	@"$(CLI)" refresh-aadr-source-accountability --data-root "$(CURDIR)/data" --version "$$($(ROOT_CHECK_PYTHON) -c 'from bijux_pollenomics.config import DEFAULT_AADR_VERSION; print(DEFAULT_AADR_VERSION)')"
	@"$(CLI)" refresh-data-contract-surfaces --data-root "$(CURDIR)/data" --version "$$($(ROOT_CHECK_PYTHON) -c 'from bijux_pollenomics.config import DEFAULT_AADR_VERSION; print(DEFAULT_AADR_VERSION)')"

reports: root-check-env ## Refresh tracked report outputs under docs/report
	@"$(CLI)" publish-reports --aadr-root "$(CURDIR)/data/aadr" --version "$$($(ROOT_CHECK_PYTHON) -c 'from bijux_pollenomics.config import DEFAULT_AADR_VERSION; print(DEFAULT_AADR_VERSION)')" --output-root "$(CURDIR)/docs/report" --context-root "$(CURDIR)/data"

app-state: data-prep reports docs ## Rebuild tracked data, reports, and docs

package-check: build ## Validate built distributions with twine
	@"$(ROOT_CHECK_PYTHON)" -m twine check "$(CURDIR)/artifacts/bijux-pollenomics/build"/*.whl "$(CURDIR)/artifacts/bijux-pollenomics/build"/*.tar.gz
.PHONY: package-check

package-smoke: build ## Install the wheel into a temp venv and run the CLI
	@rm -rf "$(CURDIR)/artifacts/tmp/package-smoke"
	@"$(UV)" venv --python "$(PYTHON)" "$(CURDIR)/artifacts/tmp/package-smoke"
	@"$(UV)" pip install --python "$(CURDIR)/artifacts/tmp/package-smoke/bin/python" "$(CURDIR)/artifacts/bijux-pollenomics/build"/*.whl
	@"$(CURDIR)/artifacts/tmp/package-smoke/bin/bijux-pollenomics" --version
	@"$(CURDIR)/artifacts/tmp/package-smoke/bin/bijux-pollenomics" --help >/dev/null
.PHONY: package-smoke

package-source-smoke: build ## Install the sdist into a temp venv and run the CLI
	@rm -rf "$(CURDIR)/artifacts/tmp/package-source-smoke"
	@"$(UV)" venv --python "$(PYTHON)" "$(CURDIR)/artifacts/tmp/package-source-smoke"
	@"$(UV)" pip install --python "$(CURDIR)/artifacts/tmp/package-source-smoke/bin/python" "$(CURDIR)/artifacts/bijux-pollenomics/build"/*.tar.gz
	@"$(CURDIR)/artifacts/tmp/package-source-smoke/bin/bijux-pollenomics" --version
	@"$(CURDIR)/artifacts/tmp/package-source-smoke/bin/bijux-pollenomics" --help >/dev/null
.PHONY: package-source-smoke

package-verify: package-check package-smoke package-source-smoke ## Run the full packaging proof surface
.PHONY: package-verify

HELP_WIDTH := 22
include $(ROOT_MAKEFILE_DIR)/bijux-py/ci/help.mk

##@ Repository
help: ## Show generated repository commands from included make modules
check-shared-bijux-py: ## Verify shared bijux-py make modules match across sibling repositories
check-config-layout: ## Validate the repository config tree shape and required tool configs
check-make-layout: ## Validate the repository make tree shape and required entrypoints

include makes/docs-publication.mk

.PHONY: lean-check lean-prepare lean-build lean-lint lean-test lean-audits lean-consumers
lean-check: ## Run the complete isolated Lean and scientific consumer gate
	@PYTHONPATH="$(ROOT_DEV_PYTHONPATH)" python3 -m bijux_pollenomics_dev.ci.formal.gate check $(if $(LEAN_BUILD_ROOT),--build-root "$(LEAN_BUILD_ROOT)")

lean-prepare lean-build lean-lint lean-audits lean-consumers: ## Run one Lean gate stage using LEAN_BUILD_ROOT
	@test -n "$(LEAN_BUILD_ROOT)" || { echo "Set LEAN_BUILD_ROOT to the isolated proof workspace" >&2; exit 1; }
	@PYTHONPATH="$(ROOT_DEV_PYTHONPATH)" python3 -m bijux_pollenomics_dev.ci.formal.gate $(patsubst lean-%,%,$@) --build-root "$(LEAN_BUILD_ROOT)"

lean-test: lean-audits ## Run strict Lean examples and named axiom audits
