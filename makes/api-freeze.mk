API_FREEZE_COMMAND ?= $(VENV_PYTHON) -m bijux_pollenomics_dev.api.freeze_contracts
API_OPENAPI_DRIFT_COMMAND ?= $(VENV_PYTHON) -m bijux_pollenomics_dev.api.openapi_drift || exit $$?
API_TOOL_CONSTRAINTS := $(abspath $(PROJECT_ARTIFACTS_DIR)/api/tool-constraints.txt)
API_INSTALL_PYTHON_PACKAGES ?= --reinstall --constraints "$(API_TOOL_CONSTRAINTS)" click prance openapi-spec-validator

include $(ROOT_MAKE_DIR)/bijux-py/api-freeze.mk

# The aggregate target shares one writable API tool environment.
ifneq ($(filter api,$(MAKECMDGOALS)),)
api-lint api-freeze openapi-drift: | api-install
endif

# The workspace development group owns the API validators and their dependencies.
.PHONY: api-locked-tool-inputs
api-install: api-locked-tool-inputs
api-locked-tool-inputs:
	@mkdir -p "$(dir $(API_TOOL_CONSTRAINTS))"
	@cd "$(MONOREPO_ROOT)" && $(UV) export --locked --only-group dev --no-emit-workspace --no-hashes --quiet --output-file "$(API_TOOL_CONSTRAINTS)"
