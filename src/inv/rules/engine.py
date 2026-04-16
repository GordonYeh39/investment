from __future__ import annotations

import logging
import sqlite3
import traceback
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from inv.config import LoadedConfigs, config_fingerprint
from inv.db.connect import connect
from inv.db.repo import RuleFinding, finish_rule_run, insert_rule_run_start, replace_rule_findings
from inv.rules.macro_rules import macro_findings
from inv.rules.news_rules import news_findings
from inv.rules.portfolio_rules import portfolio_findings
from inv.yamlutil import read_yaml_mapping

logger = logging.getLogger(__name__)


class KeywordRule(BaseModel):
    name: str
    item_type: str
    horizon: str
    patterns: list[str]


class KeywordTaxonomy(BaseModel):
    rules: list[KeywordRule]


class RulesConfig(BaseModel):
    portfolio_name: str = Field(default="main")
    portfolio: dict[str, Any] = Field(default_factory=dict)
    macro: dict[str, Any] = Field(default_factory=dict)
    news: dict[str, Any] = Field(default_factory=dict)


@dataclass(frozen=True)
class RulesBundle:
    rules: RulesConfig
    keywords: KeywordTaxonomy


def load_rules_bundle(root: Path) -> RulesBundle:
    rules = RulesConfig.model_validate(read_yaml_mapping(root / "configs/rules/rules.yaml"))
    keywords = KeywordTaxonomy.model_validate(read_yaml_mapping(root / "configs/rules/keyword_taxonomy.yaml"))
    return RulesBundle(rules=rules, keywords=keywords)


def run_rules(cfg: LoadedConfigs, *, asof: date, configs_snapshot: dict[str, Any]) -> int:
    root = cfg.root
    db_path = (root / cfg.app.paths.db_path).resolve()
    bundle = load_rules_bundle(root)

    con = connect(db_path)
    config_version = config_fingerprint(configs_snapshot)
    rule_run_id = insert_rule_run_start(con, asof_date=asof.isoformat(), config_version=config_version)
    con.commit()

    status = "success"
    err: Optional[str] = None
    findings: list[RuleFinding] = []

    try:
        findings.extend(portfolio_findings(con, asof=asof, cfg=bundle.rules))
        findings.extend(macro_findings(con, asof=asof, cfg=bundle.rules))
        findings.extend(news_findings(con, asof=asof, cfg=bundle.rules, keywords=bundle.keywords))

        # Stable ordering for audit diffs
        findings_sorted = sorted(findings, key=lambda f: f.finding_key)
        replace_rule_findings(con, rule_run_id=rule_run_id, findings=findings_sorted)
        con.commit()
    except Exception as exc:
        con.rollback()
        status = "error"
        err = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
        logger.error("rules run failed", extra={"structured": {"error": str(exc)}}, exc_info=True)
    finally:
        finish_rule_run(con, rule_run_id=rule_run_id, status=status, error=err)
        con.commit()
        con.close()

    if status != "success":
        raise RuntimeError(err or "rules run failed")

    return rule_run_id
