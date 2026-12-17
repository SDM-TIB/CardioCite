"""Small offline integration test with a synthetic PDF, reader outputs and two VLM turns."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf
from PIL import Image

from .__main__ import MODELS_FILE, main, sha


class Merge(unittest.TestCase):
    def test_merge_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with pymupdf.open() as pdf:
                page = pdf.new_page(width=200, height=200)
                page.insert_text((40, 50), "Native")
                pix = page.get_pixmap()
                Image.frombytes("RGB", (200, 200), pix.samples).save(
                    root / "test.webp", lossless=True
                )
                pdf.save(root / "test.pdf")
            row = {
                "id": "sample",
                "pdf": "test.pdf",
                "page": 1,
                "image": "test.webp",
                "text": "Native",
            }
            (root / "pages.jsonl").write_text(json.dumps(row))
            key = sha(root / "test.webp")
            records = {
                "chandra": {"finish": "stop", "text": "Chandra"},
                "miner": [{"type": "text", "bbox": [0, 0, 1, 1], "content": "Miner"}],
                "paddle": [{"type": "text", "box": [0, 0, 200, 200], "text": "Paddle"}],
            }
            for name, result in records.items():
                dest = root / "ocr" / name
                dest.mkdir(parents=True)
                revision = json.loads(MODELS_FILE.read_text())["ocr_readers"][name][
                    "revision"
                ]
                record = {
                    "model": name,
                    "image_sha256": key,
                    "size": [200, 200],
                    "result": result,
                    "revision": revision,
                }
                (dest / f"{key}.json").write_text(json.dumps(record))
            response = {
                "base": "M",
                "order": [],
                "changes": [],
                "section_path": [],
                "printed_page": None,
                "figures": [{"box": [0, 0, 500, 500], "caption": "Example"}],
                "blank": False,
                "uncertainties": [],
            }
            with (
                patch.object(sys, "argv", ["ocr", "--work", tmp]),
                patch.dict("os.environ", LLM_BASE_URL="http://localhost/v1"),
                patch("pipeline.ocr.__main__.ChatClient.send") as send,
            ):
                send.side_effect = [
                    ('{"tool":"crop","box":[0,0,500,500]}', {}),
                    (json.dumps(response), {}),
                ]
                main()
                main()
                self.assertEqual(send.call_count, 2)
                for text in ["Native", "Chandra", "Miner", "Paddle"]:
                    self.assertIn(text, send.call_args.args[0])
                self.assertEqual(len(send.call_args.args[1]), 2)
                out = json.loads((root / "merged.jsonl").read_text())
                self.assertEqual(out["figures"][0]["box"], [0, 0, 100, 100])
                self.assertEqual(out["text"], "Miner")
