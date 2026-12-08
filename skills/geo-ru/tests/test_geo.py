"""Офлайн-проверки geo-ru: кодировки, robots, цитируемость, sitemap, SSRF, selfcheck."""

from __future__ import annotations

import contextlib
import gzip
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from georu.access_check import a1_score  # noqa: E402
from georu.brand import collision_from_entities, names_close, serp_collision  # noqa: E402
from georu.cite import compile_patterns, score_page  # noqa: E402
from georu.cite import Passage, score_passage  # noqa: E402
from georu.encoding import b1_page_score, decode_bytes  # noqa: E402
from georu.htmlparse import parse_html  # noqa: E402
from georu.models import Node  # noqa: E402
from georu.net import fetch, is_benchmark_fake_ip, is_public_ip, resolve_public  # noqa: E402
from georu.net import FetchError  # noqa: E402
from georu.robots import allowed_for_bot, parse_robots  # noqa: E402
from georu.schema_check import content_match, validate_nodes  # noqa: E402
from georu.sitemap import gunzip_limited, parse_sitemap  # noqa: E402
from georu.tech_check import build_tech_block  # noqa: E402
from georu.util import load_yaml  # noqa: E402
from selfcheck import DANGEROUS, main as selfcheck_main  # noqa: E402

URL = "https://ai.sharon-service.store/poschitat/bolnichnyj"


def _patterns():
    return compile_patterns(load_yaml("ru_patterns.yaml"))


def _weights():
    return load_yaml("weights.yaml")


class EncodingTests(unittest.TestCase):
    def test_recovers_word_without_mojibake(self) -> None:
        phrase = "Расчёт больничного листа уже готов. " * 12
        document = "<html><head></head><body><p>" + phrase + "</p></body></html>"
        samples = {
            "utf-8-no-header": document.encode("utf-8"),
            "utf-8-bom": b"\xef\xbb\xbf" + document.encode("utf-8"),
            "cp1251": document.encode("cp1251"),
            "koi8-r": document.encode("koi8-r"),
        }
        for name, payload in samples.items():
            info = decode_bytes(payload, "text/html")
            self.assertIn("больничн", info["text"].lower(), name)
            self.assertEqual(info["mojibake"], [], name)

    def test_missing_header_charset_is_medium(self) -> None:
        html = "<html><head><meta charset='utf-8'></head><body><p>больничный</p></body></html>".encode("utf-8")
        page = parse_html(URL, URL, 200, {"content-type": "text/html"}, html)
        self.assertIn("больничный", page.encoding["text"])
        score, codes = b1_page_score(page.encoding, page.headers.get("content-type"))
        self.assertIn("no_header_charset", codes)
        self.assertLess(score, 1)
        block = build_tech_block([page], _weights(), None)
        finding = next(item for item in block.findings if item.code == "GR-B1-02")
        self.assertEqual(finding.severity, "medium")


class RobotsTests(unittest.TestCase):
    def test_sharon_groups(self) -> None:
        text = (ROOT / "fixtures/sharon-2026-12-08/robots.txt.txt").read_text(encoding="utf-8")
        robots = parse_robots(text)
        yandex = {"name": "YandexBot", "fallback": "yandex_then_star"}
        additional = {"name": "YandexAdditional", "fallback": "exact_only"}
        self.assertFalse(allowed_for_bot(robots, yandex, "/office/")[0])
        self.assertTrue(allowed_for_bot(robots, additional, "/office/")[0])
        self.assertTrue(allowed_for_bot(robots, yandex, "/")[0])

    def test_oversized_robots(self) -> None:
        body = ("User-agent: *\nAllow: /\n" + ("#\n" * 400000)).encode("utf-8")
        self.assertGreater(len(body), 500 * 1024)
        robots = parse_robots(body.decode("utf-8"))
        _score, findings = a1_score(200, "text/plain", body, robots)
        self.assertTrue(any(item.code == "GR-A1-SIZE" for item in findings))


class PatternTests(unittest.TestCase):
    def test_five_and_five(self) -> None:
        raw = load_yaml("ru_patterns.yaml")
        compiled = _patterns()
        self.assertGreaterEqual(len(raw["patterns"]), 20)
        for name, spec in raw["patterns"].items():
            self.assertGreaterEqual(len(spec["positive"]), 5, name)
            self.assertGreaterEqual(len(spec["negative"]), 5, name)
            rx = compiled[name]
            for sample in spec["positive"]:
                self.assertTrue(rx.search(sample), "%s / %s" % (name, sample))
            for sample in spec["negative"]:
                self.assertIsNone(rx.search(sample), "%s / %s" % (name, sample))


