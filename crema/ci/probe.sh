#!/usr/bin/env bash
# 수급·선물·차트 자료 주소 시험 (CI 전용)
UA="Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36"
get() { echo; echo "=== $1"; curl -s -m 25 -A "$UA" -H "Referer: $2" -w "\n[HTTP %{http_code}]" "$1" | head -c ${3:-900}; echo; }
N="https://m.stock.naver.com/"
get "https://m.stock.naver.com/api/index/KOSPI/integration" $N 2500
get "https://m.stock.naver.com/api/index/KOSPI/trend" $N
get "https://m.stock.naver.com/api/index/KOSPI/investor" $N
get "https://m.stock.naver.com/api/index/FUT/basic" $N
get "https://m.stock.naver.com/api/index/FUT/integration" $N 2000
get "https://m.stock.naver.com/api/index/KPI200/basic" $N 500
get "https://polling.finance.naver.com/api/realtime/domestic/index/KOSPI" "https://finance.naver.com/" 700
get "https://polling.finance.naver.com/api/realtime/domestic/index/FUT" "https://finance.naver.com/" 700
get "https://m.stock.naver.com/api/stock/005930/integration" $N 1500
get "https://api.stock.naver.com/chart/domestic/item/005930/day?startDateTime=202612010000&endDateTime=202612202359" $N 700
get "https://api.stock.naver.com/chart/domestic/item/005930/minute?startDateTime=202612180900&endDateTime=202612181600" $N 700
get "https://api.stock.naver.com/chart/domestic/item/005930?periodType=dayCandle" $N 700
get "https://fchart.stock.naver.com/sise.nhn?symbol=005930&timeframe=day&count=3&requestType=0" "https://finance.naver.com/" 700
get "https://fchart.stock.naver.com/sise.nhn?symbol=005930&timeframe=minute&count=5&requestType=0" "https://finance.naver.com/" 700
D="https://finance.daum.net/"
get "https://finance.daum.net/api/investor/days?page=1&perPage=2&market=KOSPI" $D
get "https://finance.daum.net/api/market_index/days?page=1&perPage=2&market=KOSPI" $D
get "https://finance.daum.net/api/investor/KOSPI/days?page=1&perPage=2" $D
for isin in $(python3 -c "
def chk(b):
    d=''.join(str(int(c,36)) for c in b); t=0
    for i,ch in enumerate(reversed(d)):
        x=int(ch)*(2 if i%2==0 else 1); t+=x//10+x%10
    return str((10-t%10)%10)
for b in ['KR4A0173000','KR4A016C000']: print(b+chk(b))"); do
  get "https://finance.daum.net/api/future/$isin/days?page=1&perPage=2&pagination=true" "https://finance.daum.net/domestic/futures" 1500
  get "https://finance.daum.net/api/quotes/$isin?summary=false" "https://finance.daum.net/domestic/futures" 1200
done
get "https://finance.daum.net/api/futures" "https://finance.daum.net/domestic/futures" 800
get "https://finance.daum.net/api/domestic/futures" "https://finance.daum.net/domestic/futures" 800
echo; echo "=== 종목 수급 후보"
for u in "https://m.stock.naver.com/api/stock/005930/integration" "https://m.stock.naver.com/api/stock/005930/trend" "https://m.stock.naver.com/api/stock/005930/trend?pageSize=5" "https://m.stock.naver.com/api/stock/005930/investor" "https://api.stock.naver.com/stock/005930/trend"; do
  echo "--- $u"
  curl -s -m 25 -A "$UA" -H "Referer: $N" "$u" | python3 -c "
import sys,json
t=sys.stdin.read()
try:
    j=json.loads(t)
except Exception as e:
    print('not json', t[:200]); sys.exit()
if isinstance(j,dict):
    print('keys', list(j.keys())[:40])
    for k in ('dealTrendInfos','dealTrendInfo','investorTrend','trends'):
        if k in j: print(k, json.dumps(j[k], ensure_ascii=False)[:900])
else:
    print('list', len(j), json.dumps(j[:3], ensure_ascii=False)[:900])
"
done
