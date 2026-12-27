PACKAGE_KIND := python
PACKAGE_IMPORT_NAME := bijux_pollenomics_dev
PACKAGE_INSTALL_SPEC := .[dev,reports]
RUFF_CONFIG = $(MONOREPO_ROOT)/configs/ruff.toml
BUILD_PRE_TARGETS := sync-license-assets-package
TEST_PATHS := tests
TEST_PATHS_UNIT := tests
TEST_SOURCE_PATHS := src
INTERROGATE_PATHS := src
QUALITY_INTERROGATE_FLAGS = --config "$(MONOREPO_ROOT)/pyproject.toml"
QUALITY_PATHS := src tests
LINT_PRE_TARGETS += verify-retained-paper-sources verify-workspace-dependencies verify-required-reveals verify-selected-science
# Audit qualified installed workspace scopes and every frozen registry fork.
# Scoped installation constraints and exhaustive optional coverage are complementary.
SECURITY_EXTRA_TARGETS := security-locked-dependencies
SECURITY_SELF_MAKE = $(MAKE) -f "$(MONOREPO_ROOT)/makes/packages/bijux-pollenomics-dev.mk"
ENABLE_PYDOCSTYLE := 1
# ISTS is an archived LandClim header; dokument is part of the official SLU source URL.
# Composit is a retained EMB matrix key; LARG and SMAL are native Khodzal basin codes.
# TRAL is the published LandClim sequence identifier for Trälhultet.
CODESPELL = $(VENV_PYTHON) -m codespell_lib --ignore-words-list=ists,dokument,composit,larg,smal,tral
SKIP_MYPY := 0
PACKAGE_ALL_TARGETS := clean install test lint quality security build sbom

# Preserve the distribution-owned notices for bundled presentation resources.
sync-license-assets-package:
	@test -f "$(PROJECT_DIR)/NOTICE" && test ! -L "$(PROJECT_DIR)/NOTICE"
	@for file_name in LICENSE; do \
	  target_path="$(PROJECT_DIR)/$$file_name"; \
	  source_path="$(MONOREPO_ROOT)/$$file_name"; \
	  if [ -f "$$target_path" ] && [ ! -L "$$target_path" ] && cmp -s "$$source_path" "$$target_path"; then \
	    continue; \
	  fi; \
	  if [ -L "$$target_path" ] || [ -e "$$target_path" ]; then \
	    rm -f "$$target_path"; \
	  fi; \
	  cp "$$source_path" "$$target_path"; \
	done
.PHONY: sync-license-assets-package

test-all: TEST_MAIN_ARGS =
test-all: PYTEST_ADDOPTS_EXTRA = -o timeout=0
test-all: test
.PHONY: test-all

test-all-plus-run-time: TEST_MAIN_ARGS =
test-all-plus-run-time: PYTEST_ADDOPTS_EXTRA = -o timeout=0 --durations=0 --durations-min=0
test-all-plus-run-time: test
.PHONY: test-all-plus-run-time

include $(abspath $(dir $(firstword $(MAKEFILE_LIST))))/../bijux-py/package.mk

verify-retained-paper-sources: ## Refuse canonical Markdown changes without qualified exports.
	@PYTHONPATH="$(MONOREPO_ROOT)/packages/bijux-pollenomics-dev/src$${PYTHONPATH:+:$$PYTHONPATH}" \
	PYTHONDONTWRITEBYTECODE=1 "$(VENV_PYTHON)" -B \
		-m bijux_pollenomics_dev.reader_reports \
		--repository "$(MONOREPO_ROOT)" \
		--inventory reports/science/paper-accounts.csv --check-retained-sources
.PHONY: verify-retained-paper-sources

verify-workspace-dependencies: ## Check source and declared workspace dependency boundaries.
	@PYTHONPATH="$(MONOREPO_ROOT)/packages/bijux-pollenomics-dev/src:$(MONOREPO_ROOT)/packages/bijux-pollenomics/src$${PYTHONPATH:+:$$PYTHONPATH}" \
	PYTHONDONTWRITEBYTECODE=1 "$(VENV_PYTHON)" -B \
		-m bijux_pollenomics_dev.ci.distribution_boundaries --workspace "$(MONOREPO_ROOT)"
.PHONY: verify-workspace-dependencies

security-locked-dependencies: ## Audit every frozen optional and platform registry version.
	@PYTHONPATH="$(MONOREPO_ROOT)/packages/bijux-pollenomics-dev/src$${PYTHONPATH:+:$$PYTHONPATH}" "$(VENV_PYTHON)" -m bijux_pollenomics_dev.security.locked_dependencies
.PHONY: security-locked-dependencies

WORKSPACE_AUDIT_EXTRAS := dev reports
include $(MONOREPO_ROOT)/makes/workspace-dependency-audit.mk

verify-required-reveals: ## Run the required same-checkout REVEALS precision shard.
	@cd "$(MONOREPO_ROOT)" && PYTHONDONTWRITEBYTECODE=1 \
		"$(VENV_PYTHON)" -B -m bijux_pollenomics_dev.ci.test_shards.required_reveals
.PHONY: verify-required-reveals

verify-selected-science: ## Run the receipt-selected paired science replay.
	@cd "$(MONOREPO_ROOT)" && PYTHONDONTWRITEBYTECODE=1 \
		"$(VENV_PYTHON)" -B -m bijux_pollenomics_dev.ci.test_shards.selected_science
.PHONY: verify-selected-science
