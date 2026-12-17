"""Offline smoke test on a synthetic single-page source and two model doubles."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
import pymupdf

from pipeline.captions import __main__ as captions
from pipeline.embeddings import __main__ as embeddings


class SyntheticTest(unittest.TestCase):
    def test_pipeline(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            with pymupdf.open() as pdf:
                pdf.new_page(width=100, height=100)
                pdf.save(root / "test.pdf")
            Image.new("RGB", (100, 100), "white").save(
                root / "page.webp", lossless=True
            )
            row = dict(
                id="p1",
                image="page.webp",
                pdf="test.pdf",
                page=1,
                text="",
                figures=[dict(box=[1, 1, 80, 80], caption="Example")],
            )
            (root / "merged.jsonl").write_text(json.dumps(row))
            calls = iter(
                [
                    dict(tool="pdf_page", page=1),
                    dict(
                        action="keep",
                        caption="",
                        kind="other",
                        crop_status="complete",
                        source_page=1,
                        note="",
                    ),
                    dict(status="no_text", regions=[]),
                ]
            )

            def fake_sender(settings, path):
                path.mkdir()
                return lambda *args: json.dumps(next(calls))

            with (
                patch.object(captions, "sender", fake_sender),
                patch("sys.argv", ["test", "--work", folder]),
            ):
                captions.main()
            fig = json.loads((root / "captions.jsonl").read_text())["figures"][0]
            self.assertEqual(fig["caption_origin"], "printed")
            self.assertEqual(fig["lettering"]["status"], "no_text")
            with patch.object(embeddings.search, "encoder") as encoder:
                encoder.return_value.encode_document.return_value = [np.ones((4, 128))]
                embeddings.build(root, dict(revision="test"))
            self.assertEqual(np.load(root / "index/0.npy").shape, (4, 128))
            self.assertEqual(
                json.loads((root / "index/manifest.json").read_text())[1][0][0], "p1"
            )
