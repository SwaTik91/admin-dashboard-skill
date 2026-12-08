"""Разбор robots.txt: RFC 9309 и группы Яндекса."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Rule:
    allow: bool
    path: str


@dataclass
class Group:
    agents: list[str]
    rules: list[Rule] = field(default_factory=list)
    clean_params: list[str] = field(default_factory=list)

    def disallows(self) -> list[str]:
        return [rule.path for rule in self.rules if not rule.allow and rule.path]


@dataclass
class Robots:
    groups: list[Group]
    sitemaps: list[str]
    errors: list[str]
    has_cyrillic: bool
    raw: str

    def group_for(self, agent: str) -> Group | None:
        target = agent.lower()
        for group in self.groups:
            if any(name.lower() == target for name in group.agents):
                return group
        return None


def parse_robots(text: str) -> Robots:
    groups: list[Group] = []
    sitemaps: list[str] = []
    errors: list[str] = []
    current: Group | None = None
    started_rules = False
    has_cyrillic = bool(re.search(r"[А-Яа-яЁё]", text))
    for line_no, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if ":" not in line:
            errors.append("строка %s: нет двоеточия" % line_no)
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "user-agent":
            if current is None or started_rules:
                current = Group(agents=[])
                groups.append(current)
                started_rules = False
            current.agents.append(value)
            continue
        if current is None:
            errors.append("строка %s: директива без User-agent" % line_no)
            continue
        started_rules = True
        if key == "allow":
            current.rules.append(Rule(True, value))
        elif key == "disallow":
            current.rules.append(Rule(False, value))
        elif key == "sitemap":
            if value:
                sitemaps.append(value)
        elif key == "clean-param":
            current.clean_params.append(value)
        # Остальные директивы Яндекс не учитывает. Это не синтаксическая ошибка.
    return Robots(groups, sitemaps, errors, has_cyrillic, text)


def _compile(pattern: str) -> re.Pattern[str] | None:
    if pattern == "":
        return None
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    pieces: list[str] = []
    for char in body:
        pieces.append(".*" if char == "*" else re.escape(char))
    expression = "".join(pieces)
    if anchored:
        expression += "$"
    return re.compile(expression)


def path_allowed(group: Group | None, path: str) -> bool:
    if group is None:
        return True
    best: tuple[int, bool] | None = None
    for rule in group.rules:
        if rule.path == "":
            continue
        compiled = _compile(rule.path)
        if compiled is None or compiled.match(path) is None:
            continue
        length = len(rule.path)
        if best is None or length > best[0] or (length == best[0] and rule.allow and not best[1]):
            best = (length, rule.allow)
    if best is None:
        return True
    return best[1]


def effective_group(robots: Robots, bot: dict[str, Any]) -> tuple[Group | None, str]:
    exact = robots.group_for(str(bot.get("name", "")))
    if exact is not None:
        return exact, "exact"
    fallback = str(bot.get("fallback", "star"))
    if fallback == "yandex_then_star":
        named = robots.group_for("Yandex")
        if named is not None:
            return named, "yandex"
        star = robots.group_for("*")
        if star is not None:
            return star, "star"
        return None, "none"
    if fallback == "exact_only":
        return None, "none"
    star = robots.group_for("*")
    if star is not None:
        return star, "star"
    return None, "none"


def allowed_for_bot(robots: Robots, bot: dict[str, Any], path: str) -> tuple[bool, str]:
    group, how = effective_group(robots, bot)
    return path_allowed(group, path), how
