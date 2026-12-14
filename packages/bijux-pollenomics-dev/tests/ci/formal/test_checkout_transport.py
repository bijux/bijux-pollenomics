"""Exercise the Git HTTP transport used by formal checkouts."""

import os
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
