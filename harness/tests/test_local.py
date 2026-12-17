"""Run the CLI, SQLite retrieval, Qwen-Agent and a tool turn without an external model."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples/euae049"
MODEL = "local-test-model"
QUESTION = "Which type of document is the EHRA clinical consensus statement on electrical storm?"
QUOTE = "a clinical consensus statement of the European Heart Rhythm Association"
ANSWER = "This is an EHRA clinical consensus statement."


class LocalCompletion(BaseHTTPRequestHandler):
    """Ask the real tool service to read page one, then stream a cited claim."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append((self.path, payload))
        pid = self.server.page_id
        if len(self.server.requests) == 1:
            function = {"name": "read_page", "arguments": json.dumps({"page_id": pid, "image": False})}
            deltas = [{"role": "assistant", "tool_calls": [
                {"index": 0, "id": "call_read", "type": "function", "function": function}
            ]}]
            reason = "tool_calls"
        else:
            claim = {"text": ANSWER, "pages": [pid], "evidence": [
                {"page_id": pid, "quote": QUOTE, "why": "The title identifies the publication type."}
            ]}
            answer = json.dumps({"status": "answered", "claims": [claim]})
            deltas = [{"role": "assistant", "content": answer[:30]}, {"content": answer[30:]}]
            reason = "stop"

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for delta in [*deltas, {}]:
            choice = {"index": 0, "delta": delta, "finish_reason": None if delta else reason}
            event = {"id": "chatcmpl-test", "object": "chat.completion.chunk", "created": 1,
                     "model": MODEL, "choices": [choice]}
            self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


def serve_search(path, page_id):
    """Minimal stand-in for the late-interaction socket service."""
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(path))
    server.listen()

    def loop():
        while True:
            try:
                conn, _ = server.accept()
            except OSError:
                return
            with conn, conn.makefile("rwb") as stream:
                stream.write(b"READY\n")
                stream.flush()
                for line in stream:
                    json.loads(line)
                    stream.write(json.dumps({"results": [{"page_id": page_id, "score": 1.0}]}).encode() + b"\n")
                    stream.flush()

    threading.Thread(target=loop, daemon=True).start()
    return server


class LocalHarnessTest(unittest.TestCase):
    def test_statement_with_local_tool_call_and_verified_quote(self):
        with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), LocalCompletion) as server:
            work = Path(tmp)
            # The CLI may load a repository .env file. Keep developer credentials out of this test.
            shutil.copytree(ROOT / "harness", work / "harness",
                            ignore=shutil.ignore_patterns("build", "__pycache__", ".env*", ".venv*"))
            env = {"PATH": os.environ["PATH"], "HOME": tmp, "CC_PROVIDER": "local",
                   "CC_ENDPOINT": f"http://127.0.0.1:{server.server_port}/v1", "CC_MODEL": MODEL,
                   "CC_API_KEY": ""}
            subprocess.run([sys.executable, str(EXAMPLE / "example.py"), "--out", "corpus"],
                           cwd=work, env=env, check=True, capture_output=True, timeout=30)
            server.page_id = json.loads((EXAMPLE / "figures/pages.json").read_bytes())[0]["page_id"]
            server.requests = []
            search = serve_search(work / "search.sock", server.page_id)
            self.addCleanup(search.close)
            cli = [sys.executable, "harness/run.py", "--corpus", "corpus/corpus.sqlite",
                   "--socket", str(work / "search.sock")]
            missing = subprocess.run([sys.executable, "harness/run.py", "--corpus", "corpus/corpus.sqlite",
                                      "--search-only", QUESTION], cwd=work, env=env,
                                     capture_output=True, text=True, timeout=30)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("late-interaction search service", missing.stderr)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                run = subprocess.run([*cli, "--include-statements", QUESTION],
                                     cwd=work, env=env, capture_output=True, text=True, timeout=60)
            finally:
                server.shutdown()
                thread.join()

            self.assertEqual(run.returncode, 0, run.stderr + run.stdout)
            self.assertEqual(len(server.requests), 2)
            for path, body in server.requests:
                self.assertEqual(path, "/v1/chat/completions")
                self.assertEqual(body["model"], MODEL)
                self.assertTrue(body["stream"])
            first, second = [body for _, body in server.requests]
            self.assertIn("read_page", {t["function"]["name"] for t in first["tools"]})
            self.assertIn(QUESTION, json.dumps(first["messages"]))
            self.assertIn("image_url", json.dumps(first["messages"]))
            tool = next(m for m in second["messages"] if m["role"] == "tool")
            self.assertEqual(tool["tool_call_id"], "call_read")
            self.assertIn(QUOTE, str(tool["content"]))
            result = json.loads(run.stdout)
            self.assertEqual(result["status"], "answered")
            self.assertEqual(result["sources"][server.page_id]["sheet"], 1)
            claim, = result["claims"]
            self.assertEqual(claim["text"], ANSWER)
            self.assertEqual(claim["pages"], [server.page_id])
            self.assertEqual(claim["passages"][server.page_id]["quote"], QUOTE)


if __name__ == "__main__":
    unittest.main()
