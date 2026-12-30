API_FREEZE_COMMAND ?= $(VENV_PYTHON) -m bijux_pollenomics_dev.api.freeze_contracts
API_OPENAPI_DRIFT_COMMAND ?= $(VENV_PYTHON) -m bijux_pollenomics_dev.api.openapi_drift || exit $$?
API_INSTALL_PYTHON_PACKAGES ?= --reinstall click prance openapi-spec-validator

include $(ROOT_MAKE_DIR)/bijux-py/api-freeze.mk

# The aggregate target shares one writable API tool environment.
ifneq ($(filter api,$(MAKECMDGOALS)),)
api-lint api-freeze openapi-drift: | api-install
endif
