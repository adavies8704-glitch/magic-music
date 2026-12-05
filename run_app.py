import os
import socket
import sys
import threading
import time
import webbrowser


def _base() -> str:
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def _free_port(start: int = 8501) -> int:
    for port in range(start, start + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start


def _open_browser(url: str) -> None:
    time.sleep(4)
    try:
        webbrowser.open(url)
    except Exception:
        pass


def main() -> None:
    base = _base()
    os.environ["PATH"] = base + os.pathsep + os.environ.get("PATH", "")
    app = os.path.join(base, "app.py")
    port = _free_port()
    url = f"http://localhost:{port}"
    threading.Thread(target=_open_browser, args=(url,), daemon=True).start()
    sys.argv = [
        "streamlit", "run", app,
        "--server.headless=true",
        f"--server.port={port}",
        "--global.developmentMode=false",
        "--browser.gatherUsageStats=false",
    ]
    from streamlit.web import cli as stcli

    stcli.main()


if __name__ == "__main__":
    main()