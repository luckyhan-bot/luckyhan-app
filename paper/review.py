"""가상 매매 리뷰: python3 paper/review.py 20270104  (날짜 없으면 전체 누적)
매수가 두 가지: 9시 시가, 10:00(또는 고른 시각이 더 늦으면 그 시각) 뒤 첫 시세. 목표 = 매수가 +1% (호가 단위 올림)."""
import json, math, os, sys, glob

FEE, TAX = 0.00015, 0.002
def tick(p):
    for lim, t in [(2000, 1), (5000, 5), (20000, 10), (50000, 50), (200000, 100), (500000, 500)]:
        if p < lim: return t
    return 1000
def ceil_tick(x):
    x = round(x, 6); p = math.ceil(x / tick(x)) * tick(x)
    return math.ceil(p / tick(p)) * tick(p) if p % tick(p) else p

def calc(after, buy, at):
    tgt = ceil_tick(buy * 1.01); net = ceil_tick(buy * (1 + 0.01 + FEE) / (1 - TAX - FEE))
    hit = next((x for x in after if x[1] >= tgt), None)
    hitn = next((x for x in after if x[1] >= net), None)
    before = [x[1] for x in after if not hit or x[0] <= hit[0]] or [buy]
    hi = max([x[1] for x in after] + [buy])
    return {"buyAt": at, "buy": buy, "target": tgt, "hit": hit[0] if hit else None, "hitNet": hitn[0] if hitn else None,
            "highPct": round((hi / buy - 1) * 100, 2), "lowBefore": round((min(before) / buy - 1) * 100, 2),
            "closePct": round((after[-1][1] / buy - 1) * 100, 2) if after else None}

def review(day):
    """slot: eve = 전날 저녁 고른 종목 → 본 결과는 open(9시 시가 매수), ten = 10시에 고른 종목 → 본 결과는 ten(10시 첫 시세 매수).
    참고용으로 둘 다 계산해 둠"""
    pk = json.load(open(f"paper/picks/{day}.json"))
    tk = json.load(open(f"paper/ticks/{day}.json")) if os.path.exists(f"paper/ticks/{day}.json") else {}
    out = []
    for p in pk["picks"]:
        d = tk.get(p["code"], {}); t = [x for x in d.get("t", []) if "09:00:00" <= x[0] <= "15:30:59"]
        r = {"who": p["who"], "slot": p.get("slot", "ten"), "code": p["code"], "name": p.get("name"), "reason": p.get("reason", ""), "day": d.get("day")}
        if not t:
            r["err"] = "시세 기록 없음"; out.append(r); continue
        at = p.get("at", "10:00"); at = at + ":00" if len(at) == 5 else at
        if d.get("day"):
            o = d["day"]["o"]; r["open"] = calc(t, o, "09:00 시가")
            r["open"]["dayHighPct"] = round((d["day"]["h"] / o - 1) * 100, 2)
            if t[0][0] > "09:05:00": r["open"]["note"] = "9시 직후 기록 없음 (" + t[0][0] + "부터) → 그 전 고가는 일봉 고가로만 확인"
        ten = [x for x in t if x[0] >= max("10:00:00", at)]
        if ten: r["ten"] = calc(ten, ten[0][1], ten[0][0])
        out.append(r)
    return out

if __name__ == "__main__":
    days = [sys.argv[1]] if len(sys.argv) > 1 else sorted(os.path.basename(f)[:8] for f in glob.glob("paper/picks/*.json"))
    for d in days:
        print(json.dumps({"date": d, "res": review(d)}, ensure_ascii=False))
