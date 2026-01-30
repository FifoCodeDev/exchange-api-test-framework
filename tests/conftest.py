import time
import socket
import subprocess
import sys
import requests
import pytest

def wait_port(host: str, port: int, timeout: float = 10.0) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.1)
    return False

@pytest.fixture(scope="session", autouse=True)
def server():
    host, port = "127.0.0.1", 8000

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", host, "--port", str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    if not wait_port(host, port, timeout=12.0):
        proc.terminate()
        raise RuntimeError("server did not start")

    for _ in range(50):
        try:
            r = requests.get(f"http://{host}:{port}/health", timeout=1.0)
            if r.ok:
                break
        except Exception:
            time.sleep(0.1)

    yield
    proc.terminate()
