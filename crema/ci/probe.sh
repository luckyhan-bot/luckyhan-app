#!/usr/bin/env bash
# 프리장(NXT) 자료 주소 시험 (CI 전용)
UA="Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36"
get() { echo; echo "=== $1"; curl -s -m 25 -A "$UA" -H "Referer: $2" -w "\n[HTTP %{http_code}]" "$1" | head -c ${3:-1500}; echo; }
N="https://m.stock.naver.com/"
T=$(TZ=Asia/Seoul date +%Y%m%d)
get "https://m.stock.naver.com/api/stock/005930/basic" $N 4000
get "https://polling.finance.naver.com/api/realtime/domestic/stock/005930" "https://finance.naver.com/" 4000
get "https://api.stock.naver.com/chart/domestic/item/005930/minute?startDateTime=${T}0700&endDateTime=${T}2000" $N 600
get "https://api.stock.naver.com/chart/domestic/item/005930/minute?startDateTime=${T}0700&endDateTime=${T}2000&marketType=NXT" $N 600
get "https://api.stock.naver.com/chart/domestic/item/005930_NX/minute?startDateTime=${T}0700&endDateTime=${T}2000" $N 600
get "https://m.stock.naver.com/api/stock/005930_NX/basic" $N 2000
get "https://m.stock.naver.com/api/stock/005930/integration" $N 3000
echo; echo "=== minute counts"
for u in "005930/minute?startDateTime=${T}0700&endDateTime=${T}2000" "005930_NX/minute?startDateTime=${T}0700&endDateTime=${T}2000" "005930/minute?startDateTime=${T}0700&endDateTime=${T}2000&marketType=NXT"; do
  echo "--- $u"
  curl -s -m 25 -A "$UA" -H "Referer: $N" "https://api.stock.naver.com/chart/domestic/item/$u" | python3 -c "
import sys,json
try:
  a=json.load(sys.stdin); print(len(a)); print(a[0] if a else ''); print(a[-1] if a else '')
except Exception as e: print('ERR',e)"
done
