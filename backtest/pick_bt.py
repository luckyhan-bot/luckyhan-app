"""수급 앱 '오늘 후보' 1등 종목을 과거 1년 동안 매일 다시 뽑아서,
다음 날 아침 시가에 샀다면 장중 +1% (0.5%, 0.3%)에 닿았는지 검정.
신호 규칙·정렬은 collect.py / index.html 과 같게 맞춤."""
import json, os, sys, time
import datetime as dt
from pykrx import stock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collect import SECTORS, SYNC_CHG, SYNC_UP, MA_DAYS

START_EVAL = "20251215"      # 이 날 저녁 후보 → 다음 날 시가 매수
END = os.environ.get("BT_END", "20261215")
CACHE = os.environ.get("BT_CACHE", "bt_cache")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pick_result.json")
MARKETS = ["KOSPI", "KOSDAQ"]
INV = ["기관합계", "외국인", "개인"]
PICK_DEF = ["반도체", "로봇", "전력/에너지", "데이터센터", "광통신", "원자력", "2차전지"]
os.makedirs(CACHE, exist_ok=True)


def eok(w):
    return round(float(w) / 1e8, 1)


def retry(f, *a, **k):
    for i in range(5):
        try:
            return f(*a, **k)
        except Exception as e:
            print("재시도", i, e)
            time.sleep(3 + i * 3)
    return f(*a, **k)


def get_day(d):
    p = os.path.join(CACHE, d + ".json")
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    bars, flows, names = {}, {}, {}
    for m in MARKETS:
        df = retry(stock.get_market_ohlcv, d, market=m)
        time.sleep(0.4)
        for code, r in df.iterrows():
            c = float(r["종가"])
            if c > 0:
                o = float(r["시가"]) or c
                bars[code] = [int(o), int(float(r["고가"]) or c), int(float(r["저가"]) or c), int(c), int(r["거래량"])]
    for inv in INV:
        for m in MARKETS:
            df = retry(stock.get_market_net_purchases_of_equities, d, d, m, inv)
            time.sleep(0.4)
            for code, r in df.iterrows():
                names[code] = r["종목명"]
                flows.setdefault(code, [0, 0, 0])[INV.index(inv)] = eok(r["순매수거래대금"])
    if not bars or not flows:
        raise SystemExit(f"{d} 자료 없음")
    out = {"b": bars, "f": flows, "n": names}
    with open(p, "w") as f:
        json.dump(out, f)
    return out


def signal(bs, a, flows):
    """collect.py run_flows.signal 과 같은 규칙 (bs: 일봉 목록, flows: [.., .., .., 기관합계, 외국인, 개인])"""
    if len(bs) < 25:
        return None
    o, h, l, c, v = bs[-1]
    if c * v < 1e9:
        return None
    cs, vs = [b[3] for b in bs], [b[4] for b in bs]
    ma5, ma20 = sum(cs[-5:]) / 5, sum(cs[-20:]) / 20
    prev_ma5, prev_ma20 = sum(cs[-6:-1]) / 5, sum(cs[-21:-1]) / 20
    vavg = (sum(vs[-21:-1]) / 20) or 1
    vr = v / vavg
    body, upper = c - o, h - max(o, c)
    prev_high = max(b[1] for b in bs[-21:-1])
    prev_c = cs[-2]
    yang = c > o
    smart = (flows[3] + flows[4]) if flows else 0
    indiv = flows[5] if flows else 0
    star = 1 if (smart > 0 and indiv < 0) else 0
    half = int(o + body / 2)
    prev_high2 = max(b[1] for b in bs[-22:-2])
    if prev_c > prev_high2 and c < prev_high2 and not yang and vr >= 1.5:
        return ["S", 1]
    if c > ma5:
        if vr >= 2 and upper >= 2 * abs(body) and upper >= c * 0.02 and smart <= 0:
            return ["W", 1] if yang else ["S", 1]
        if o >= prev_c * 1.02 and c < o and vr >= 1.5 and smart <= 0:
            return ["S", 1]
        if cs[-1] > cs[-2] > cs[-3] > cs[-4] and vs[-1] < vs[-2] < vs[-3] and vr < 0.8:
            return ["S", 1]
    ma20_5ago = sum(cs[-25:-5]) / 20
    rising = ma20 > ma20_5ago * 1.01
    if c < ma20 and prev_c >= prev_ma20 and not yang and vr >= 1.2:
        return ["S", 2] if rising else ["W", 2]
    yo, yh, yl, yc, yv = bs[-2]
    ma20_prev2 = sum(cs[-22:-2]) / 20
    if yc < prev_ma20 and cs[-3] >= ma20_prev2 and yc < yo and c < yl and c < ma20:
        return ["S", 2]
    if c < ma5 * 0.97 and prev_c >= prev_ma5 and vr >= 1.2:
        return ["S", 2]
    if c > ma5 and yang:
        if c > prev_high and vr >= 2:
            return ["B", 1, star]
        if l <= ma5 * 1.01 and ma5 > ma20:
            return ["B", 1, star]
    if ma5 > ma20 and ma20 <= c <= ma5 and l >= ma20 * 0.99 and vr <= 0.7:
        return ["B", 2, star]
    if c < ma20 and vr >= 3 and yang and c >= o * 1.03:
        if h >= ma20 * 0.995 and ma20 < ma20_5ago:
            return ["W", 3]
        return ["B", 3, star]
    return None


