import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("catalyst_build", Path(__file__).parent.parent / "deploy" / "catalyst.py")
catalyst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalyst)


def test_the_upload_leaves_out_the_programs_that_only_make_things_faster(tmp_path):
    for name in ("uvloop/loop.so", "httptools/parser/parser.so", "watchfiles/_rust_notify.abi3.so", "yaml/_yaml.so", "_yaml/__init__.py", "uvloop-0.24.0.dist-info/RECORD",
                 "websockets/speedups.so", "websockets/server.py", "charset_normalizer/md.so", "charset_normalizer/md.py", "pydantic_core/_pydantic_core.so", "_cffi_backend.so"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("x")
    catalyst.trim(tmp_path)
    assert sorted(str(path.relative_to(tmp_path)) for path in tmp_path.rglob("*") if path.is_file()) == [
        "_cffi_backend.so", "charset_normalizer/md.py", "pydantic_core/_pydantic_core.so", "websockets/server.py"]


def test_an_upload_without_notifications_has_no_sealing_library(tmp_path):
    for name in ("cryptography/hazmat/_rust.abi3.so", "cffi/api.py", "_cffi_backend.so", "pycparser/lexer.py", "pydantic_core/_pydantic_core.so"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("x")
    catalyst.trim(tmp_path, notices=False)
    assert [str(path.relative_to(tmp_path)) for path in tmp_path.rglob("*") if path.is_file()] == ["pydantic_core/_pydantic_core.so"]
