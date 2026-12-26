"""Starts Naanum on Zoho Catalyst. The upload has everything beside this file: the app, its libraries and ffmpeg."""

import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "lib")]

home = Path(tempfile.gettempdir()) / "naanum"  # the only place that is sure to be writable
tools = home / "bin"
tools.mkdir(parents=True, exist_ok=True)
if (HERE / "bin" / "ffmpeg").exists():
    shutil.copyfile(HERE / "bin" / "ffmpeg", tools / "ffmpeg")
    (tools / "ffmpeg").chmod(0o755)  # uploading can lose the permission to run it
os.environ["PATH"] = f"{tools}{os.pathsep}{os.environ.get('PATH', '')}"
os.environ.setdefault("DATA_DIR", str(home / "data"))

if __name__ == "__main__":
    import uvicorn

    # One worker: live talks and spending limits are kept in its memory. The visitor's address is read by the app itself.
    uvicorn.run("naanum.web.app:production", factory=True, host="0.0.0.0", port=int(os.environ.get("X_ZOHO_CATALYST_LISTEN_PORT") or 9000),
                proxy_headers=False, access_log=False, timeout_graceful_shutdown=8)
