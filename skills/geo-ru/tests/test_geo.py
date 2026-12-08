"""Офлайн-проверки geo-ru: кодировки, robots, цитируемость, sitemap, SSRF, selfcheck."""

from __future__ import annotations

import contextlib
import gzip
import io
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from georu.access_check import a1_score, assess_indexnow, build_access_block  # noqa: E402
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
from georu.score import score_block  # noqa: E402
from georu.sitemap import gunzip_limited, parse_sitemap  # noqa: E402
from georu.tech_check import build_tech_block  # noqa: E402
from georu.util import load_yaml  # noqa: E402
from selfcheck import DANGEROUS, main as selfcheck_main  # noqa: E402

URL = "https://ai.sharon-service.store/poschitat/bolnichnyj"


def _patterns():
    return compile_patterns(load_yaml("ru_patterns.yaml"))


def _weights():
    return load_yaml("weights.yaml")


def _html_page(html: str, headers: dict[str, str] | None = None):
    base = {"content-type": "text/html; charset=utf-8"}
    if headers:
        base.update(headers)
    return parse_html("https://example.com/", "https://example.com/", 200, base, html.encode("utf-8"))


KEY = "d56d8c99204d9d9446311bfadead160f"


def _plain(status: int, body: str, content_type: str = "text/plain; charset=utf-8"):
    return SimpleNamespace(status=status, headers={"content-type": content_type}, body=body.encode("utf-8"), error=None)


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


class IndexNowTests(unittest.TestCase):
    def test_missing_key_is_informational(self) -> None:
        called = []

        def fetch(url: str):
            called.append(url)
            return _plain(200, KEY)

        result = assess_indexnow(
            "https://example.com/",
            robots_text="User-agent: *\nAllow: /\n",
            llms_text="# Сайт\n",
            pages=[_html_page("<html><body><p>На странице нет ключа.</p></body></html>")],
            fetch=fetch,
        )
        self.assertEqual(called, [])
        self.assertIsNone(result.score)
        self.assertEqual(result.status, "unverified")
        self.assertEqual(result.findings[0].severity, "info")
        self.assertIn("не удалось проверить автоматически", result.findings[0].detail)
        unknown = _access_block(result)
        failed = _access_block(
            assess_indexnow(
                "https://example.com/",
                cli_key=KEY,
                fetch=lambda url: _plain(404, "no"),
            )
        )
        score_block(unknown)
        score_block(failed)
        a6 = next(item for item in unknown.checks if item.id == "A6")
        self.assertEqual(a6.status, "unverified")
        self.assertGreater(unknown.score, failed.score)

    def test_root_key_file_from_robots_or_flag(self) -> None:
        robots = "User-agent: *\nAllow: /\n# https://example.com/%s.txt\n" % KEY

        def fetch(url: str):
            self.assertEqual(url, "https://example.com/%s.txt" % KEY)
            return _plain(200, KEY + "\n")

        from_robots = assess_indexnow("https://example.com/page", robots_text=robots, fetch=fetch)
        self.assertEqual(from_robots.score, 1.0)
        self.assertEqual(from_robots.findings, [])
        from_flag = assess_indexnow("https://example.com/", cli_key=KEY, fetch=fetch)
        self.assertEqual(from_flag.score, 1.0)
        meta = "<html><head><meta name='indexnow' content='%s'></head><body></body></html>" % KEY
        from_meta = assess_indexnow("https://example.com/", pages=[_html_page(meta)], fetch=fetch)
        self.assertEqual(from_meta.score, 1.0)

    def test_declared_key_with_wrong_file_is_a_penalty(self) -> None:
        result = assess_indexnow(
            "https://example.com/",
            llms_text="IndexNow: https://example.com/%s.txt\n" % KEY,
            fetch=lambda url: _plain(200, "other-key", "text/html"),
        )
        self.assertEqual(result.score, 0.0)
        self.assertEqual(result.findings[0].code, "GR-A6-INDEXNOW")
        self.assertEqual(result.findings[0].severity, "low")


