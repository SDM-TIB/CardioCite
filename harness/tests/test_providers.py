"""Offline checks for provider boundaries and a native streamed tool turn."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import providers
import vertex
from agent.harness.adapters import get_adapter


class ProviderTest(unittest.TestCase):
    @patch.dict(os.environ, {"CC_MODEL": "example", "CC_API_KEY": "sentinel",
                             "CC_ENDPOINT": "http://127.0.0.1:8080/v1"}, clear=True)
    def test_isolation(self):
        os.environ["CC_PROVIDER"] = "openrouter"
        self.assertEqual(providers.selected()["endpoint"]["base_url"], "https://openrouter.ai/api/v1")
        os.environ["CC_PROVIDER"] = "local"
        self.assertIsNone(providers.selected()["endpoint"]["api_key_env"])
        os.environ["CC_ENDPOINT"] = "https://example.org/v1"
        with self.assertRaises(ValueError):
            providers.selected()
        os.environ["CC_PROVIDER"] = "compatible"
        self.assertEqual(providers.selected()["endpoint"]["base_url"], os.environ["CC_ENDPOINT"])

    @patch.dict(os.environ, {"CC_PROVIDER": "vertex", "CC_MODEL": "example",
                             "GOOGLE_CLOUD_PROJECT": "test-project"}, clear=True)
    def test_vertex_tool_roundtrip(self):
        self.assertEqual(get_adapter(providers.selected()["harness"]).name, "vertex")
        requests = []
        final = '{"status":"insufficient","claims":[]}'

        def respond(request):
            requests.append(json.loads(request.content))
            part = {"functionCall": {"name": "read_page", "id": "p1", "args": {"page_id": "id"}}}
            if len(requests) > 1:
                part = {"text": final}
            data = {"candidates": [{"content": {"parts": [part]}, "finishReason": "STOP"}]}
            return httpx.Response(200, text="data: " + json.dumps(data) + "\n")

        client = httpx.Client(transport=httpx.MockTransport(respond))
        with patch.object(vertex, "token", return_value="placeholder"), \
                patch.object(vertex.httpx, "Client", return_value=client), \
                patch("agent.tools.client.ToolClient") as tools, patch.object(vertex, "emit") as emit:
            tool = tools.return_value
            tool.list_tools.return_value = [{"name": "read_page", "description": "read", "parameters": {}}]
            tool.call.return_value = {"content": [{"type": "text", "text": "source"}]}
            vertex.run(dict(socket="", tools=["read_page"], prompt="Question", images=[], system_suffix="Rules"))
            tool.call.assert_called_once_with("read_page", {"page_id": "id"})
            response = requests[1]["contents"][-1]["parts"][0]["functionResponse"]
            self.assertEqual(response["id"], "p1")
            self.assertEqual(response["response"]["output"], "source")
            emit.assert_any_call(type="done", final_text=final)
