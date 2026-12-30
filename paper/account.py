"""가상 계좌: 하루 1% 앱처럼 사람별 계좌를 기록 → paper/account.json, paper/account.md
규칙: 처음 시작 금액 START(기본 1,000만 원). 매일 그날 시작 금액을 그날 고른 종목 수로 똑같이 나눠
매수가(저녁 픽 = 9시 시가, 10시 픽 = 10시 가격)에 살 수 있는 만큼(수수료 포함) 사고,
+1%(호가 올림)에 닿으면 그 가격에 팔고, 못 닿으면 종가에 팜. 세금·수수료 포함. 남는 돈은 현금으로 둠."""
import json, os, glob, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from review import review, FEE, TAX

START = int(os.environ.get("START", "10000000"))
WHO = {"user": "사용자", "claude": "Claude"}

def main():
    days = sorted(os.path.basename(f)[:8] for f in glob.glob("paper/ticks/2*.json")
                  if os.path.exists("paper/picks/" + os.path.basename(f)))
    acc = {w: {"start": START, "bal": START, "days": []} for w in WHO}
    for d in days:
        res = [r for r in review(d) if "err" not in r]
        for w in WHO:
            mine = [(r, r.get("open") if r["slot"] == "eve" else r.get("ten")) for r in res if r["who"] == w]
            mine = [(r, x) for r, x in mine if x]
            if not mine:
                continue
            a = acc[w]; bal = a["bal"]; part = bal / len(mine); end = 0; rows = []
            for r, x in mine:
                q = int(part // (x["buy"] * (1 + FEE)))
                cost = q * x["buy"] * (1 + FEE)
                sell = x["target"] if x["hit"] else round(x["buy"] * (1 + x["closePct"] / 100))
                got = q * sell * (1 - TAX - FEE)
                end += part - cost + got
                rows.append({"slot": r["slot"], "name": r["name"], "q": q, "buy": x["buy"], "sell": sell,
                             "ok": bool(x["hit"]), "pnl": round(got - cost)})
            a["days"].append({"d": d, "s": round(bal), "e": round(end), "ok": end >= bal * 1.01, "rows": rows})
            a["bal"] = end
    md = []
    for w, a in acc.items():
        n = len(a["days"]); plan = START * 1.01 ** n
        md.append(f"## {WHO[w]} 계좌 (시작 {START:,}원)\n")
        md.append(f"현재 **{round(a['bal']):,}원** ({(a['bal']/START-1)*100:+.2f}%) · 계획(매일 1%) {round(plan):,}원 · "
                  f"계좌 하루 +1% 성공 {sum(x['ok'] for x in a['days'])}/{n}일\n")
        md.append("| 날짜 | 시작 | 마감 | 하루 | 종목 (수량·매수→매도) |\n|---|---|---|---|---|")
        for x in a["days"]:
            items = " / ".join(f"{'저녁' if r['slot']=='eve' else '10시'} {r['name']} {r['q']}주 {r['buy']:,}→{r['sell']:,}{' ✅' if r['ok'] else ''}" for r in x["rows"])
            md.append(f"| {x['d'][4:6]}/{x['d'][6:]} | {x['s']:,} | {x['e']:,} | {(x['e']/x['s']-1)*100:+.2f}% {'✅' if x['ok'] else '❌'} | {items} |")
        md.append("")
    json.dump(acc, open("paper/account.json", "w"), ensure_ascii=False, indent=1)
    open("paper/account.md", "w").write("# 가상 계좌 (하루 1% 앱 방식)\n\n" + __doc__.split("\n", 1)[1].strip('"\n') + "\n\n" + "\n".join(md))
    print("\n".join(md))

if __name__ == "__main__":
    main()
