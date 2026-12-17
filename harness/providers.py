"""Explicit provider selection for research, routing and context summaries."""
import os
from urllib.parse import urlsplit

from agent.harness import config

ROUTER = "https://openrouter.ai/api/v1"


def selected():
    provider = os.getenv("CC_PROVIDER", "compatible").strip()
    if provider not in {"local", "openrouter", "compatible", "vertex"}:
        raise ValueError("CC_PROVIDER must be local, openrouter, compatible or vertex")
    name = os.getenv("CC_MODEL", "").strip()
    if not name:
        raise ValueError("Set CC_MODEL")
    if provider == "vertex":
        if not os.getenv("GOOGLE_CLOUD_PROJECT"):
            raise ValueError("Set GOOGLE_CLOUD_PROJECT")
        return dict(name="vertex", model_family="google", model_id=name, harness="vertex", vision=True)

    model = config.load_model("compatible")
    model.update(name=provider, model_id=name)
    url = ROUTER if provider == "openrouter" else os.getenv("CC_ENDPOINT", "").strip().rstrip("/")
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.query or parsed.fragment:
        raise ValueError("Set CC_ENDPOINT to a Chat Completions base URL including the API prefix")
    if provider == "local" and parsed.hostname not in {"localhost", "127.0.0.1", "::1", "host.docker.internal"}:
        raise ValueError("Use a loopback or Docker host CC_ENDPOINT for local models, or compatible for remote servers")
    # Never forward a cloud credential to a local process by default.
    key = "CC_LOCAL_API_KEY" if provider == "local" else "CC_API_KEY"
    if provider != "local" and not os.getenv(key, "").strip():
        raise ValueError("Set CC_API_KEY")
    model["endpoint"] = dict(base_url=url, api_key_env=key if os.getenv(key) else None)
    if url == ROUTER:
        model["qwen_agent"]["generate_cfg"]["extra_body"] = {"provider": {"sort": "throughput"}}
    return model


async def complete(system, text, max_tokens, json_mode=False):
    """Use the selected endpoint for non-tool chat planning and summarization."""
    import httpx
    model = selected()
    if model["harness"] == "vertex":
        from vertex import complete as generate
        return await generate(system, text, max_tokens, json_mode)
    ep = model["endpoint"]
    key = os.getenv(ep["api_key_env"]) if ep["api_key_env"] else None
    payload = dict(model=model["model_id"], max_tokens=max_tokens, messages=[
        dict(role="system", content=system), dict(role="user", content=text)])
    if ep["base_url"] == ROUTER:
        payload.update(reasoning={"enabled": False}, provider={"sort": "throughput"})
    async with httpx.AsyncClient(timeout=40, trust_env=False) as client:
        response = await client.post(ep["base_url"] + "/chat/completions",
            headers={"Authorization": "Bearer " + key} if key else {}, json=payload)
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
