from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

from streamlit.web import bootstrap


DEFAULT_PORT = 8501
MAX_PORT_ATTEMPTS = 10


def project_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def reserve_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def pick_preferred_port(start_port: int = DEFAULT_PORT, attempts: int = MAX_PORT_ATTEMPTS) -> int:
    for port in range(start_port, start_port + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue

    return reserve_local_port()


def main() -> None:
    base_dir = project_root()
    app_path = base_dir / "app.py"
    if not app_path.exists():
        raise FileNotFoundError(f"No se encontro la aplicacion Streamlit en {app_path}")

    os.chdir(base_dir)

    port = pick_preferred_port()

    os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    os.environ.setdefault("STREAMLIT_GLOBAL_DEVELOPMENT_MODE", "false")
    os.environ.setdefault("STREAMLIT_SERVER_HEADLESS", "false")
    os.environ.setdefault("STREAMLIT_SERVER_ADDRESS", "127.0.0.1")

    flag_options = {
        "global_developmentMode": False,
        "server_headless": False,
        "server_address": "127.0.0.1",
        "server_port": port,
        "browser_gatherUsageStats": False,
        "browser_serverAddress": "127.0.0.1",
    }

    bootstrap.load_config_options(flag_options)

    bootstrap.run(
        str(app_path),
        False,
        [],
        flag_options,
    )


if __name__ == "__main__":
    main()
