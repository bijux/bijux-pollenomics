"""Exercise the Git HTTP transport used by formal checkouts."""

import os
from pathlib import Path
import subprocess


def test_git_http_stall_is_refused() -> None:
    """A stalled HTTP fetch must return so checkout can retry it."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    import time

    class StalledResponse(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header(
                "Content-Type", "application/x-git-upload-pack-advertisement"
            )
            self.send_header("Content-Length", "1024")
            self.end_headers()
            self.wfile.flush()
            time.sleep(6)

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), StalledResponse)
    server.daemon_threads = True
    Thread(target=server.serve_forever, daemon=True).start()
    env = os.environ.copy()
    env.update(
        GIT_HTTP_LOW_SPEED_LIMIT="1024",
        GIT_HTTP_LOW_SPEED_TIME="2",
        GIT_TERMINAL_PROMPT="0",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        NO_PROXY="127.0.0.1",
        no_proxy="127.0.0.1",
        LC_ALL="C",
    )
    try:
        result = subprocess.run(
            ["git", "ls-remote", f"http://127.0.0.1:{server.server_port}/repo"],
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert result.returncode != 0
        assert "Operation too slow" in result.stderr
    finally:
        server.shutdown()
        server.server_close()


def _fixture_git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    ).stdout


def test_sparse_filter_missing_object_detection(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    _fixture_git(source, "init", "-q")
    _fixture_git(source, "config", "user.name", "Bijux test")
    _fixture_git(source, "config", "user.email", "test@bijux.invalid")
    (source / "included").mkdir()
    (source / "excluded").mkdir()
    (source / "included" / "small.txt").write_text("small\n")
    (source / "excluded" / "large.bin").write_bytes(b"x" * 8192)
    _fixture_git(source, "add", "included/small.txt", "excluded/large.bin")
    _fixture_git(source, "commit", "-q", "-m", "test: create checkout fixture")
    origin = tmp_path / "origin.git"
    _fixture_git(tmp_path, "clone", "--bare", "-q", str(source), str(origin))
    _fixture_git(origin, "config", "uploadpack.allowFilter", "true")
    for limit, expect_missing in (("2k", True), ("100m", False)):
        checkout = tmp_path / f"checkout-{limit}"
        _fixture_git(
            tmp_path,
            "clone",
            "-q",
            "--no-checkout",
            f"--filter=blob:limit={limit}",
            origin.as_uri(),
            str(checkout),
        )
        _fixture_git(checkout, "sparse-checkout", "init", "--no-cone")
        (checkout / ".git/info/sparse-checkout").write_text("/*\n!/excluded/\n")
        _fixture_git(checkout, "checkout", "-q")
        inventory = _fixture_git(
            checkout, "rev-list", "--objects", "--missing=print", "HEAD"
        )
        assert (
            any(line.startswith("?") for line in inventory.splitlines())
            is expect_missing
        )
        assert (checkout / "included/small.txt").is_file()
        assert not (checkout / "excluded/large.bin").exists()
