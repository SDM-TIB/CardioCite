"""Vertex AI streaming with Application Default Credentials."""
import asyncio
import random
import time
import base64
import json
from pathlib import Path
import os
import sys
import httpx

def token():
    import google.auth
    from google.auth.transport.requests import Request
    auth, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    auth.refresh(Request())
    return auth.token


def endpoint(method, model=None, region="global"):
    project=os.environ["GOOGLE_CLOUD_PROJECT"]
    model=model or os.environ["CC_MODEL"]
    import re
    if not re.fullmatch(r"[a-z0-9-]+", region) or not re.fullmatch(r"[a-zA-Z0-9._-]+", model):
        raise ValueError("Invalid Vertex location or model identifier")
    host = {"global": "aiplatform.googleapis.com", "eu": "aiplatform.eu.rep.googleapis.com"}.get(
        region, f"{region}-aiplatform.googleapis.com")
    return f"https://{host}/v1/projects/{project}/locations/{region}/publishers/google/models/{model}:{method}"


def thinking(model):
    return {"thinkingBudget":0} if model.startswith("gemini-2.5") else {"thinkingLevel":"LOW"}


async def complete(system, text, max_tokens, json_mode=False):
    model = os.environ["CC_MODEL"]
    cfg = {"maxOutputTokens": max_tokens, "thinkingConfig": thinking(model)}
    if json_mode:
        cfg["responseMimeType"] = "application/json"
    payload = {"systemInstruction": {"parts": [{"text": system}]},
               "contents": [{"role": "user", "parts": [{"text": text}]}], "generationConfig": cfg}
    auth = await asyncio.to_thread(token)
    async with httpx.AsyncClient(timeout=40, trust_env=False) as client:
        response = await client.post(endpoint("generateContent", model, location()),
            headers={"Authorization": "Bearer " + auth}, json=payload)
        response.raise_for_status()
        candidate = response.json()["candidates"][0]
        if candidate.get("finishReason") != "STOP":
            return ""
        return "".join(p.get("text", "") for p in candidate["content"]["parts"] if not p.get("thought"))


def location():
    return os.getenv("CC_VERTEX_LOCATION", "global")


def image(path):
    data=Path(path).read_bytes()
    mime="image/png" if data.startswith(b"\x89PNG") else "image/jpeg" if data.startswith(b"\xff\xd8") else "image/webp"
    return {"inlineData":{"mimeType":mime,"data":base64.b64encode(data).decode()}}


def emit(**event):
    print(json.dumps(event), flush=True)


def stream(api, payload, region):
    from contextlib import contextmanager

    @contextmanager
    def open_stream():
        # Retry only an unsuccessful HTTP request, never a partially read stream.
        # A local user chooses the processing location explicitly.
        for index in range(2):
            location = region
            url = endpoint("streamGenerateContent", region=location) + "?alt=sse"
            with api.stream("POST", url, headers={"Authorization":"Bearer "+token()}, json=payload) as reply:
                code = reply.status_code
                if code >= 400:
                    # Only allow machine-readable error codes into the log.
                    reason = "unknown"
                    try:
                        error = json.loads(reply.read()).get("error", {})
                        for detail in error.get("details", []):
                            value = detail.get("reason", "")
                            if value and value.isascii() and value.replace("_", "").isalpha() and value.isupper():
                                reason = value[:64]
                                break
                    except (ValueError, AttributeError, TypeError):
                        pass
                    emit(type="vertex_failure", location=location, code=code, reason=reason)
                    if index == 0 and code in (429, 503):
                        time.sleep(random.uniform(1, 2))
                        continue
                reply.raise_for_status()
                yield reply, location
                return
    return open_stream()


def needs_json_retry(answer):
    from agent.harness.prompts import strict_final
    from format_retry import reformat
    from passages import without_passages
    projected, _ = without_passages(answer)
    parsed = strict_final(projected)
    if parsed["parse_status"] != "unparsed" or reformat(answer):
        return False
    # Do not reinterpret a refusal, conflicting drafts or a malformed abstention.
    return (answer.strip().startswith("{") and answer.count('"status"') == 1
            and '"answered"' in answer and '"insufficient"' not in answer)