class HeaderTests(unittest.TestCase):
    def _b6(self, extra: dict[str, str]):
        headers = {
            "strict-transport-security": "max-age=31536000",
            "x-content-type-options": "nosniff",
            "x-frame-options": "SAMEORIGIN",
            "referrer-policy": "strict-origin-when-cross-origin",
        }
        headers.update(extra)
        page = _html_page("<html><body><p>текст</p></body></html>", headers)
        block = build_tech_block([page], _weights(), True)
        check = next(item for item in block.checks if item.id == "B6")
        findings = [item for item in block.findings if item.code == "GR-B6-HEADERS"]
        return check, findings

    def test_report_only_csp_gets_partial_credit(self) -> None:
        full, full_findings = self._b6({"content-security-policy": "default-src 'self'"})
        report, report_findings = self._b6({"content-security-policy-report-only": "default-src 'self'"})
        missing, _missing_findings = self._b6({})
        self.assertEqual(full.score, 1.0)
        self.assertEqual(full_findings, [])
        self.assertGreater(report.score, missing.score)
        self.assertLess(report.score, full.score)
        self.assertIn("report-only", report_findings[0].detail)
        self.assertIn("enforcing", report_findings[0].detail)


def _access_block(indexnow):
    robots = parse_robots("User-agent: *\nAllow: /\n")
    return build_access_block(
        robots_status=200,
        robots_type="text/plain",
        robots_body=b"User-agent: *\nAllow: /\n",
        robots=robots,
        bots=[],
        entries=[],
        weights=_weights(),
        policy="visible",
        llms_status=200,
        indexnow=indexnow,
        sitemap_notes=[],
        orphan_count=0,
        missing_inbound=0,
    )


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

    def test_step_count_uses_matching_list_not_the_longest(self) -> None:
        html = """<!DOCTYPE html><html lang="ru"><head><title>Гайд</title>
        <script type="application/ld+json">{"@context":"https://schema.org","@type":"HowTo","name":"Как сложить","step":[
        {"@type":"HowToStep","name":"Сложить числа","text":"Сложить два числа на калькуляторе"},
        {"@type":"HowToStep","name":"Проверить итог","text":"Сверить сумму со справкой"}]}
        </script></head><body><h1>Как сложить</h1>
        <ol><li>Сложить два числа на калькуляторе</li><li>Сверить сумму со справкой</li></ol>
        <ol><li>Оглавление</li><li>Ещё пункт</li><li>И ещё</li><li>Длинный список</li><li>Пятый</li></ol>
        </body></html>"""
        page = _html_page(html)
        _match, matched = content_match(page)
        self.assertFalse(any(item.code == "GR-E3-STEP-COUNT" for item in matched))

    def test_step_count_skips_when_lists_do_not_match(self) -> None:
        html = """<!DOCTYPE html><html lang="ru"><head><title>Гайд</title>
        <script type="application/ld+json">{"@context":"https://schema.org","@type":"HowTo","name":"Как сложить","step":[
        {"@type":"HowToStep","name":"Сложить числа","text":"Сложить два числа на калькуляторе"},
        {"@type":"HowToStep","name":"Проверить итог","text":"Сверить сумму со справкой"},
        {"@type":"HowToStep","name":"Записать","text":"Записать ответ в бланк"}]}
        </script></head><body><h1>Как сложить</h1>
        <ol><li>Первый пункт оглавления</li><li>Второй</li><li>Третий</li><li>Четвертый</li></ol>
        <ol><li>Заметка</li><li>Ещё заметка</li><li>Третья</li><li>Четвертая</li><li>Пятая</li><li>Шестая</li></ol>
        </body></html>"""
        page = _html_page(html)
        _match, matched = content_match(page)
        self.assertFalse(any(item.code == "GR-E3-STEP-COUNT" for item in matched))

    def test_step_count_flags_the_list_that_matches_the_steps(self) -> None:
        html = """<!DOCTYPE html><html lang="ru"><head><title>Гайд</title>
        <script type="application/ld+json">{"@context":"https://schema.org","@type":"HowTo","name":"Как сложить","step":[
        {"@type":"HowToStep","name":"Сложить числа","text":"Сложить два числа на калькуляторе"},
        {"@type":"HowToStep","name":"Проверить итог","text":"Сверить сумму со справкой"}]}
        </script></head><body><h1>Как сложить</h1>
        <ol><li>Сложить два числа на калькуляторе</li></ol>
        <ol><li>Оглавление</li><li>Ещё пункт</li><li>И ещё</li><li>Длинный список</li><li>Пятый</li></ol>
        </body></html>"""
        page = _html_page(html)
        _match, matched = content_match(page)
        finding = next(item for item in matched if item.code == "GR-E3-STEP-COUNT")
        self.assertIn("2", finding.detail)
        self.assertIn("1", finding.detail)
        self.assertNotIn("5", finding.detail)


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
