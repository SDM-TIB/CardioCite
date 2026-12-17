"""Single-worker, self-hosted CardioCite chat. Session state stays in process memory."""
import asyncio
from contextlib import asynccontextmanager, closing, suppress
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import time

from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from starlette.staticfiles import StaticFiles

from agent.harness import config
from agent.harness.corpus import Corpus
from chat_history import compact, local_turns, previous_turns
from conversation import plan_chat
from guideline_policy import GuidelineView
import providers
import research
from app.focus import focus_spec

NOTICE = "2026-12-17.1"
# Restrict the local HTTP service to explicit host names even after DNS changes.
HOSTS = {"localhost", "127.0.0.1", "::1"}
HOSTS.update(h.strip().lower() for h in os.getenv("CC_ALLOWED_HOSTS", "").split(",") if h.strip())
CORPUS = Path(os.environ.get("CC_CORPUS", "/work/corpus.sqlite")).resolve()
STATEMENTS = os.getenv("CC_INCLUDE_STATEMENTS") == "1"
SOCKET = os.getenv("CC_SEARCH_SOCKET", "/search/search.sock")
SEARCH_ONLY = not os.getenv("CC_MODEL", "").strip()
DEMO = os.getenv("CC_COLLECTION", "example" if STATEMENTS else "study") == "example"
FEATURES = dict(search_only=SEARCH_ONLY, video_enabled=False, demo=DEMO)
sessions, jobs = {}, {}
tasks = set()
focus_slots = asyncio.Semaphore(2)


def expire():
    now = time.monotonic()
    for sid, state in list(sessions.items()):
        if state["until"] <= now:
            sessions.pop(sid)
    for key, job in list(jobs.items()):
        if job["owner"] not in sessions or now - job.get("finished", now) > 3600:
            jobs.pop(key)
            job["changed"].set()


async def sweep():
    while True:
        await asyncio.sleep(60)
        expire()


@asynccontextmanager
async def lifespan(app):
    if not SEARCH_ONLY:
        providers.selected()
    config.DEFAULT_CORPUS = CORPUS
    if not SOCKET:
        raise RuntimeError("Set CC_SEARCH_SOCKET to the late-interaction search socket")
    research.SOCKET = SOCKET
    cleaner = asyncio.create_task(sweep())
    try:
        yield
    finally:
        cleaner.cancel()
        with suppress(asyncio.CancelledError):
            await cleaner
        sessions.clear()
        jobs.clear()


def owner(req):
    sid = req.cookies.get("cc")
    if sid in sessions and sessions[sid]["until"] > time.monotonic():
        return sid


def ready():
    return CORPUS.is_file() and Path(SOCKET).is_socket()


async def health(req):
    return JSONResponse(dict(ready=ready(), authenticated=bool(owner(req)), **FEATURES))


async def body(req):
    if req.headers.get("content-type", "").split(";")[0] != "application/json":
        return {}
    raw = bytearray()
    async for chunk in req.stream():
        raw.extend(chunk)
        if len(raw) > 262144:
            return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except (ValueError, RecursionError):
        return {}


async def session(req):
    if (await body(req)).get("consent") != NOTICE:
        return Response(status_code=403)
    expire()
    res = JSONResponse({"ok": True})
    if not owner(req):
        if len(sessions) >= 500:
            return Response(status_code=429)
        sid = secrets.token_hex(32)
        sessions[sid] = dict(until=time.monotonic() + 43200, active=False)
        res.set_cookie("cc", sid, httponly=True, secure=req.url.scheme == "https",
                       samesite="strict", max_age=43200)
    return res


async def withdraw(req):
    sessions.pop(owner(req), None)
    expire()
    res = JSONResponse({"ok": True})
    res.delete_cookie("cc")
    return res


