"""Run with .runtime/searxng-venv/bin/python scripts/test_searxng_local.py."""

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / ".runtime/searxng"))
os.environ.setdefault("SEARXNG_SETTINGS_PATH", str(ROOT / ".runtime/searxng-local.yml"))
os.chdir(ROOT / ".runtime/searxng")

from lxml.html import fromstring
from searx.engines.duckduckgo import response
from searx.exceptions import SearxEngineCaptchaException, SearxEngineResponseException

from scripts.searxng_local import DirectClientAddress


def parse(body):
    return response(
        SimpleNamespace(
            status_code=200,
            html=lambda: fromstring(body),
            search_params={"data": {"q": "fixture"}},
        )
    )


class DuckDuckGoParserTests(unittest.TestCase):
    def test_one_broken_block_preserves_other_valid_results(self):
        results = parse(
            '<div id="links"><div class="web-result">sin enlace</div><div class="web-result"><h2><a href="https://example.org/curso">Curso</a></h2></div></div>'
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, "https://example.org/curso")

    def test_result_anchor_can_be_outside_a_heading(self):
        results = parse(
            '<div id="links"><div class="web-result"><a class="result__a" href="https://example.org/curso">Curso</a></div></div>'
        )
        self.assertEqual(len(results), 1)

    def test_all_broken_blocks_are_an_explicit_provider_error(self):
        with self.assertRaises(SearxEngineResponseException):
            parse('<div id="links"><div class="web-result">sin enlace</div></div>')

    def test_captcha_stays_a_captcha(self):
        with self.assertRaises(SearxEngineCaptchaException):
            parse('<form id="challenge-form"></form>')

    def test_genuinely_empty_results_remain_empty(self):
        self.assertEqual(len(parse('<div id="links"></div>')), 0)


class DirectAddressTests(unittest.TestCase):
    def test_socket_address_overrides_forwarded_headers(self):
        environ = {
            "REMOTE_ADDR": "127.0.0.1",
            "HTTP_X_REAL_IP": "203.0.113.8",
            "HTTP_X_FORWARDED_FOR": "203.0.113.9",
        }
        observed = {}
        middleware = DirectClientAddress(lambda env, start: observed.update(env) or [])
        middleware(environ, None)
        self.assertEqual(observed["HTTP_X_REAL_IP"], "127.0.0.1")
        self.assertNotIn("HTTP_X_FORWARDED_FOR", observed)


if __name__ == "__main__":
    unittest.main()
