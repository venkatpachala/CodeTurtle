import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from config import settings
from core.gateway.providers import ollama_provider


@pytest.mark.parametrize("base_url", [
    "http://codeturtle.invalid:11434",
    "https://localhost.invalid",
    "http://127.0.0.1:11434@codeturtle.invalid",
    "http://127.0.0.1:99999",
    "file:///tmp/response",
])
def test_local_only_rejects_non_loopback_or_invalid_endpoints(monkeypatch, base_url):
    monkeypatch.setattr(settings, "ollama_local_only", True)
    monkeypatch.setattr(settings, "ollama_base_url", base_url)
    with pytest.raises(ValueError, match="Ollama"):
        ollama_provider.prepare("synthetic prompt")


def test_local_only_opts_out_of_proxy_redirect_and_sdk_credential(monkeypatch):
    monkeypatch.setattr(settings, "ollama_local_only", True)
    monkeypatch.setattr(settings, "ollama_base_url", "http://localhost:12345")
    monkeypatch.setenv("OLLAMA_API_KEY", "simulated-ignored-key")
    call = ollama_provider.prepare("synthetic prompt")
    for client in (call.llm._client._client, call.llm._async_client._client):
        assert str(client.base_url) == "http://127.0.0.1:12345"
        assert not client.trust_env
        assert not client.follow_redirects
        assert "authorization" not in client.headers


def test_inventory_uses_configured_origin_and_never_calls_generation(monkeypatch):
    import httpx

    monkeypatch.setattr(settings, "ollama_base_url", "http://127.0.0.1:12345")
    make_client = httpx.Client

    def handle(request):
        assert request.method == "GET"
        assert str(request.url) == "http://127.0.0.1:12345/api/tags"
        assert "Authorization" not in request.headers
        return httpx.Response(200, json={"models": [{"name": "b:latest"}, {"model": "a:7b"}, {"name": "a:7b"}]})

    def client(**kwargs):
        assert kwargs["follow_redirects"] is False
        assert kwargs["trust_env"] is False
        return make_client(transport=httpx.MockTransport(handle), **kwargs)

    monkeypatch.setattr(httpx, "Client", client)
    assert ollama_provider.list_models() == ["a:7b", "b:latest"]


def test_public_doctor_ignores_repository_dotenv(tmp_path):
    (tmp_path / ".env").write_text(
        "LLM_BACKEND=openai\nOPENAI_API_KEY=synthetic-dotenv-token\n"
        "OLLAMA_BASE_URL=http://codeturtle.invalid\n",
        encoding="utf-8",
    )
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
        "CODETURTLE_HOME": str(tmp_path / "user"),
    }
    process = subprocess.run([sys.executable, "-m", "cli.main", "doctor"], cwd=tmp_path,
                             env=env, capture_output=True, text=True, timeout=20)
    assert process.returncode == 0, process.stderr
    doctor = json.loads(process.stdout)
    assert doctor["provider"] == "ollama"
    assert doctor["openai_credential_available"] is False
    assert "synthetic-dotenv-token" not in process.stdout + process.stderr


def test_openai_redirect_handler_refuses_redirected_request():
    from core.gateway.providers.openai_provider import _DoNotRedirect

    assert _DoNotRedirect().redirect_request(None, None, 307, None, {}, "https://example.invalid") is None
