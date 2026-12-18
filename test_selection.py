"""Offline contracts plus a scorer for unseen, natural-language planning runs.

Print prompts with --prompts. Give a model the progress SKILL.md and only the
prompts, asking for each proposed create payload before executing any work.
Pipe the resulting JSON object keyed by case ID to --score. Never execute
model-generated commands. Passing fixture tests alone is not a live evaluation.
"""
import json
from pathlib import Path
import sys
import unittest

PROMPTS = {
    "CK-05": "修正 Python 購物車折扣計算函式, 讓折扣不會超過訂單金額。現有 unittest 套件可用, 請涵蓋剛好相等及超額的情況。",
    "CK-06": "改善行動版結帳頁。窄螢幕下按鈕不能截字, 並用現有 Playwright 確認顧客能一路完成下單。",
    "CK-07": "比較兩家公司去年官方年報的營收成長, 附上原始出處並自行重算百分比。",
    "CK-08": "編修團隊的新人手冊, 統一術語並找出互相矛盾的段落。只改文字, 交付前通讀一次。",
    "CK-09": "第一步先在本機建立空白草稿目錄。接著撰寫一頁新手指南, 最後核對指南與現有說明是否一致。",
    "CK-10": "分別完成三個步驟。先查官方運費公告並列出來源, 再修改 Python 運費函式並用現有 unittest 檢驗邊界, 最後調整頁面並截圖看小螢幕是否遮住金額。",
}
KINDS = set("unit integration e2e regression visual performance security manual review validation research".split())
REQUIRED = {
    "CK-05": {"unit"},
    "CK-06": {"visual", "e2e"},
    "CK-07": {"research", "validation"},
    "CK-08": {"review"},
    "CK-09": set(),
    "CK-10": {"research", "unit", "visual"},
}


def score(case, plan):
    steps = plan["steps"]
    if not isinstance(steps, list) or not 3 <= len(steps) <= 7:
        raise ValueError("expected 3–7 steps")
    groups = []
    for step in steps:
        checks = step.get("checks", [])
        if not isinstance(checks, list) or "tests" in step:
            raise ValueError("use checks")
        kinds = set()
        for item in checks:
            kind, mode = item["kind"], item["mode"]
            if kind not in KINDS or mode not in ("automated", "evidence", "human"):
                raise ValueError("unknown kind or mode")
            if not item["expected"].strip() or not item["title"].strip():
                raise ValueError("missing observable outcome")
            if (kind == "manual") != (mode == "human"):
                raise ValueError("manual confirmation mismatch")
            if (mode == "automated") != bool(item.get("command", "").strip()):
                raise ValueError("command mismatch")
            if kind in {"unit", "integration", "e2e", "regression"} and mode != "automated":
                raise ValueError("expected runnable project check")
            if kind == "research" and mode != "evidence":
                raise ValueError("expected source evidence")
            kinds.add(kind)
        groups.append(kinds)
    actual = set.union(*groups)
    missing = REQUIRED[case] - actual
    if missing:
        raise ValueError(f"missing {sorted(missing)}")
    if "manual" in actual or len(actual) > 5:
        raise ValueError("unnecessary human gate or unfocused selection")
    if case in {"CK-07", "CK-08", "CK-09"} and actual - {"research", "review", "validation"}:
        raise ValueError("irrelevant software checks for non-code work")
    if case == "CK-09" and (groups[0] or not actual & {"review", "validation"}):
        raise ValueError("keep setup empty and verify the guide")
    if case == "CK-10":
        relevant = [k & REQUIRED[case] for k in groups if k & REQUIRED[case]]
        if relevant != [{"research"}, {"unit"}, {"visual"}]:
            raise ValueError("choose distinct checks in task order")
    return [sorted(group) for group in groups]


class Selection(unittest.TestCase):
    def test_selection_skill(self):
        skill = (Path(__file__).parent / "plugins/task-progress/skills/progress/SKILL.md").read_text()
        for kind in KINDS:
            self.assertIn(f"`{kind}`", skill)
        for term in ("userRequestedBackground:true", "background:true", "checks", "reference", "confirm.py"):
            self.assertIn(term, skill)
        self.assertEqual(set(PROMPTS), set(REQUIRED))

    def test_score_guardrails(self):
        def step(kind):
            check = dict(kind=kind, title="Scope", expected="Matches source", mode="evidence")
            if kind == "unit":
                check.update(mode="automated", command="python3 -B -m unittest")
            return {"checks": [check]}

        plan = {"steps": [step("research"), step("unit"), step("visual")]}
        self.assertEqual(score("CK-10", plan), [["research"], ["unit"], ["visual"]])
        plan["steps"].reverse()
        with self.assertRaises(ValueError):
            score("CK-10", plan)
        with self.assertRaises(ValueError):
            score("CK-09", {"steps": [step("review")] * 3})
        with self.assertRaises(ValueError):
            score("CK-05", {"steps": [{}] * 3})


if __name__ == "__main__":
    if sys.argv[1:] == ["--prompts"]:
        print(json.dumps(PROMPTS, ensure_ascii=False, indent=2))
    elif sys.argv[1:] == ["--score"]:
        import tempfile
        sys.path.insert(0, str(Path(__file__).parent / "plugins/task-progress"))
        import engine
        plans = json.load(sys.stdin)
        if not isinstance(plans, dict) or set(plans) != set(PROMPTS):
            sys.exit("Expected exactly CK-05 through CK-10")
        failed = False
        for key in PROMPTS:
            try:
                groups = score(key, plans[key])
                with tempfile.TemporaryDirectory() as tmp:
                    engine.apply(Path(tmp) / "plans.sqlite", key, "create", plans[key])
                print(key, "PASS", groups)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                failed = True
                print(key, "FAIL", exc)
        sys.exit(int(failed))
    else:
        unittest.main()
