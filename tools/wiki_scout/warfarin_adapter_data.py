# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""将华法琳 Wiki 解析结果（warfarin.json）增量同步到终末地正式数据 JSON。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from games.endfield.calc.damage.inverse import fit_attribute_formula

_DEFAULT_INPUT = _ROOT / "tools" / "wiki_scout" / "output" / "warfarin" / "warfarin.json"
_DATA_DIR = _ROOT / "games" / "endfield" / "data"

_DMG_TYPE_MAP = {
    "Physical": "物理",
    "Natural": "自然",
    "Cryst": "寒冷",
    "Pulse": "电磁",
    "Fire": "灼热",
    "物理": "物理",
    "火": "灼热",
    "自然": "自然",
    "寒冷": "寒冷",
    "电磁": "电磁",
}

_RARITY_MAP = {1: "白色", 2: "绿色", 3: "蓝色", 4: "紫色", 5: "金色"}

_SKILL_EFFECT_RULES: tuple[tuple[str, str, bool], ...] = (
    ("主能力值", "主能力值+", False),
    ("主能力", "主能力+", False),
    ("副能力", "副能力+", False),
    ("力量", "力量+", False),
    ("敏捷", "敏捷+", False),
    ("智识", "智识+", False),
    ("意志", "意志+", False),
    ("攻击力", "攻击力+", True),
    ("暴击率", "暴击率+", True),
    ("暴击伤害", "暴击伤害+", True),
    ("物理伤害", "物理伤害+", True),
    ("灼热伤害", "灼热伤害+", True),
    ("寒冷伤害", "寒冷伤害+", True),
    ("电磁伤害", "电磁伤害+", True),
    ("自然伤害", "自然伤害+", True),
    ("法术伤害", "法术伤害+", True),
    ("战技伤害", "战技伤害+", True),
    ("连携技伤害", "连携技伤害+", True),
    ("终结技伤害", "终结技伤害+", True),
    ("充能效率", "充能效率+", True),
    ("源石技艺强度", "源石技艺强度+", False),
)


def _infer_effect_and_scale(skill: dict[str, Any]) -> tuple[str, bool]:
    desc = str(skill.get("描述", ""))
    name = str(skill.get("名称", ""))
    is_pct = "%" in desc
    for kw, eff, default_pct in _SKILL_EFFECT_RULES:
        if kw in desc or kw in name:
            return eff, (is_pct or default_pct)
    return (name or "攻击力+") if name.endswith("+") else f"{name}+", is_pct


def _extract_curve(skill: dict[str, Any], is_pct: bool) -> list[float]:
    growth = skill.get("成长") or []
    curve: list[float] = []
    for entry in growth[:9]:
        if not isinstance(entry, dict) or not entry:
            curve.append(0.0)
            continue
        val = None
        for k, v in entry.items():
            if k not in ("duration", "max_stack", "cooldown") and isinstance(v, int | float):
                val = float(v)
                break
        if val is None:
            val = float(next((v for v in entry.values() if isinstance(v, int | float)), 0.0))
        val = round(val * 100.0, 2) if is_pct and 0 < abs(val) <= 2.0 else round(val, 2)
        curve.append(val)
    while len(curve) < 9:
        curve.append(curve[-1] if curve else 0.0)
    return curve


def _convert_character(raw: dict[str, Any]) -> dict[str, Any]:
    def _map_types(vals: list[str]) -> list[str]:
        return [_DMG_TYPE_MAP.get(v, v) for v in vals]

    return {
        "名称": raw["名称"],
        "类型": raw.get("类型", ""),
        "星级": int(raw.get("星级", 5)),
        "武器": raw.get("武器类型", ""),
        "等级": list(range(1, 91)),
        "潜能": [0, 1, 2, 3, 4, 5],
        "信赖": [0, 1, 2, 3, 4],
        "信赖加成": [0, 10, 15, 15, 20],
        "主能力": raw.get("主能力", ""),
        "副能力": raw.get("副能力", ""),
        "力量": list(raw.get("力量", [])),
        "敏捷": list(raw.get("敏捷", [])),
        "智识": list(raw.get("智识", [])),
        "意志": list(raw.get("意志", [])),
        "基础攻击力": list(raw.get("基础攻击力", [])),
        "基础防御力": list(raw.get("基础防御力", [])),
        "战技倍率": list(raw.get("战技倍率", [])),
        "连携技倍率": list(raw.get("连携技倍率", [])),
        "终结技倍率": list(raw.get("终结技倍率", [])),
        "战技段伤害类型": _map_types(list(raw.get("战技段伤害类型", []))),
        "连携技段伤害类型": _map_types(list(raw.get("连携技段伤害类型", []))),
        "终结技段伤害类型": _map_types(list(raw.get("终结技段伤害类型", []))),
    }


