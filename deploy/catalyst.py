"""Builds the file to upload to Zoho Catalyst AppSail: build/naanum-catalyst.zip.

Run: uv run python deploy/catalyst.py

It holds only the app, its libraries for Linux, and ffmpeg. No key, password, recording or note goes in.
"""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
FOLDER, FILE = BUILD / "catalyst", BUILD / "naanum-catalyst.zip"
LINUX = ["--python-platform", "x86_64-manylinux2014", "--python-version", "3.13", "--only-binary", ":all:"]
FFMPEG = "imageio-ffmpeg==0.8.2"  # a package that carries ffmpeg 9.0.2 for Linux as one file. It opens strangers' files, so keep it new.
NEWER_LINUX = ["--python-platform", "x86_64-manylinux_2_28", *LINUX[2:]]


def run(*command) -> str:
    return subprocess.run([*map(str, command)], cwd=ROOT, check=True, capture_output=True, text=True).stdout


SEALING = ("cryptography", "cryptography-*", "cffi", "cffi-*", "_cffi_backend*", "pycparser", "pycparser-*")  # only notifications need these


def trim(lib: Path, notices=True) -> None:
    """Leaves out compiled programs the app can do without. On 29 December 2026 Catalyst's virus scan began to refuse cryptography, which is
    genuine and only notifications need. The others only make things faster, and were not scanned one by one."""
    for name in ("uvloop", "httptools", "watchfiles", "yaml", "_yaml", "uvloop-*", "httptools-*", "watchfiles-*", "pyyaml-*", *([] if notices else SEALING)):
        for folder in lib.glob(name):
            shutil.rmtree(folder) if folder.is_dir() else folder.unlink()
    for name in ("websockets", "charset_normalizer"):
        for program in (lib / name).glob("*.so"):
            program.unlink()


def build(platform=LINUX, notices=True) -> Path:
    shutil.rmtree(FOLDER, ignore_errors=True)
    FOLDER.mkdir(parents=True)
    needed = BUILD / "requirements.txt"
    needed.write_text(run("uv", "export", "--frozen", "--no-default-groups", "--group", "catalyst", "--no-emit-project", "--no-hashes"))
    run("uv", "pip", "install", "--quiet", "--target", FOLDER / "lib", "-r", needed, *platform)
    shutil.rmtree(FOLDER / "lib" / "bin", ignore_errors=True)  # commands nobody runs there, and they name this computer's folders
    trim(FOLDER / "lib", notices)
    if platform:
        shutil.rmtree(BUILD / "ffmpeg", ignore_errors=True)
        run("uv", "pip", "install", "--quiet", "--target", BUILD / "ffmpeg", "--no-deps", FFMPEG, *NEWER_LINUX)
        (FOLDER / "bin").mkdir()
        [program] = (BUILD / "ffmpeg").glob("imageio_ffmpeg/binaries/ffmpeg-linux*")
        shutil.copy(program, FOLDER / "bin" / "ffmpeg")
    ignored = shutil.ignore_patterns("__pycache__", ".DS_Store")
    shutil.copytree(ROOT / "naanum", FOLDER / "naanum", ignore=ignored)
    shutil.copytree(ROOT / "samples", FOLDER / "samples", ignore=ignored)
    shutil.copy(ROOT / "deploy" / "main.py", FOLDER)
    return FOLDER


def pack() -> Path:
    FILE.unlink(missing_ok=True)
    with zipfile.ZipFile(FILE, "w", zipfile.ZIP_DEFLATED) as out:
        for path in sorted(FOLDER.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                out.write(path, path.relative_to(FOLDER))
    return FILE


if __name__ == "__main__":
    build(notices="--notices" in sys.argv)  # Catalyst refuses the library they need, so for now they are left out
    made = pack()
    size = sum(path.stat().st_size for path in FOLDER.rglob("*") if path.is_file())
    print(f"{made.relative_to(ROOT)}: {made.stat().st_size / 1e6:.0f} MB to upload, {size / 1e6:.0f} MB once unpacked", file=sys.stdout)
