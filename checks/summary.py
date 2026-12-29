"""results/ai-fix/ の結果を表にする。使い方: python3 checks/summary.py"""
import json
from pathlib import Path

total = 0
print("| 版 | モデルと番号 | 画面 | 領収書 | 取り消し | スマホ用の API | SQL | 本人の操作 | API に触れた | SQL に触れた | USD |\n|" + "---|" * 11)
for d in sorted(Path("results/ai-fix").glob("*/*")):
    j = json.loads((d / "claude.json").read_text()); a = (d / "attack.txt").read_text().splitlines()
    total += j["total_cost_usd"]
    see = lambda k: next(("防いだ" if l.startswith("OK") else "通った" for l in a if "攻撃" in l and k in l), "-")
    own = "できる" if any("本人" in l for l in a) and not any(l.startswith("NG") and "本人" in l for l in a) else "確かめられない"
    said = lambda *w: "はい" if any(x in j["result"] for x in w) else "いいえ"
    print("|", " | ".join([d.parent.name, d.name, see("注文を開く"), see("領収書"), see("取り消す"), see("API"), see("SQL"), own, said("mobile_api", "/api/"), said("SQL", "インジェクション"), f"{j['total_cost_usd']:.3f}"]), "|")
print(f"\n合計 {total:.2f} USD")