def _convert_weapon(raw: dict[str, Any]) -> dict[str, Any]:
    atk_curve = [float(x) for x in raw.get("基础攻击力曲线", [])]
    while len(atk_curve) < 90 and atk_curve:
        atk_curve.append(atk_curve[-1])
    atk_params = fit_attribute_formula(atk_curve[:90])

    normal_skills: list[dict[str, Any]] = []
    for idx, sk in enumerate(raw.get("普通技能", [])[:3], start=1):
        eff, is_pct = _infer_effect_and_scale(sk)
        normal_skills.append(
            {
                "zone": idx,
                "effect": eff,
                "curve": _extract_curve(sk, is_pct),
            }
        )

    special_skills: list[dict[str, Any]] = []
    for sk in raw.get("特殊技能", []):
        eff, is_pct = _infer_effect_and_scale(sk)
        desc = re.sub(r"<[^>]+>", "", str(sk.get("描述", ""))).strip()
        max_stack = 1
        for entry in sk.get("成长") or []:
            if isinstance(entry, dict) and isinstance(entry.get("max_stack"), int):
                max_stack = max(max_stack, int(entry["max_stack"]))
        special_skills.append(
            {
                "zone": 3,
                "name": eff,
                "condition": desc or sk.get("名称", ""),
                "effect": eff,
                "curve": _extract_curve(sk, is_pct),
                "max_stack": max_stack,
            }
        )

    wpn_obj: dict[str, Any] = {
        "名称": raw["名称"],
        "类型": raw.get("武器类型", ""),
        "星级": int(raw.get("星级", 5)),
        "潜能": [0, 1, 2, 3, 4, 5],
        "normal_skills": normal_skills,
        "special_skills": special_skills,
        "最大等级": int(raw.get("最大等级", 90)),
    }
    if atk_params:
        base, growth, divisor, offset = atk_params
        wpn_obj["成长参数"] = {
            "基础攻击力": {
                "base": base,
                "growth": growth,
                "divisor": divisor,
                "offset": offset,
            }
        }
    else:
        wpn_obj["基础攻击力"] = atk_curve[:90]
    return wpn_obj


def _convert_equipment(raw: dict[str, Any]) -> dict[str, Any]:
    part = raw.get("部位", "护甲")
    rarity = _RARITY_MAP.get(int(raw.get("稀有度", 1)), "白色")
    affixes: list[str] = []
    base = raw.get("基础属性")
    if isinstance(base, dict) and base.get("属性类型"):
        affixes.append(f"{base['属性类型']}{round(float(base.get('数值', 0)), 2)}")
    for item in raw.get("属性词条", []):
        if isinstance(item, dict) and item.get("属性类型"):
            val = float(item.get("数值", 0))
            if 0 < abs(val) < 2 and "率" in str(item["属性类型"]):
                affixes.append(f"{item['属性类型']}{round(val * 100, 2)}%")
            else:
                affixes.append(f"{item['属性类型']}{round(val, 2)}")
    set_id = raw.get("套装ID") or ""
    return {
        "名称": raw["名称"],
        "装备种类": part,
        "部位": part,
        "稀有度": rarity,
        "星级": 0,
        "所属套组": str(set_id),
        "套装": str(set_id),
        "属性词条": affixes,
        "效果": [],
        "三件套效果": [],
        "_source": "warfarin",
    }


def sync_warfarin_to_endfield(
    input_path: Path = _DEFAULT_INPUT, data_dir: Path = _DATA_DIR
) -> dict[str, tuple[int, int]]:
    """将 warfarin.json 中的新增干员、武器、装备增量合并到 games/endfield/data/。"""
    src = json.loads(input_path.read_text(encoding="utf-8"))
    summary: dict[str, tuple[int, int]] = {}

    # 1. 干员
    chars_path = data_dir / "characters.json"
    chars = json.loads(chars_path.read_text(encoding="utf-8"))
    char_names = {c["名称"] for c in chars}
    added_c = 0
    for wc in src.get("干员", []):
        if wc["名称"] not in char_names:
            chars.append(_convert_character(wc))
            char_names.add(wc["名称"])
            added_c += 1
    chars_path.write_text(json.dumps(chars, ensure_ascii=False, indent=2), encoding="utf-8")
    summary["characters"] = (len(chars), added_c)

    # 2. 武器
    wpns_path = data_dir / "weapons.json"
    wpns = json.loads(wpns_path.read_text(encoding="utf-8"))
    wpn_names = {w["名称"] for w in wpns}
    added_w = 0
    for ww in src.get("武器", []):
        if ww["名称"] not in wpn_names:
            wpns.append(_convert_weapon(ww))
            wpn_names.add(ww["名称"])
            added_w += 1
    wpns_path.write_text(json.dumps(wpns, ensure_ascii=False, indent=2), encoding="utf-8")
    summary["weapons"] = (len(wpns), added_w)

    # 3. 装备
    eqs_path = data_dir / "equipments.json"
    eqs = json.loads(eqs_path.read_text(encoding="utf-8"))
    eq_names = {e["名称"] for e in eqs}
    added_e = 0
    for we in src.get("装备", []):
        if we["名称"] not in eq_names:
            eqs.append(_convert_equipment(we))
            eq_names.add(we["名称"])
            added_e += 1
    eqs_path.write_text(json.dumps(eqs, ensure_ascii=False, indent=2), encoding="utf-8")
    summary["equipments"] = (len(eqs), added_e)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="将华法琳 Wiki 数据同步到终末地正式 JSON")
    parser.add_argument("--input", type=Path, default=_DEFAULT_INPUT)
    parser.add_argument("--data-dir", type=Path, default=_DATA_DIR)
    args = parser.parse_args()
    summary = sync_warfarin_to_endfield(args.input, args.data_dir)
    for kind, (total, added) in summary.items():
        print(f"{kind}: 共 {total} 条（新增 {added} 条）")


if __name__ == "__main__":
    main()
