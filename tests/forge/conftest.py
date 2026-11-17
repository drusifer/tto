"""Run the real validator image for the forge tests (make test-forge). Skips, never fails, when it cannot."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import urllib.request
import uuid

import pytest
from sdm import THROWAWAY_K3, UID


def _run(*args: str, timeout: float = 120) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)


def _engine() -> str | None:
    return shutil.which("podman") or shutil.which("docker")


@pytest.fixture(scope="session")
def validator_url():
    image = os.environ.get("TTO_VALIDATOR_IMAGE")
    if not image:
        pytest.skip("TTO_VALIDATOR_IMAGE is not set (run: make test-forge)")
    engine = _engine()
    if engine is None:
        pytest.skip("no container engine (podman or docker) on PATH")
    if _run(engine, "image", "inspect", image).returncode != 0:
        flags = ["--tls-verify=false"] if "podman" in engine else []
        pulled = _run(engine, "pull", *flags, image, timeout=300)
        if pulled.returncode != 0:
            pytest.skip(f"cannot pull {image}: {pulled.stderr.strip().splitlines()[-1:]}")
    name = f"tto-forge-{uuid.uuid4().hex[:8]}"
    started = _run(
        engine, "run", "-d", "--rm", "--name", name, "-p", "127.0.0.1::8080",
        "-e", "SECRET_STORE_BACKEND=memory",
        image, "gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1",
        "--worker-tmp-dir", "/tmp", "tag_validator.api.app:create_app()",
    )  # fmt: skip
    if started.returncode != 0:
        pytest.skip(f"cannot start {image}: {started.stderr.strip()[-200:]}")
    port = _run(engine, "port", name, "8080/tcp").stdout.split(":")[-1].strip()
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(url + "/healthz", timeout=1).read()
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("validator container did not become healthy")
        request = urllib.request.Request(
            url + "/api/v1/keys/import-csv", data=f"uid,k3\n{UID},{THROWAWAY_K3}\n".encode(), method="POST"
        )
        urllib.request.urlopen(request, timeout=5).read()
        yield {"url": url, "engine": engine, "name": name}
    finally:
        _run(engine, "rm", "-f", name)
