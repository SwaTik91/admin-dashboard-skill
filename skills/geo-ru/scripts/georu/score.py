"""Сводка баллов блока и индекса GEO-RU."""

from __future__ import annotations

from georu.models import Block, Check, Finding
from georu.util import confidence_label, label_for, severity_from_points


def score_block(block: Block) -> None:
    applicable = [check for check in block.checks if check.status != "na"]
    counted = [check for check in applicable if check.status != "unverified"]
    weight_all = sum(check.weight for check in applicable)
    weight_ok = sum(check.weight for check in counted)
    block.confidence = (weight_ok / weight_all) if weight_all else 0.0
    if not counted or block.confidence < 0.5:
        block.score = None
        block.included = False
        block.note = "н/д: уверенность ниже 0,5" if block.confidence < 0.5 else "н/д"
        return
    block.score = 100.0 * sum(check.weight * check.score for check in counted) / weight_ok
    block.included = True


def attach_points(block: Block) -> None:
    counted = [check for check in block.checks if check.status not in {"na", "unverified"}]
    weight_sum = sum(check.weight for check in counted) or 1.0
    for check in block.checks:
        for finding in check.findings:
            if finding.points_at_stake:
                continue
            if check.status in {"na", "unverified"} or block.score is None:
                finding.points_at_stake = 0.0
            else:
                finding.points_at_stake = block.weight * (check.weight / weight_sum) * (1.0 - check.score) * block.confidence
            if not finding.severity:
                finding.severity = severity_from_points(finding.points_at_stake, finding.code)
            else:
                # Явная серьёзность не повышается формулой. Потолок остаётся заданным.
                finding.severity = finding.severity


def index_value(blocks: list[Block]) -> dict:
    included = [block for block in blocks if block.included and block.score is not None]
    weight = sum(block.weight for block in included)
    excluded = [
        {"block": block.id, "reason": "low_confidence" if block.confidence < 0.5 else "not_included"}
        for block in blocks
        if not block.included
    ]
    if weight <= 0:
        return {
            "value": None,
            "label": "н/д",
            "confidence": "low",
            "partial": True,
            "excluded_blocks": excluded,
            "weight_included": 0,
        }
    value = sum(block.weight * (block.score or 0) for block in included) / weight
    conf = sum(block.weight * block.confidence for block in included) / weight
    return {
        "value": round(value, 2),
        "label": label_for(value),
        "confidence": confidence_label(conf),
        "confidence_value": round(conf, 3),
        "partial": weight < 70 or any(block.id == "H" and not block.included for block in blocks),
        "preliminary": weight < 70,
        "excluded_blocks": excluded,
        "weight_included": weight,
    }


def platform_readiness(blocks: list[Block], matrix: dict, weights_label: str) -> list[dict]:
    by_id = {block.id: block for block in blocks}
    rows = []
    for platform, weights in matrix.items():
        included_weight = 0.0
        total = 0.0
        for block_id, weight in weights.items():
            block = by_id.get(block_id)
            if block is None or not block.included or block.score is None or not weight:
                continue
            included_weight += float(weight)
            total += float(weight) * block.score
        readiness = round(total / included_weight, 2) if included_weight else None
        rows.append(
            {
                "id": platform,
                "readiness": readiness,
                "weights_version": weights_label,
                "redistributed": included_weight != 100,
            }
        )
    return rows


def status_from_score(score: float) -> str:
    if score >= 0.99:
        return "pass"
    if score <= 0.01:
        return "fail"
    return "partial"


def make_check(check_id: str, weight: float, score: float | None, summary: str, findings: list[Finding] | None = None, status: str | None = None) -> Check:
    if status is None:
        if score is None:
            status = "unverified"
            score = 0.0
        else:
            status = status_from_score(score)
    return Check(
        id=check_id,
        status=status,
        score=0.0 if score is None else score,
        weight=weight,
        summary=summary,
        findings=list(findings or []),
    )
