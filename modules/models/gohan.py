"""Client for the Qwen 4 32B MoE on Victor's inference server.

The API takes a system prompt and one input text, and returns only text: no
token probabilities, and neither temperature nor seed can be set.
"""

import json
import os
import urllib.request
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[2] / "env" / "apis.env"
MAX_TOKENS = 400
"""The one used in the benchmark. The API fails (502) if the reply does not fit."""
TIMEOUT_S = 60


class Gohan:
    name = "qwen4-32b-moe"

    def __init__(self, url: str | None = None, api_key: str | None = None):
        self._url = url or _setting("VICTOR_LLM_URL")
        self._api_key = api_key or _setting("VICTOR_LLM_API_KEY")

    def generate(self, system: str, text: str) -> str:
        """The model's reply. Raises ``OSError`` if the server fails or does not answer."""
        request = urllib.request.Request(
            self._url,
            json.dumps({"system": system, "input": text, "max_tokens": MAX_TOKENS}).encode(),
            {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return json.load(response)["text"]


def _setting(name: str) -> str:
    """An environment variable or, if it is not set, its line in ``env/apis.env``."""
    if value := os.environ.get(name):
        return value
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name and value.strip():
                return value.strip().strip('"')
    raise RuntimeError(f"{name} is missing (environment variable or env/apis.env).")
