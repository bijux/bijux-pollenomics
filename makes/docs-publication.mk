# Publication uses an isolated admitted renderer and source-bound verification.
DOCS_PUBLICATION_SHARED := $(BIJUX_UI_ROOT)/v1/shared/bijux-docs
DOCS_PUBLICATION_PYTHON := $(abspath artifacts/docs/publication/python/bin/python)
DOCS_PUBLICATION_SITE_URL := https://bijux.io/bijux-pollenomics/
DOCS_PUBLICATION_SITE_DIR := artifacts/docs/site
DOCS_PUBLICATION_BUILDER := $(DOCS_PUBLICATION_SHARED)/tooling/security/publication_builder.py

.PHONY: gh-docs-install gh-docs-build gh-docs-verify

gh-docs-install: bijux-ui-source ## Install the frozen documentation publication renderer
	@python3 "$(DOCS_PUBLICATION_SHARED)/tooling/security/install_publication_renderer.py" --recipe history-legacy --python python3

gh-docs-build: bijux-ui-source ## Build and qualify the exact production documentation artifact
	@bash -euo pipefail -c '\
	  test "$${DOCS_BUILD_SITE_URL:-$(DOCS_PUBLICATION_SITE_URL)}" = "$(DOCS_PUBLICATION_SITE_URL)" || { echo "Exact production documentation URL required" >&2; exit 1; }; \
	  test "$${DOCS_SITE_DIR:-$(DOCS_PUBLICATION_SITE_DIR)}" = "$(DOCS_PUBLICATION_SITE_DIR)" || { echo "Exact production documentation artifact required" >&2; exit 1; }; \
	  export SITE_URL="$(DOCS_PUBLICATION_SITE_URL)" PYTHONDONTWRITEBYTECODE=1; \
	  BIJUX_UI_OFFLINE=1 bash "$${BIJUX_UI_ROOT}/v1/tooling/sync_docs.sh" --check; \
	  SITE_URL="$(DOCS_PUBLICATION_SITE_URL)" "$(DOCS_PUBLICATION_PYTHON)" "$(DOCS_PUBLICATION_BUILDER)" capture --site-url "$(DOCS_PUBLICATION_SITE_URL)" --site-dir "$(DOCS_PUBLICATION_SITE_DIR)" --config mkdocs.yml --build-command "make gh-docs-build" --verify-command "make gh-docs-verify"; \
	  SITE_URL="$(DOCS_PUBLICATION_SITE_URL)" "$(DOCS_PUBLICATION_PYTHON)" "configs/docs/publication/admission.py" build;'

gh-docs-verify: bijux-ui-source ## Reconstruct accepted source and verify the publication artifact
	@"$(DOCS_PUBLICATION_PYTHON)" configs/docs/publication/reader_boundary.py "$(DOCS_PUBLICATION_SITE_DIR)"
	@SITE_URL="$(DOCS_PUBLICATION_SITE_URL)" "$(DOCS_PUBLICATION_PYTHON)" "configs/docs/publication/admission.py" verify

.PHONY: docs-publication-controls
docs-publication-controls: bijux-ui-source ## Validate the finite public data download boundary
	@"$(DOCS_PUBLICATION_PYTHON)" "configs/docs/publication/controls.py"
