"""Use the existing JSONL transport and validated CardioCite tools with Gemini."""
import json
import os
import sys
from agent.harness import config, skills
from agent.harness.adapters.base import Launch
from agent.harness.adapters.qwen import QwenAgentAdapter


class VertexAdapter(QwenAgentAdapter):
    name = "vertex"

    def launch(self, job):
        self.model = job.model["model_id"]
        env = config.base_env()
        env.update(PYTHONPATH=str(config.REPO_ROOT), PYTHONUNBUFFERED="1",
                   GOOGLE_CLOUD_PROJECT=os.environ["GOOGLE_CLOUD_PROJECT"],
                   CC_MODEL=job.model["model_id"])
        for name in ("GOOGLE_APPLICATION_CREDENTIALS", "CLOUDSDK_CONFIG", "CC_VERTEX_LOCATION"):
            if os.getenv(name):
                env[name] = os.environ[name]
        payload = dict(socket=job.socket_path, tools=list(job.tools), prompt=job.prompt,
                       images=[image.path for image in job.images],
                       system_suffix=skills.catalogue_xml(job.skills))
        return Launch(argv=[sys.executable, "-m", "vertex"], env=env,
                      cwd=str(job.workspace), stdin=json.dumps(payload))

    def handle_line(self, line, emit):
        if line.startswith('{"type": "format_retry"'):
            print("Retrying malformed final JSON", flush=True)
            return
        if line.startswith('{"type": "vertex_failure"'):
            item = json.loads(line)
            print("Vertex failure", self.model, item["location"], item["code"], item["reason"], flush=True)
            return
        if line.startswith('{"type": "billing_usage"'):
            item = json.loads(line)
            print("Vertex tokens", self.model, item["location"], item["counts"], flush=True)
            return
        return super().handle_line(line, emit)

    def versions(self):
        return {"vertex":"v1"}
