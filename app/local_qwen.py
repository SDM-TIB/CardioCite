"""Fetch the pinned multimodal Qwen files once, or run a verified local copy."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request

REVISION = "3260a77d6f04ad2a5b227b1915b6a1d148140fad"
BASE = f"https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/{REVISION}/"
CACHE = Path.home() / ".cache" / "cardiocite" / "qwen4-35b-a3b" / REVISION
MODEL = "qwen4-35b-a3b"
# The first shard's name lets llama.cpp locate the second in the same directory.
FILES = (
    ("UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf", 20516282464,
     "9ac1d6d207656af457571f7acd06896f0af1a71c40cd14ea1c99d2c1d2bd1832"),
    ("UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00002-of-00002.gguf", 11520258240,
     "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4"),
    ("mmproj-F16.gguf", 899283200,
     "3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6"),
)


def verified(path, size, sha):
    if not path.is_file() or path.stat().st_size != size:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest() == sha


def fetch(remote, path, size, sha):
    part = path.with_suffix(".gguf.part")
    if part.is_symlink():
        raise ValueError(f"Refusing a symbolic link at {part}")
    offset = part.stat().st_size if part.exists() else 0
    if offset > size:
        raise ValueError(f"Unexpected partial file size. Inspect {part}")
    if offset < size:
        if shutil.disk_usage(path.parent).free < size - offset:
            raise OSError(f"Insufficient disk space for {path.name}")
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        request = urllib.request.Request(BASE + remote, headers=headers)
        with urllib.request.urlopen(request, timeout=120) as response:
            if response.status == 206:
                if response.headers.get("Content-Range") != f"bytes {offset}-{size-1}/{size}":
                    raise ValueError(f"Unexpected download range for {path.name}")
            elif response.status == 200:
                offset = 0  # Some mirrors ignore Range. Restart rather than concatenate.
            else:
                raise ValueError(f"Unexpected HTTP status {response.status}")
            with part.open("ab" if offset else "wb") as stream:
                while chunk := response.read(4 << 20):
                    offset += len(chunk)
                    if offset > size:
                        raise ValueError(f"Download exceeded expected size for {path.name}")
                    stream.write(chunk)
                    print(f"\r{path.name}  {100 * offset / size:5.1f}%", end="", flush=True)
            print()
    if offset < size:
        raise OSError("Download interrupted. Run --download again to resume.")
    if not verified(part, size, sha):
        part.unlink()
        raise ValueError(f"SHA-256 mismatch for {path.name}. Run --download again.")
    part.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--download", action="store_true", help="Download or resume the three model files")
    mode.add_argument("--serve", action="store_true", help="Run an installed llama-server offline")
    parser.add_argument("--llama-server", default="llama-server", help="Executable name or path")
    parser.add_argument("--ctx-size", type=int, default=65536)
    parser.add_argument("--gpu-layers", default="auto", help="auto, all, or a nonnegative integer")
    parser.add_argument("--port", type=int, default=8081)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535 or args.ctx_size < 1:
        parser.error("Choose a valid port and a positive context size")
    if args.gpu_layers not in ("auto", "all") and not args.gpu_layers.isdecimal():
        parser.error("Choose auto, all or a nonnegative GPU layer count")
    if CACHE.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Set the user home directory outside this repository")
    if args.download:
        CACHE.mkdir(parents=True, exist_ok=True)
    else:
        executable = shutil.which(args.llama_server)
        if not executable:
            parser.error("Install llama-server or specify its path with --llama-server")
    paths = []
    for remote, size, sha in FILES:
        path = CACHE / Path(remote).name
        if path.is_symlink():
            raise ValueError(f"Refusing a symbolic link at {path}")
        print(f"Checking {path}", flush=True)
        if not verified(path, size, sha):
            if not args.download:
                parser.error(f"Missing or invalid {path.name}. Run --download first")
            fetch(remote, path, size, sha)
        paths.append(str(path))
    if args.download:
        return 0
    # Inherited llama.cpp options must not enable an external listener or another model.
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLAMA_ARG_")}
    env["HF_HUB_OFFLINE"] = "1"
    return subprocess.call([executable, "--offline", "--host", "127.0.0.1", "--port", str(args.port),
                            "--alias", MODEL, "--model", paths[0], "--mmproj", paths[2], "--jinja",
                            "--ctx-size", str(args.ctx_size), "--gpu-layers", args.gpu_layers,
                            "--parallel", "1"], env=env)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(f"CardioCite: {error}")
