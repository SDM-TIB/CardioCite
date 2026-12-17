"""Exercise the local Unix socket protocol without downloading a model."""

import hashlib
import json
import os
from pathlib import Path
import socket
import socketserver
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from pipeline.embeddings import serve


class LocalIndex(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        index = self.work / "index"
        index.mkdir()
        (self.work / "page").write_bytes(b"test")
        digest = hashlib.sha256(b"test").hexdigest()
        db = sqlite3.connect(self.work / "corpus.sqlite")
        with db:
            db.execute("CREATE TABLE pages(page_id, image_sha256, image_path)")
            db.execute(
                "INSERT INTO pages VALUES ('custom_p0001', ?, 'page')", (digest,)
            )
        db.close()
        (index / "manifest.json").write_text(
            json.dumps(["rev", [["custom_p0001", digest]]])
        )
        (index / "models.json").write_text(
            json.dumps(dict(model_id="custom", revision="rev"))
        )
        np.save(index / "0.npy", np.ones((1, 128), dtype=np.float16))

    def test_roundtrip(self):
        settings, docs, pages = serve.load(self.work)
        self.assertEqual(settings["model_id"], "custom")
        path = self.work / "test.sock"

        def roundtrip(server):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.stat().st_uid, os.getuid())
            with socket.socket(socket.AF_UNIX) as client:
                client.settimeout(3)
                client.connect(str(path))
                client.sendall(b'{"query":"sample","k":1}\n')
                client.shutdown(socket.SHUT_WR)
                server.handle_request()
                with client.makefile("rb") as reply:
                    self.assertEqual(reply.readline(), b"READY\n")
                    self.assertEqual(
                        json.loads(reply.readline()), [["custom_p0001", 128.0]]
                    )

        with (
            patch.object(socketserver.UnixStreamServer, "serve_forever", roundtrip),
            patch.object(serve.search, "encoder") as model,
        ):
            model.encode_query.return_value = docs
            serve.search.serve(path, model, docs, pages, socket_owner=os.getuid())
        self.assertFalse(path.exists())

    def test_private_service_defaults_to_local_weights(self):
        with (
            patch("sys.argv", ["serve", "--work", str(self.work), "--socket", str(self.work / "s")]),
            patch.dict(os.environ, {}, clear=True),
            patch.object(serve.signal, "signal"),
            patch.object(serve.os, "umask"),
            patch.object(serve.search, "encoder"),
            patch.object(serve.search, "serve"),
        ):
            serve.main()
            self.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")
            self.assertEqual(os.environ["HF_HUB_DISABLE_TELEMETRY"], "1")

    def test_changed_image(self):
        (self.work / "page").write_bytes(b"replaced")
        with self.assertRaisesRegex(ValueError, "Image changed"):
            serve.load(self.work)

    def test_mismatched_page(self):
        (self.work / "index/manifest.json").write_text('["rev", []]')
        with self.assertRaisesRegex(ValueError, "different pages"):
            serve.load(self.work)

    def test_invalid_vector(self):
        np.save(self.work / "index/0.npy", np.ones((128,)))
        with self.assertRaisesRegex(ValueError, "Invalid vectors"):
            serve.load(self.work)


class OpenArticle(unittest.TestCase):
    def test_cpu_query_override(self):
        article = Path(__file__).resolve().parents[2] / "examples/euae049"
        with (
            TemporaryDirectory() as tmp,
            patch("sys.argv", ["serve", "--example", str(article), "--socket",
                               str(Path(tmp) / "s"), "--device", "cpu"]),
            patch.dict(os.environ, {"HF_HUB_OFFLINE": "1"}),
            patch.object(serve.signal, "signal"),
            patch.object(serve.os, "umask"),
            patch.object(serve.search, "encoder") as encoder,
            patch.object(serve.search, "serve"),
        ):
            serve.main()
            encoder.assert_called_once_with(**{**serve.search.CONFIG, "device": "cpu"})
            self.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")

    def test_published_vectors(self):
        article = Path(__file__).resolve().parents[2] / "examples/euae049"
        settings, docs, pages = serve.load_example(article)
        self.assertEqual(settings["revision"], serve.search.REVISION)
        self.assertEqual(len(pages), 36)
        self.assertEqual(sum(map(len, docs)), 56412)
        self.assertTrue(list(pages)[1].endswith("_p0002"))
        with patch.dict(serve.search.CONFIG, revision="different"):
            with self.assertRaisesRegex(ValueError, "encoder"):
                serve.load_example(article)
