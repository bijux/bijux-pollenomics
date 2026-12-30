"""Network-boundary behavior exercised by source registry workflows."""

from __future__ import annotations

import unittest

from bijux_pollenomics.adna.sources import library as source_library_module
from bijux_pollenomics.adna.sources.library.transport import SourceTransportPolicyError


class SourceRegistryAcquisitionTests(unittest.TestCase):
    def test_download_url_rejects_non_http_scheme(self) -> None:
        with self.assertRaisesRegex(SourceTransportPolicyError, "invalid_source_url"):
            source_library_module._download_url("file:///tmp/source.pdf")
