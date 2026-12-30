"""가상 매매: 오늘 고른 종목(paper/picks/날짜.json)의 장중 시세를 20초마다 기록 → paper/ticks/날짜.json
장 마감(15:31) 뒤에 저장하고 끝남. 실행 중에 종목이 추가되면(브랜치에 새로 푸시) 바로 같이 기록."""
import json, os, subprocess, time, datetime as dt, urllib.request

BR = os.environ.get("BR", "claude/admiring-noether-yofrdd")
KST = dt.timezone(dt.timedelta(hours=9))
now = lambda: dt.datetime.now(KST)
DAY = now().strftime("%Y%m%d")
PICK, OUT = f"paper/picks/{DAY}.json", f"paper/ticks/{DAY}.json"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def picks():
    try:
        subprocess.run(["git", "fetch", "-q", "origin", BR], check=True, timeout=60)
        txt = subprocess.run(["git", "show", f"origin/{BR}:{PICK}"], capture_output=True, text=True).stdout
        return {p["code"] for p in json.loads(txt).get("picks", [])} if txt else set()
    except Exception as e:
        print("picks 읽기 실패", e)
        return set()


STOP = os.environ.get("STOP", "1531")
if now().strftime("%H%M") >= STOP and not os.path.exists(OUT):
    print("기록할 시간이 아니에요 (저녁에 고른 종목은 다음 날 아침 기록 시작 때 같이 기록)"); raise SystemExit(0)
ticks = {}
if os.path.exists(OUT):
    ticks = json.load(open(OUT))
codes, last_pick = set(), 0
while now().strftime("%H%M") < STOP:
    if time.time() - last_pick > 60:
        codes |= picks(); last_pick = time.time()
    hm = now().strftime("%H:%M:%S")
    if hm >= "09:00:00":
        for c in sorted(codes):
            try:
                d = get(f"https://m.stock.naver.com/api/stock/{c}/basic")
                if d.get("marketStatus") == "OPEN" or hm <= "15:31":
                    ticks.setdefault(c, {"name": d.get("stockName", c), "t": []})["t"].append(
                        [hm, int(str(d["closePrice"]).replace(",", ""))])
            except Exception as e:
                print("시세 실패", c, e)
    time.sleep(20)
if STOP < "1531":   # 중간 저장 (작업 한 번이 6시간을 넘지 않게 나눠서 실행)
    json.dump(ticks, open(OUT, "w"), ensure_ascii=False); raise SystemExit(0)
# 마감 뒤: 일봉(시가·고가·저가·종가)도 같이
for c in ticks:
    try:
        r = get(f"https://m.stock.naver.com/api/stock/{c}/price?pageSize=1&page=1")[0]
        n = lambda k: int(str(r[k]).replace(",", ""))
        ticks[c]["day"] = {"date": r["localTradedAt"], "o": n("openPrice"), "h": n("highPrice"), "l": n("lowPrice"), "c": n("closePrice")}
    except Exception as e:
        print("일봉 실패", c, e)
os.makedirs("paper/ticks", exist_ok=True)
json.dump(ticks, open(OUT, "w"), ensure_ascii=False)
print("저장", OUT, {c: len(v["t"]) for c, v in ticks.items()})
