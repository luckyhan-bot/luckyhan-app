"""가상 매매 리뷰: python3 paper/review.py 20270104  (날짜 없으면 전체 누적)
매수가 = 10:00(또는 고른 시각이 더 늦으면 그 시각) 뒤 첫 시세. 목표 = 매수가 +1% (호가 단위 올림)."""
import json, math, os, sys, glob

FEE, TAX = 0.00015, 0.002
def tick(p):
    for lim, t in [(2000, 1), (5000, 5), (20000, 10), (50000, 50), (200000, 100), (500000, 500)]:
        if p < lim: return t
    return 1000
def ceil_tick(x):
    x = round(x, 6); p = math.ceil(x / tick(x)) * tick(x)
    return math.ceil(p / tick(p)) * tick(p) if p % tick(p) else p

def review(day):
    pk = json.load(open(f"paper/picks/{day}.json"))
    tk = json.load(open(f"paper/ticks/{day}.json")) if os.path.exists(f"paper/ticks/{day}.json") else {}
    out = []
    for p in pk["picks"]:
        t = tk.get(p["code"], {}).get("t", [])
        start = max("10:00:00", p.get("at", "10:00") + ":00" if len(p.get("at", "")) == 5 else p.get("at", "10:00:00"))
        after = [x for x in t if x[0] >= start and x[0] <= "15:30:59"]
        r = {"who": p["who"], "code": p["code"], "name": p.get("name"), "reason": p.get("reason", "")}
        if not after:
            r["err"] = "시세 기록 없음"; out.append(r); continue
        buy = after[0][1]; tgt = ceil_tick(buy * 1.01); net = ceil_tick(buy * (1 + 0.01 + FEE) / (1 - TAX - FEE))
        hit = next((x for x in after if x[1] >= tgt), None)
        hitn = next((x for x in after if x[1] >= net), None)
        before = [x[1] for x in after if not hit or x[0] <= hit[0]]
        r.update(buyAt=after[0][0], buy=buy, target=tgt, hit=hit[0] if hit else None, hitNet=hitn[0] if hitn else None,
                 high=max(x[1] for x in after), highPct=round((max(x[1] for x in after) / buy - 1) * 100, 2),
                 lowBefore=round((min(before) / buy - 1) * 100, 2), close=after[-1][1],
                 closePct=round((after[-1][1] / buy - 1) * 100, 2), day=tk.get(p["code"], {}).get("day"))
        out.append(r)
    return out

if __name__ == "__main__":
    days = [sys.argv[1]] if len(sys.argv) > 1 else sorted(os.path.basename(f)[:8] for f in glob.glob("paper/picks/*.json"))
    for d in days:
        print(json.dumps({"date": d, "res": review(d)}, ensure_ascii=False))