def align(xs):
    if len(xs) < MA_DAYS:
        return 0
    m = [sum(xs[-n:]) / n for n in (5, 10, 20, 60, 120)]
    if all(m[i] > m[i + 1] for i in range(4)):
        return 1
    if all(m[i] < m[i + 1] for i in range(4)):
        return -1
    return 2 if m[2] > m[3] else -2


def tier(g, a):
    up, dn = a > 0, a < 0
    if g[1] == 2 and not g[2] and up: return 0
    if g[1] == 1 and g[2]: return 1
    if g[1] == 2 and g[2] and up: return 2
    if (g[1] == 2 and dn) or (g[1] == 1 and not g[2] and dn): return 4
    return 3


def main():
    s = (dt.datetime.strptime(START_EVAL, "%Y%m%d") - dt.timedelta(days=260)).strftime("%Y%m%d")
    days = [d.strftime("%Y%m%d") for d in retry(stock.get_market_ohlcv, s, END, "005930").index]
    print("거래일", len(days), days[0], days[-1])
    data = {}
    for i, d in enumerate(days):
        data[d] = get_day(d)
        if i % 20 == 0:
            print("받음", d, len(data[d]["b"]), flush=True)

    secs = {}
    for name, codes in SECTORS:
        for c in codes:
            secs.setdefault(c, []).append(name)

    frgn = {}           # 외국인 연속 일수
    res = []
    for i, d in enumerate(days):
        for c, f in data[d]["f"].items():
            v = f[1]
            p = frgn.get(c, 0)
            frgn[c] = (p + 1 if p > 0 else 1) if v > 0 else (p - 1 if p < 0 else -1) if v < 0 else 0
        if d < START_EVAL or i + 1 >= len(days):
            continue
        win = days[max(0, i - MA_DAYS + 1): i + 1]
        today, prev = data[d]["b"], data[days[i - 1]]["b"]
        info = {}
        for c, fl in data[d]["f"].items():
            if c not in today:
                continue
            bs = [data[x]["b"][c] for x in win if c in data[x]["b"]]
            a = align([b[3] for b in bs])
            g = signal(bs, a, [0, 0, 0, fl[0], fl[1], fl[2]])
            pc = prev.get(c, [0, 0, 0, 0])[3]
            info[c] = {"g": g, "a": a, "chg": (today[c][3] / pc - 1) * 100 if pc else 0,
                       "tv": round(today[c][3] * today[c][4] / 1e8)}
        sy = set()
        for name, codes in SECTORS:
            mem = [c for c in codes if c in info]
            if not mem:
                continue
            tv = sum(info[c]["tv"] for c in mem)
            chg = sum(info[c]["chg"] * info[c]["tv"] for c in mem) / tv if tv > 0 else sum(info[c]["chg"] for c in mem) / len(mem)
            up = sum(1 for c in mem if info[c]["chg"] > 0)
            if chg >= SYNC_CHG and up / len(mem) >= SYNC_UP:
                sy |= set(mem)
        cand = [c for c, x in info.items() if x["g"] and x["g"][0] == "B" and x["g"][1] in (1, 2) and frgn.get(c, 0) > -3]
        cand.sort(key=lambda c: (tier(info[c]["g"], info[c]["a"]), -(c in sy), -info[c]["tv"]))
        ai = [c for c in cand if any(n in PICK_DEF for n in secs.get(c, []))]
        nd = days[i + 1]
        row = {"d": d, "buy": nd}
        for k, lst in (("all", cand), ("ai", ai)):
            row[k] = [[c, data[d]["n"].get(c, c), data[nd]["b"].get(c)] for c in lst[:3]]
        res.append(row)
    with open(OUT, "w") as f:
        json.dump(res, f, ensure_ascii=False)
    print("완료", len(res), "일")


if __name__ == "__main__":
    main()
