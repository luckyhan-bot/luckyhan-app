#!/usr/bin/env bash
# 넥스트레이드(애프터장) 분봉 자료 주소 시험 (CI 전용)
UA="Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36"
N="https://m.stock.naver.com/"
T=$(TZ=Asia/Seoul date +%Y%m%d)
echo "now $(TZ=Asia/Seoul date)"
echo "=== basic over"
curl -s -m 25 -A "$UA" -H "Referer: $N" "https://m.stock.naver.com/api/stock/000660/basic" | python3 -c "
import sys,json;d=json.load(sys.stdin);print(d.get('marketStatus'),d.get('closePrice'));print(json.dumps(d.get('overMarketPriceInfo'),ensure_ascii=False))"
cnt() { echo "--- $1"; curl -s -m 25 -A "$UA" -H "Referer: $N" -w "\n%{http_code}" "$1" | python3 -c "
import sys,json
raw=sys.stdin.read(); body,code=raw.rsplit('\n',1); print('HTTP',code)
try:
  a=json.loads(body)
  if isinstance(a,list): print(len(a)); print(a[0] if a else ''); print(a[-1] if a else '')
  else: print(str(a)[:600])
except Exception as e: print('RAW',body[:400])"; }
B="https://api.stock.naver.com/chart/domestic/item"
cnt "$B/000660/minute?startDateTime=${T}0800&endDateTime=${T}2000"
cnt "$B/000660/minute?startDateTime=${T}1530&endDateTime=${T}2000"
cnt "$B/000660/minute?startDateTime=${T}0800&endDateTime=${T}2000&exchangeType=NXT"
cnt "$B/000660/minute?startDateTime=${T}0800&endDateTime=${T}2000&marketType=NXT"
cnt "$B/000660/minute?startDateTime=${T}0800&endDateTime=${T}2000&isNxt=true"
cnt "$B/000660/minute?startDateTime=${T}0800&endDateTime=${T}2000&tradingSessionType=AFTER_MARKET"
cnt "$B/000660/minute?startDateTime=${T}0800&endDateTime=${T}2000&integrated=true"
cnt "$B/000660/minute?startDateTime=${T}0800&endDateTime=${T}2000&marketCode=NXT"
cnt "$B/000660_NX/minute?startDateTime=${T}0800&endDateTime=${T}2000"
cnt "$B/NX000660/minute?startDateTime=${T}0800&endDateTime=${T}2000"
cnt "https://api.stock.naver.com/chart/domestic/nxt/item/000660/minute?startDateTime=${T}0800&endDateTime=${T}2000"
cnt "https://api.stock.naver.com/chart/nxt/item/000660/minute?startDateTime=${T}0800&endDateTime=${T}2000"
cnt "https://api.stock.naver.com/chart/domestic/item/000660/minute1?startDateTime=${T}0800&endDateTime=${T}2000"
cnt "https://api.stock.naver.com/chart/domestic/item/000660?periodType=minute&range=1d"
cnt "https://m.stock.naver.com/front-api/chart/pricesByPeriod?reutersCode=000660&type=minute&range=1d"
cnt "https://m.stock.naver.com/api/chart/domestic/item/000660/minute?startDateTime=${T}0800&endDateTime=${T}2000"
cnt "https://fchart.stock.naver.com/sise.nhn?symbol=000660&timeframe=minute&count=10&requestType=0"
echo "=== chartIq page source hints"
curl -s -m 25 -A "$UA" "https://m.stock.naver.com/fchart/domestic/stock/000660" | grep -oE '(https?:)?//[a-z.]*naver\.com/[^"'"'"' ]*' | sort -u | head -40
curl -s -m 25 -A "$UA" "https://m.stock.naver.com/fchart/domestic/stock/000660" | grep -oE '/_next/static/[^"]*\.js' | sort -u | head -20 > /tmp/js.txt
for j in $(cat /tmp/js.txt); do curl -s -m 25 -A "$UA" "https://m.stock.naver.com$j" | grep -oE '[a-zA-Z/{}._$-]*(minute|nxt|NXT|Nxt)[a-zA-Z/{}._$?=&-]*' | sort -u | head -30; done | sort -u | head -80
