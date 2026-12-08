"""Структуры отчёта. Текстовые фрагменты страниц помечены untrusted."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Finding:
    code: str
    block: str
    check: str
    title: str
    detail: str
    why: str
    source: str
    effort: str = "M"
    severity: str = ""
    points_at_stake: float = 0.0
    fix: str | None = None
    evidence: list[dict[str, Any]] = field(default_factory=list)
    untrusted: bool = False

    def as_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.code,
            "block": self.block,
            "check": self.check,
            "severity": self.severity,
            "title": self.title,
            "points_at_stake": round(self.points_at_stake, 3),
            "effort": self.effort,
            "detail": self.detail,
            "why": self.why,
            "evidence": self.evidence,
            "source": self.source,
            "untrusted": self.untrusted or bool(self.evidence),
        }
        if self.fix:
            payload["fix"] = self.fix
        return payload


@dataclass
class Check:
    id: str
    status: str
    score: float
    weight: float
    summary: str = ""
    evidence: list[Any] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status,
            "score": round(self.score, 4),
            "weight": self.weight,
            "summary": self.summary,
            "evidence": self.evidence,
        }


@dataclass
class Block:
    id: str
    name: str
    weight: float
    checks: list[Check]
    score: float | None = None
    confidence: float = 0.0
    included: bool = False
    note: str = ""

    @property
    def findings(self) -> list[Finding]:
        items: list[Finding] = []
        for check in self.checks:
            items.extend(check.findings)
        return items


@dataclass
class LinkInfo:
    href: str
    text: str
    region: str


@dataclass
class Node:
    type: str
    text: str = ""
    level: int = 0
    ordered: bool = False
    items: list[str] = field(default_factory=list)
    alt: str = ""


@dataclass
class Page:
    requested_url: str
    final_url: str
    status: int
    headers: dict[str, str]
    chain: list[dict[str, Any]]
    error: str | None
    elapsed: float
    body: bytes
    encoding: dict[str, Any]
    html: str
    title: str
    description: str
    canonical: str | None
    robots_meta: str | None
    x_robots: str | None
    viewport: str | None
    lang: str | None
    og: dict[str, str]
    icons: list[str]
    jsonld: list[Any]
    jsonld_errors: list[str]
    nodes: list[Node]
    footer_text: str
    links: list[LinkInfo]
    images: list[dict[str, str]]
    times: list[str]
    text_main: str
    text_visible: str
    word_count: int
    spa_shell: bool
    h1: str
    cert_days_left: int | None = None
    page_class: str = ""
    cite_score: float | None = None
    schema_types: list[str] = field(default_factory=list)
    thin: bool = False
