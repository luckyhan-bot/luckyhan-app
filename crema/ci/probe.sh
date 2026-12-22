#!/usr/bin/env bash
# 프리장 분봉 자료 시험 (CI 전용)
UA="Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36"
N="https://m.stock.naver.com/"
T=$(TZ=Asia/Seoul date +%Y%m%d)
echo "now $(TZ=Asia/Seoul date)"
for c in 000660 005930; do
echo "--- $c"
curl -s -m 25 -A "$UA" -H "Referer: $N" "https://api.stock.naver.com/chart/domestic/item/$c/minute?startDateTime=${T}0800&endDateTime=${T}2000" | python3 -c "
import sys,json
a=json.load(sys.stdin); print(len(a)); print(a[:2]); print(a[-1:] )"
curl -s -m 25 -A "$UA" -H "Referer: $N" "https://m.stock.naver.com/api/stock/$c/basic" | python3 -c "
import sys,json;d=json.load(sys.stdin);print(d.get('marketStatus'),d.get('localTradedAt'));print(json.dumps(d.get('overMarketPriceInfo'),ensure_ascii=False))"
done