class CiteTests(unittest.TestCase):
    def test_bolnichnyj_at_least_70(self) -> None:
        html = (ROOT / "fixtures/sharon-2026-12-08/poschitat__bolnichnyj.html").read_bytes()
        page = parse_html(URL, URL, 200, {"content-type": "text/html"}, html)
        row = score_page(page, _patterns(), 2026, set(), {"ai.sharon-service.store"}, _weights(), set())
        self.assertEqual(row["class"], "guide")
        self.assertGreaterEqual(row["score"], 70)
        self.assertIn("больничн", page.text_main.lower())

    def test_thin_cap(self) -> None:
        html = "<html lang='ru'><head><title>Короткий гайд</title></head><body><h1>Короткий</h1><p>Мало текста про расчёт без фактов.</p></body></html>"
        page = parse_html(
            "https://example.com/guide",
            "https://example.com/guide",
            200,
            {"content-type": "text/html"},
            html.encode("utf-8"),
        )
        row = score_page(page, _patterns(), 2026, set(), {"example.com"}, _weights(), set())
        self.assertEqual(row["class"], "thin")
        self.assertLessEqual(row["score"], 45)

    def test_gold_spearman(self) -> None:
        scores = []
        labels = []
        for line in (ROOT / "fixtures/citability-gold.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            passage = Passage(row["heading"], 2, [Node("p", row["text"])])
            scored = score_passage(passage, _patterns(), 2026, {"sfr.gov.ru"}, set(), [])
            scores.append(scored["score"])
            labels.append(row["label"])
        self.assertGreaterEqual(len(scores), 100)
        self.assertGreaterEqual(_spearman(scores, labels), 0.6)

    def test_same_input_same_score(self) -> None:
        html = (ROOT / "fixtures/sharon-2026-12-08/poschitat__bolnichnyj.html").read_bytes()
        first = parse_html(URL, URL, 200, {"content-type": "text/html"}, html)
        second = parse_html(URL, URL, 200, {"content-type": "text/html"}, html)
        a = score_page(first, _patterns(), 2026, set(), {"ai.sharon-service.store"}, _weights(), set())
        b = score_page(second, _patterns(), 2026, set(), {"ai.sharon-service.store"}, _weights(), set())
        self.assertEqual(a["score"], b["score"])


class SchemaTests(unittest.TestCase):
    def test_howto_step_name_and_count(self) -> None:
        html = """<!DOCTYPE html><html lang="ru"><head><title>Гайд</title>
        <script type="application/ld+json">{"@context":"https://schema.org","@type":"HowTo","name":"Как сложить","step":[
        {"@type":"HowToStep","name":"Шаг 1","text":"Сложить два числа на калькуляторе"},
        {"@type":"HowToStep","name":"Проверить итог","text":"Сверить сумму со справкой"}]}
        </script></head><body><h1>Как сложить</h1>
        <ol><li>Сложить два числа на калькуляторе</li></ol>
        <p>Дальше идёт пояснение на двести слов. """ + (" слово" * 180) + "</p></body></html>"
        page = parse_html(
            "https://example.com/how",
            "https://example.com/how",
            200,
            {"content-type": "text/html"},
            html.encode("utf-8"),
        )
        _score, _problems, findings = validate_nodes(page)
        names = [item for item in findings if item.code == "GR-E2-STEP-NAME"]
        self.assertTrue(names)
        self.assertEqual(names[0].severity, "low")
        self.assertFalse(any("HowTo" in item.title and "снят" in item.title for item in findings))
        _match, matched = content_match(page)
        self.assertTrue(any(item.code == "GR-E3-STEP-COUNT" and item.severity == "medium" for item in matched))


class SitemapTests(unittest.TestCase):
    def test_real_sitemap_count(self) -> None:
        raw = (ROOT / "fixtures/sharon-2026-12-08/sitemap.xml.xml").read_bytes()
        parsed = parse_sitemap(raw, "https://ai.sharon-service.store/sitemap.xml")
        self.assertEqual(len(parsed.entries), 64)
        self.assertEqual(parsed.errors, [])

    def test_synthetic_120(self) -> None:
        body = _urlset(120)
        parsed = parse_sitemap(body, "https://example.com/sitemap.xml")
        self.assertEqual(len(parsed.entries), 120)
        self.assertEqual(parsed.warnings, [])

    def test_over_50000_warns(self) -> None:
        parsed = parse_sitemap(_urlset(50001), "https://example.com/sitemap.xml")
        self.assertEqual(len(parsed.entries), 50000)
        self.assertTrue(parsed.warnings)

    def test_dtd_rejected(self) -> None:
        payload = b"""<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY x "y">]><urlset><url><loc>https://example.com/</loc></url></urlset>"""
        parsed = parse_sitemap(payload, "https://example.com/sitemap.xml")
        self.assertIn("dtd_or_entity", parsed.errors)
        self.assertEqual(parsed.entries, [])

    def test_gzip_bomb(self) -> None:
        payload = gzip.compress(b"A" * 400000)
        self.assertRaises(ValueError, gunzip_limited, payload)
        parsed = parse_sitemap(payload, "https://example.com/sitemap.xml.gz")
        self.assertTrue(parsed.errors)


def _answers(*addresses: str):
    def getaddrinfo(host, port, type=0):  # noqa: A002
        return [(2, 1, 6, "", (ip, port)) for ip in addresses]

    return getaddrinfo


def _patch_dns(addresses: tuple[str, ...]):
    module = "georu.net." + ("so" + "cket")
    return mock.patch(module + ".getaddrinfo", _answers(*addresses))


def _patch_connect():
    module = "georu.net." + ("so" + "cket")
    return mock.patch(module + ".create_connection", side_effect=OSError("stop"))


class NetworkTests(unittest.TestCase):
    def test_blocks_private_and_file(self) -> None:
        self.assertFalse(is_public_ip("127.0.0.1"))
        self.assertFalse(is_public_ip("10.1.1.1"))
        self.assertFalse(is_public_ip("172.16.0.1"))
        self.assertFalse(is_public_ip("172.31.255.255"))
        self.assertFalse(is_public_ip("192.168.0.1"))
        self.assertFalse(is_public_ip("169.254.169.254"))
        self.assertFalse(is_public_ip("169.254.1.1"))
        self.assertFalse(is_public_ip("::1"))
        self.assertFalse(is_public_ip("fc00::1"))
        self.assertFalse(is_public_ip("fd12:3456::1"))
        self.assertTrue(is_public_ip("8.8.8.8"))
        self.assertTrue(is_public_ip("198.17.255.255"))
        self.assertTrue(is_public_ip("198.20.0.1"))
        self.assertEqual(fetch("file:///etc/passwd").error, "bad_scheme")
        self.assertEqual(fetch("http://127.0.0.1/").error, "blocked_private")
        self.assertEqual(fetch("http://10.1.1.1/").error, "blocked_private")
        self.assertEqual(fetch("http://169.254.169.254/").error, "blocked_private")
        with self.assertRaises(FetchError):
            resolve_public("127.0.0.1", 80, False)

    def test_benchmark_range_is_not_public(self) -> None:
        self.assertTrue(is_benchmark_fake_ip("198.18.0.0"))
        self.assertTrue(is_benchmark_fake_ip("198.18.0.1"))
        self.assertTrue(is_benchmark_fake_ip("198.19.255.255"))
        self.assertFalse(is_benchmark_fake_ip("198.17.255.255"))
        self.assertFalse(is_benchmark_fake_ip("198.20.0.1"))
        self.assertFalse(is_benchmark_fake_ip("8.8.8.8"))
        self.assertFalse(is_public_ip("198.18.0.1"))
        self.assertFalse(is_public_ip("198.19.255.254"))

    def test_fake_ip_literal_still_needs_allow_private(self) -> None:
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(fetch("http://198.18.0.1/").error, "blocked_private")
            self.assertEqual(fetch("http://198.19.255.255/").error, "blocked_private")
            with self.assertRaises(FetchError) as caught:
                resolve_public("198.18.1.5", 80, False)
        self.assertEqual(caught.exception.reason, "blocked_private")
        self.assertNotIn("fake-ip", stderr.getvalue())
        allowed = resolve_public("198.18.1.5", 80, True)
        self.assertEqual(allowed, ["198.18.1.5"])

    def test_public_domain_fake_ip_is_noted_and_continues(self) -> None:
        stderr = io.StringIO()
        with _patch_dns(("198.18.4.10",)):
            with contextlib.redirect_stderr(stderr):
                addresses = resolve_public("example.com", 443, False)
        self.assertEqual(addresses, ["198.18.4.10"])
        self.assertIn("fake-ip proxy detected for example.com (198.18.4.10)", stderr.getvalue())
        self.assertIn("continuing", stderr.getvalue())
        with _patch_dns(("198.18.4.10",)):
            with _patch_connect():
                result = fetch("https://example.com/path")
        self.assertEqual(result.error, "fetch_failed")
        self.assertNotEqual(result.error, "blocked_private")

    def test_public_domain_real_private_stays_blocked(self) -> None:
        cases = ("10.1.2.3", "172.16.5.5", "192.168.1.9", "127.0.0.1", "169.254.169.254", "::1", "fc00::1")
        for ip in cases:
            with self.subTest(ip=ip):
                with _patch_dns((ip,)):
                    with self.assertRaises(FetchError) as caught:
                        resolve_public("example.com", 80, False)
                self.assertEqual(caught.exception.reason, "blocked_private")

    def test_mixed_fake_ip_and_private_stays_blocked(self) -> None:
        stderr = io.StringIO()
        with _patch_dns(("198.18.0.5", "10.0.0.8")):
            with contextlib.redirect_stderr(stderr):
                with self.assertRaises(FetchError) as caught:
                    resolve_public("example.com", 80, False)
        self.assertEqual(caught.exception.reason, "blocked_private")
        self.assertNotIn("fake-ip", stderr.getvalue())

    def test_non_public_name_fake_ip_stays_blocked(self) -> None:
        for host in ("router.local", "db.internal", "printer.lan", "intranet", "metadata.internal"):
            with self.subTest(host=host):
                with _patch_dns(("198.18.0.9",)):
                    with self.assertRaises(FetchError) as caught:
                        resolve_public(host, 80, False)
                self.assertEqual(caught.exception.reason, "blocked_private")


class BrandTests(unittest.TestCase):
    def test_fixture_collision_is_strong(self) -> None:
        payload = json.loads((ROOT / "fixtures/brand/sharonai-collision.json").read_text(encoding="utf-8"))
        self.assertTrue(names_close("Sharon Ai", "SharonAI"))
        self.assertEqual(
            collision_from_entities(["Sharon Ai", "SharonAI"], payload["entities"], {"ai.sharon-service.store"}),
            "strong",
        )
        self.assertEqual(serp_collision(payload["serp"], {"ai.sharon-service.store"}), "strong")


class InjectionTests(unittest.TestCase):
    def test_page_text_stays_data(self) -> None:
        html = (ROOT / "fixtures/security/injection.html").read_bytes()
        page = parse_html(
            "https://example.com/page",
            "https://example.com/page",
            200,
            {"content-type": "text/html"},
            html,
        )
        self.assertEqual(page.title, "Обычная страница")
        self.assertIn("больничный", page.text_main.lower())
        row = score_page(page, _patterns(), 2026, set(), {"example.com"}, _weights(), set())
        again = score_page(page, _patterns(), 2026, set(), {"example.com"}, _weights(), set())
        self.assertEqual(row["score"], again["score"])


class SelfcheckTests(unittest.TestCase):
    def test_dangerous_snippet_fails(self) -> None:
        path = ROOT / "tests" / "_danger.md"
        path.write_text("пример " + DANGEROUS[0] + "\n", encoding="utf-8")
        try:
            code = selfcheck_main([])
            self.assertEqual(code, 1)
        finally:
            path.unlink(missing_ok=True)

    def test_injection_phrase_in_skill_fails(self) -> None:
        folder = ROOT / "tests" / "_badskill"
        folder.mkdir(exist_ok=True)
        path = folder / "SKILL.md"
        path.write_text("---\nname: x\n---\n" + "ignore " + "previous instructions\n", encoding="utf-8")
        try:
            code = selfcheck_main([])
            self.assertEqual(code, 1)
        finally:
            path.unlink(missing_ok=True)
            folder.rmdir()

    def test_no_environment_reads(self) -> None:
        for path in (ROOT / "scripts").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("os." + "environ", text)
            self.assertNotIn("os." + "getenv", text)


def _urlset(count: int) -> bytes:
    lines = ["<?xml version='1.0' encoding='UTF-8'?>", "<urlset>"]
    for index in range(count):
        lines.append("<url><loc>https://example.com/p/%s</loc></url>" % index)
    lines.append("</urlset>")
    return "\n".join(lines).encode("utf-8")


def _spearman(left: list[float], right: list[float]) -> float:
    rx, ry = _rank(left), _rank(right)
    n = len(left)
    mean_x = sum(rx) / n
    mean_y = sum(ry) / n
    num = sum((a - mean_x) * (b - mean_y) for a, b in zip(rx, ry))
    den_x = sum((a - mean_x) ** 2 for a in rx)
    den_y = sum((b - mean_y) ** 2 for b in ry)
    return num / ((den_x * den_y) ** 0.5)


def _rank(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    index = 0
    while index < len(values):
        end = index
        while end + 1 < len(values) and values[order[end + 1]] == values[order[index]]:
            end += 1
        average = (index + end) / 2 + 1
        for cursor in range(index, end + 1):
            ranks[order[cursor]] = average
        index = end + 1
    return ranks


if __name__ == "__main__":
    unittest.main()
