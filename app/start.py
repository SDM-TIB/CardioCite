"""Start the public web service against a mounted study or the open example."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import uvicorn


def main():
    with tempfile.TemporaryDirectory(prefix="cardiocite-") as temp:
        if os.getenv("CC_COLLECTION", "example") == "example":
            work = Path(temp, "corpus")
            subprocess.run([sys.executable, "examples/euae049/merge/replay.py"], check=True)
            subprocess.run([sys.executable, "examples/euae049/example.py", "--out", str(work)], check=True)
            os.environ["CC_CORPUS"] = str(work / "corpus.sqlite")
            os.environ["CC_INCLUDE_STATEMENTS"] = "1"
        elif not Path(os.environ["CC_CORPUS"]).is_file():
            raise SystemExit("Build the study corpus before starting the service.")
        if os.getenv("CC_MODEL"):
            from providers import selected
            selected()
        uvicorn.run("app.server:app", host=os.getenv("CC_BIND", "0.0.0.0"), port=int(os.getenv("CC_HTTP_PORT", "8080")), proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