async def activation(req):
    data = await body(req) if req.method == "POST" else {}
    state = sessions.get(owner(req))
    if not state:
        return Response(status_code=401)
    if req.method == "POST":
        if data.get("action") not in ("start", "stop"):
            return Response(status_code=400)
        state["active"] = data["action"] == "start"
    phase = ("ready" if ready() else "failed") if state["active"] else "off"
    return JSONResponse(dict(phase=phase, elapsed=0, remaining=0, **FEATURES))


def search_pages(question, notify):
    """Return navigable search hits only. Never manufacture an answer without a model."""
    notify("search")
    sources, claims = {}, []
    with closing(research.Channel()) as index, closing(Corpus(CORPUS)) as corpus:
        view = GuidelineView(corpus, STATEMENTS)
        for hit in index.search(question, 10):
            page = view.get_page(hit.page_id)
            if not page or not page.image_path:
                continue
            pid = page.page_id
            title = page.title or page.family_label or page.doc_id
            sources[pid] = dict(title=title, year=page.year, issuer=page.issuer,
                                printed=page.printed_page, sheet=page.page_num,
                                section=page.section_path, initial=True)
            section = next((s for s in reversed(page.section_path) if isinstance(s, str) and s), title)
            claims.append(dict(text=f"PDF {page.page_num} · {section}", pages=[pid], passages={}))
            if len(claims) == 5:
                break
    notify(dict(tool="search_corpus", initial=True, hits=len(sources), pages=list(sources.values())))
    return dict(status="answered" if claims else "insufficient", search_only=True,
                claims=claims, sources=sources, searches=1, images=0, skills=[])


async def work(job):
    loop = asyncio.get_running_loop()

    def notify(event):
        if isinstance(event, dict):
            if event.get("status") == "writing":
                job["partial"] = event
            else:
                job["activity"].append(event)
        else:
            if event == "formatting":
                job.pop("partial", None)
            job["phase"] = event
        job["changed"].set()

    def progress(event):
        loop.call_soon_threadsafe(notify, event)

    try:
        question = job["question"]
        if SEARCH_ONLY:
            result = await asyncio.to_thread(search_pages, question, progress)
        else:
            job["history"] = await compact(job["history"])
            plan = await plan_chat(question, job["history"], job["locale"]) if job["chat"] else {}
            if "social" in plan:
                result = dict(status="introduction", text=plan["social"])
            else:
                if "example" in plan:
                    question = job["example"] = job["question"] = plan["example"]
                result = await asyncio.to_thread(research.answer, question, progress,
                                                 job["history"], include_statements=STATEMENTS)
        result["server_ms"] = round((time.monotonic() - job["submitted"]) * 1000)
        job["result"] = result
    except Exception as exc:
        print("Request failed", type(exc).__name__, flush=True)
        job["result"] = dict(status="error", reason="service")
    finally:
        job["finished"] = time.monotonic()
        job["changed"].set()


async def ask(req):
    data = await body(req)
    sid = owner(req)
    if not sid:
        return Response(status_code=401)
    question = data.get("question")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 3000 or "\0" in question:
        return Response(status_code=400)
    if not ready():
        return Response(status_code=503)
    if not sessions[sid]["active"]:
        return Response(status_code=409)
    expire()
    if len(jobs) >= 300 or len(tasks) >= 4 or any(
        job["owner"] == sid and "result" not in job for job in jobs.values()
    ):
        return Response(status_code=429)
    history = []
    if not SEARCH_ONLY:
        history = previous_turns(jobs, sid, data.get("parent"))
        history.extend(local_turns(data.get("localTurns")))
    key = secrets.token_hex(16)
    jobs[key] = dict(owner=sid, question=question.strip(), original=question.strip(),
                     chat=data.get("chat") is True, locale="de" if data.get("locale") == "de" else "en",
                     history=history, phase="starting", activity=[], submitted=time.monotonic(),
                     changed=asyncio.Event())
    task = asyncio.create_task(work(jobs[key]))
    tasks.add(task)
    task.add_done_callback(tasks.discard)
    return JSONResponse({"id": key}, status_code=202)


