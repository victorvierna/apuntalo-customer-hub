import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modules.models import gohan
from modules.models.gohan import Gohan


class GohanTest(unittest.TestCase):
    def test_sends_the_prompt_and_returns_the_text(self):
        with patch("urllib.request.urlopen", return_value=io.BytesIO(b'{"text": "Hola"}')) as urlopen:
            reply = Gohan("https://example.test/v1/generate", "secret").generate("sistema", "pregunta")
        self.assertEqual(reply, "Hola")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer secret")
        self.assertEqual(
            json.loads(request.data),
            {"system": "sistema", "input": "pregunta", "max_tokens": gohan.MAX_TOKENS},
        )

    def test_reads_the_settings_from_the_env_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "apis.env"
            path.write_text('VICTOR_LLM_URL="https://file.test"\nVICTOR_LLM_API_KEY=k\n')
            with patch.object(gohan, "ENV_FILE", path), patch.dict(os.environ, {}, clear=True):
                self.assertEqual(Gohan()._url, "https://file.test")

    def test_says_which_setting_is_missing(self):
        with patch.object(gohan, "ENV_FILE", Path("/no/existe")), patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "VICTOR_LLM_URL"):
                Gohan()


if __name__ == "__main__":
    unittest.main()
