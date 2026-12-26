"""在一个进程里启动本机后端和 Streamlit。按 Ctrl+C 关闭两项服务。"""

import argparse
import os
import socket
import sys
import time
import webbrowser
from threading import Thread

import uvicorn

from app.config import API_PORT, ROOT, UI_PORT
from scripts.prepare_model import main as prepare_model


def available(port: int) -> bool:
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def open_when_ready(url: str):
    import requests

    for _ in range(80):
        try:
            if requests.get(url + "/_stcore/health", timeout=1).ok:
                webbrowser.open(url)
                return
        except requests.RequestException:
            pass
        time.sleep(0.4)


def main():
    args = argparse.ArgumentParser()
    args.add_argument(
        "--no-browser", action="store_true", help="只启动服务，不打开浏览器"
    )
    options = args.parse_args()
    os.chdir(ROOT)
    if API_PORT == UI_PORT or not all(available(port) for port in (API_PORT, UI_PORT)):
        raise SystemExit(
            "服务端口已占用，请检查已有服务，或在 .env 中更换 API_PORT 和 UI_PORT。"
        )
    prepare_model()
    server = uvicorn.Server(
        uvicorn.Config(
            "app.main:app",
            host="127.0.0.1",
            port=API_PORT,
            access_log=False,
            log_level="warning",
            timeout_graceful_shutdown=5,
        )
    )
    worker = Thread(target=server.run, name="fastapi", daemon=True)
    worker.start()
    try:
        print("正在加载本地知识库…", flush=True)
        while not server.started:
            if not worker.is_alive():
                raise SystemExit("后端未能启动，请检查上述错误信息。")
            time.sleep(0.3)
        url = f"http://127.0.0.1:{UI_PORT}"
        print(
            f"智能客服  {url}\n接口文档  http://127.0.0.1:{API_PORT}/docs", flush=True
        )
        if not options.no_browser:
            Thread(target=open_when_ready, args=(url,), daemon=True).start()
        from streamlit.web import cli

        sys.argv = [
            "streamlit",
            "run",
            "frontend/streamlit_app.py",
            "--server.address=127.0.0.1",
            f"--server.port={UI_PORT}",
            "--server.headless=true",
            "--server.fileWatcherType=none",
        ]
        cli.main()
    except KeyboardInterrupt:
        pass
    finally:
        server.should_exit = True
        worker.join(timeout=8)


if __name__ == "__main__":
    main()
