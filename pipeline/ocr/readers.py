"""Run each OCR model in an isolated GPU process and cache by page digest."""

import base64
import json
import os
import signal
import subprocess
import sys
from contextlib import closing, suppress
from pathlib import Path
from tempfile import TemporaryDirectory

from .blocks import CHANNELS

HERE = Path(__file__).resolve().parent
MODELS_FILE = HERE / "models.json"
ENGINES_SCRIPT = HERE / "engines.py"
READERS = tuple(CHANNELS.values())  # ("chandra", "miner", "paddle")


def _run_gpu_engine(stage: Path, reader: str):
    """Stream OCR records from one isolated local GPU process (`engines.py`)."""
    env = dict(
        os.environ,
        HF_HUB_DISABLE_TELEMETRY="1",
        VLLM_NO_USAGE_STATS="1",
        VLLM_DO_NOT_TRACK="1",
        TOKENIZERS_PARALLELISM="false",
        VLLM_WORKER_MULTIPROC_METHOD="spawn",
    )
    with subprocess.Popen(
        [sys.executable, "-u", str(ENGINES_SCRIPT), reader, str(MODELS_FILE)],
        cwd=stage,
        env=env,
        stdout=subprocess.PIPE,
        start_new_session=True,
    ) as proc:
        try:
            for line in proc.stdout:
                if line.startswith(b"OCR_ROW "):
                    yield json.loads(base64.b64decode(line[8:].strip(), validate=True))
                elif line.startswith((b"OCR batch ", b"OCR device:")):
                    print(line.decode().strip(), flush=True)
            if proc.wait():
                raise RuntimeError(f"{reader} GPU process exited with non-zero status")
        finally:
            if proc.poll() is None:
                with suppress(ProcessLookupError):
                    if os.name == "posix":
                        os.killpg(proc.pid, signal.SIGKILL)
                    else:
                        proc.kill()


def run_reader(work: Path, reader: str, images: dict[str, Path]) -> int:
    """Run one pinned OCR model on all pending pages in `work` (resumable cache)."""
    if reader not in READERS:
        raise ValueError(f"Expected one of {READERS}")
    work = work.resolve(strict=True)
    revision = json.loads(MODELS_FILE.read_bytes())["ocr_readers"][reader]["revision"]

    pending = dict(images)
    output_dir = work / "ocr" / reader
    output_dir.mkdir(mode=0o700, parents=True, exist_ok=True)

    # Skip pages that already have a valid record from the exact pinned model revision.
    for existing in output_dir.glob("*.json"):
        key = existing.stem
        if key in pending:
            row = json.loads(existing.read_bytes())
            if row.get("revision") == revision and row.get("image_sha256") == key:
                pending.pop(key)
            else:
                raise ValueError("OCR revision changed, use a fresh work directory")

    if not pending:
        return 0

    with TemporaryDirectory(dir=work, prefix=f".{reader}-") as tmp:
        stage = Path(tmp)
        (stage / "images").mkdir()
        for key in pending:
            (stage / "images" / f"{key}.webp").symlink_to(images[key])

        written = 0
        with closing(_run_gpu_engine(stage, reader)) as rows:
            for row in rows:
                key = row["image_sha256"]
                pending.pop(key)
                record = {
                    field: row[field]
                    for field in ("model", "image_sha256", "size", "result")
                }
                record["revision"] = revision
                staged = stage / f"{key}.json"
                staged.write_text(
                    json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8",
                )
                os.link(staged, output_dir / staged.name)
                written += 1

        if pending:
            raise RuntimeError(f"{len(pending)} missing {reader} results")
        return written
