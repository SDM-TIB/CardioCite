"""Offline, in-process UI API tests. Run with the harness requirements installed."""
import asyncio
from contextlib import AsyncExitStack
from pathlib import Path
import socket
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import httpx

from app import server
from examples.euae049.example import assemble


class FakeSearch:
    """Stand-in for the late-interaction service: ranks pages that contain the query."""

    def __init__(self, corpus):
        self.db = sqlite3.connect(corpus.as_uri() + "?mode=ro", uri=True)

    def search(self, query, k):
        from agent.harness.retrieval import Hit
        rows = self.db.execute("SELECT page_id FROM page_ocr WHERE lower(content_md) LIKE ? "
                               "ORDER BY page_id LIMIT ?", (f"%{query.lower()}%", k))
        return [Hit(pid, 1.0) for pid, in rows]

    def close(self):
        self.db.close()


class AppTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        stack = await AsyncExitStack().__aenter__()
        self.addAsyncCleanup(stack.aclose)
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory())) / "corpus"
        assemble(folder)
        # Luna requires the late-interaction socket. Channel itself is replaced below.
        listener = stack.enter_context(socket.socket(socket.AF_UNIX))
        listener.bind(str(folder / "search.sock"))
        stack.enter_context(patch.multiple(server, CORPUS=folder / "corpus.sqlite", SOCKET=str(folder / "search.sock"),
                                           STATEMENTS=True, SEARCH_ONLY=True,
                                           FEATURES=dict(search_only=True, video_enabled=False, demo=True)))
        stack.enter_context(patch.object(server.config, "DEFAULT_CORPUS"))
        stack.enter_context(patch.object(server.research, "Channel", lambda: FakeSearch(folder / "corpus.sqlite")))
        await stack.enter_async_context(server.app.router.lifespan_context(server.app))
        self.clients = [await stack.enter_async_context(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server.app), base_url="http://localhost"
        )) for _ in range(2)]

    async def start(self, client):
        response = await client.post("/session", json={"consent": server.NOTICE})
        self.assertEqual(response.status_code, 200)
        status = await client.post("/agent", json={"action": "start"})
        self.assertEqual(status.json()["phase"], "ready")

    async def submit(self, client, **params):
        response = await client.post("/ask", json={"question": "electrical storm", **params})
        self.assertEqual(response.status_code, 202)
        return "/result/" + response.json()["id"]

    async def wait(self, client, path, status):
        async with asyncio.timeout(10):
            while True:
                result = (await client.get(path + "?live=1")).json()
                if result["status"] in {status, "error", "insufficient"}:
                    self.assertEqual(result["status"], status)
                    return result
                await asyncio.sleep(.01)

    async def test_reject_foreign_origin_and_untrusted_host(self):
        client = self.clients[0]
        self.assertEqual((await client.get("/health", headers={"host": "other.invalid"})).status_code, 400)
        for origin in ("https://localhost", "http://other.invalid", "null", "http://["):
            response = await client.post("/session", json={"consent": server.NOTICE},
                                         headers={"origin": origin})
            self.assertEqual(response.status_code, 403)
        response = await client.get("/health")
        self.assertIn("connect-src 'self'", response.headers["content-security-policy"])
        self.assertFalse(response.json()["authenticated"])

    async def test_source_access_bound_to_session(self):
        user, other = self.clients
        self.assertFalse((await user.get("/health")).json()["authenticated"])
        self.assertEqual((await user.post("/session", json={})).status_code, 403)
        self.assertEqual((await user.post("/ask", json={})).status_code, 401)
        await self.start(user)
        await self.start(other)
        self.assertTrue((await user.get("/health")).json()["search_only"])
        path = await self.submit(user, chat=True)
        result = await self.wait(user, path, "answered")
        self.assertTrue(result["search_only"])
        pid = result["claims"][0]["pages"][0]
        self.assertIn(pid, result["sources"])
        image = f"{path}/{pid}"
        self.assertEqual((await user.get(image)).headers["content-type"], "image/webp")
        self.assertIn("marks", (await user.get(image + "?mode=focus&claim=0")).json())
        self.assertEqual((await user.get(path + "/other")).status_code, 404)
        self.assertEqual((await other.get(path)).status_code, 404)
        self.assertEqual((await other.get(image)).status_code, 404)
        with server.closing(server.Corpus(server.CORPUS)) as corpus:
            original = corpus.get_page(pid).image_path
        original.write_bytes(b"replaced after indexing")
        self.assertEqual((await user.get(image)).status_code, 404)
        await user.post("/withdraw", json={})
        self.assertEqual((await user.get(path)).status_code, 404)

    async def test_stream_and_parent_scope(self):
        user, other = self.clients
        await self.start(user)
        await self.start(other)
        import threading
        release = threading.Event()
        seen = []

        def answer(question, progress, history, include_statements):
            seen.append((history, include_statements))
            claims = [{"text": "Test claim", "pages": []}]
            progress({"status": "writing", "claims": claims, "sources": {}})
            release.wait(5)
            return {"status": "answered", "claims": claims, "sources": {}}

        with patch.object(server, "SEARCH_ONLY", False), patch.object(server.research, "answer", answer):
            path = await self.submit(user)
            try:
                await self.wait(user, path, "writing")
            finally:
                release.set()
            await self.wait(user, path, "answered")
            parent = path.split("/")[-1]
            await self.wait(user, await self.submit(user, parent=parent), "answered")
            await self.wait(other, await self.submit(other, parent=parent), "answered")
        self.assertEqual(seen[1][0][0]["answer"], "Test claim")
        self.assertEqual(seen[2][0], [])
        self.assertTrue(all(include for _, include in seen))