async def result(req):
    key = req.path_params["key"]
    job = jobs.get(key)
    if not job or job["owner"] != owner(req):
        return Response(status_code=404)
    live = req.query_params.get("live") == "1"
    cursor = f'{job["phase"]}-{len(job["activity"])}'
    if live and "partial" in job:
        cursor = f'writing-{len(job["activity"])}-{len(job["partial"]["claims"])}'
    if "result" not in job and req.query_params.get("after") == cursor:
        job["changed"].clear()
        with suppress(TimeoutError):
            await asyncio.wait_for(job["changed"].wait(), timeout=8)
    if key not in jobs or job["owner"] != owner(req):
        return Response(status_code=404)
    partial = job.get("partial") if live else None
    payload = job.get("result") or partial or {"status": job["phase"]}
    if "example" in job:
        payload = dict(payload, example=job["example"])
    return JSONResponse(dict(payload, activity=job["activity"]))


async def image(req):
    job = jobs.get(req.path_params["key"])
    pid = req.path_params["pid"]
    if not job or owner(req) != job["owner"]:
        return Response(status_code=404)
    payload = job.get("result", job.get("partial", {}))
    if pid not in payload.get("sources", {}):
        return Response(status_code=404)
    with closing(Corpus(CORPUS)) as corpus:
        page = GuidelineView(corpus, STATEMENTS).get_page(pid)
    if not page or not page.image_path:
        return Response(status_code=404)
    path = page.image_path.resolve()
    if not path.is_relative_to(CORPUS.parent) or path.suffix.lower() not in {".webp", ".png", ".jpg", ".jpeg"}:
        return Response(status_code=404)
    try:
        # Send only the bytes that were verified. Do not reopen a mutable mount for delivery.
        content = await asyncio.to_thread(path.read_bytes)
    except OSError:
        return Response(status_code=404)
    if hashlib.sha256(content).hexdigest() != page.image_sha256 or owner(req) != job["owner"]:
        return Response(status_code=404)
    if req.query_params.get("mode") != "focus":
        mime = {".webp": "image/webp", ".png": "image/png"}.get(path.suffix.lower(), "image/jpeg")
        return Response(content, media_type=mime)
    claim_id = req.query_params.get("claim", "")
    if not re.fullmatch(r"[0-9]{1,5}", claim_id) or int(claim_id) >= len(payload.get("claims", [])):
        return JSONResponse(None)
    claim = payload["claims"][int(claim_id)]
    if pid not in claim["pages"]:
        return JSONResponse(None)
    note = claim.get("passages", {}).get(pid, {})
    async with focus_slots:
        spec = await asyncio.to_thread(focus_spec, page, note.get("quote", ""))
    if owner(req) != job["owner"]:
        return Response(status_code=404)
    return JSONResponse(spec)


app = Starlette(lifespan=lifespan, routes=[
    Route("/health", health),
    Route("/session", session, methods=["POST"]),
    Route("/withdraw", withdraw, methods=["POST"]),
    Route("/agent", activation, methods=["GET", "POST"]),
    Route("/ask", ask, methods=["POST"]),
    Route("/result/{key}", result),
    Route("/result/{key}/{pid}", image),
])
app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True, check_dir=False))


async def guard(req, call_next):
    try:
        host = req.url.hostname
    except ValueError:
        return Response(status_code=400)
    if host not in HOSTS or len(req.headers.getlist("host")) != 1:
        return Response(status_code=400)
    if req.method == "POST":
        origin = req.headers.get("origin")
        if req.headers.get("sec-fetch-site", "same-origin") != "same-origin" or (
            origin and origin != f"{req.url.scheme}://{req.headers['host']}"
        ):
            return Response(status_code=403)
    response = await call_next(req)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; connect-src 'self'; img-src 'self' data: blob:; "
        "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; "
        "form-action 'self'; base-uri 'none'; object-src 'none'"
    )
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


app.add_middleware(BaseHTTPMiddleware, dispatch=guard)