def run(req):
    from agent.tools.client import ToolClient
    from claim_stream import prefix
    client=ToolClient(req["socket"], client="gemini")
    tools=[]
    for spec in client.list_tools():
        if spec["name"] in req["tools"]:
            tools.append(dict(name=spec["name"],description=spec["description"],parametersJsonSchema=spec["parameters"]))
    contents=[]
    for turn in req.get("history",[]):
        q,a=turn["question"],turn["answer"]
        if turn.get("local") or turn.get("summary"):
            q,a=json.dumps({"previous_exchange":[q,a]}),"[Context only]"
        contents.extend([{"role":"user","parts":[{"text":q}]},{"role":"model","parts":[{"text":a}]}])
    contents.append({"role":"user","parts":[{"text":req["prompt"]}]+[image(p) for p in req["images"]]})
    payload={"contents":contents, "systemInstruction":{"parts":[{"text":req["system_suffix"]}]},
             "tools":[{"functionDeclarations":tools}],
             "generationConfig":{"thinkingConfig":thinking(os.environ["CC_MODEL"]),"maxOutputTokens":8192}}
    with httpx.Client(timeout=150,trust_env=False) as api:
        region=location()
        retry_json = False
        for _ in range(20):
            parts=[]
            answer=""
            sent=0
            finish=None
            usage={}
            with stream(api,payload,region) as (reply,region):
                for line in reply.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    data=json.loads(line[5:])
                    usage=data.get("usageMetadata") or usage
                    if data.get("promptFeedback",{}).get("blockReason"):
                        emit(type="done",final_text='{"status":"insufficient","claims":[]}')
                        return
                    for candidate in data.get("candidates",[]):
                        finish=candidate.get("finishReason",finish)
                        for part in candidate.get("content",{}).get("parts",[]):
                            parts.append(part)
                            if part.get("thought") or not part.get("text"):
                                continue
                            answer+=part["text"]
                            if req.get("live_claims"):
                                claims=prefix(answer)
                                if len(claims)>sent:
                                    emit(type="live_claims",claims=claims)
                                    sent=len(claims)
            if usage:
                emit(type="billing_usage",location=region,counts=[int(usage.get(k,0)) for k in
                    ("promptTokenCount","cachedContentTokenCount","candidatesTokenCount","thoughtsTokenCount","toolUsePromptTokenCount","totalTokenCount")])
            if finish in ("SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "RECITATION"):
                emit(type="done",final_text='{"status":"insufficient","claims":[]}')
                return
            if finish!="STOP":
                raise ValueError("Incomplete Vertex response")
            calls=[p["functionCall"] for p in parts if "functionCall" in p]
            if not calls:
                # A malformed final message may follow a successful tool session.
                # Reuse the delivered sources once, with tools disabled. Never
                # retry a valid abstention or promote a streamed partial answer.
                if not retry_json and needs_json_retry(answer):
                    retry_json = True
                    payload.pop("tools", None)
                    payload["generationConfig"]["responseMimeType"] = "application/json"
                    payload["systemInstruction"]["parts"].append({"text":
                        "Return the final JSON now using only the evidence already provided. "
                        "Use only status and claims at the top level, and text, pages, evidence "
                        "inside each claim. Copy one short sentence per quote without table markup. "
                        "If evidence is insufficient, return insufficient with an empty claims list."})
                    emit(type="format_retry")
                    continue
                emit(type="done",final_text=answer)
                return
            # Preserve native thought signatures and call IDs for subsequent Vertex requests.
            contents.append({"role":"model","parts":parts})
            responses=[]
            for call in calls:
                name=call["name"]
                if name not in req["tools"]:
                    raise ValueError("Unexpected tool")
                reply=client.call(name,call.get("args",{}))
                texts=[p["text"] for p in reply["content"] if p["type"]=="text"]
                images=[image(p["path"]) for p in reply["content"] if p["type"]=="image"]
                response={"name":name,"response":{"output":"\n".join(texts)}}
                if "id" in call:
                    response["id"]=call["id"]
                if images:
                    response["parts"]=images
                responses.append({"functionResponse":response})
            contents.append({"role":"user","parts":responses})
    raise RuntimeError("Tool budget exceeded")


if __name__=="__main__":
    try:
        run(json.load(sys.stdin))
    except Exception as exc:
        code = str(exc.response.status_code) if isinstance(exc,httpx.HTTPStatusError) else type(exc).__name__
        emit(type="error", message=code)
        sys.exit(1)
