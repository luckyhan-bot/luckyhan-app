#!/usr/bin/env bash
# 시세 자료 주소가 지금도 그 모양으로 오는지 확인 (CI 전용)
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
get() { echo "=== $1"; curl -s -m 25 -A "$UA" -H "Referer: $2" -w "\n[HTTP %{http_code}]\n" "$1" | head -c 1500; echo; }
get "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?range=1d&interval=5m&includePrePost=false" ""
get "https://query1.finance.yahoo.com/v8/finance/chart/%5ETNX?range=1d&interval=5m" ""
get "https://query2.finance.yahoo.com/v8/finance/chart/KRW%3DX?range=1d&interval=5m" ""
get "https://m.stock.naver.com/api/index/KOSPI/basic" "https://m.stock.naver.com/"
get "https://m.stock.naver.com/api/stock/000660/basic" "https://m.stock.naver.com/"
get "https://ac.stock.naver.com/ac?q=%ED%95%98%EC%9D%B4%EB%8B%89%EC%8A%A4&target=stock" "https://m.stock.naver.com/"
get "https://ac.stock.naver.com/ac?q=nvidia&target=stock" "https://m.stock.naver.com/"
get "https://production.dataviz.cnn.io/index/fearandgreed/graphdata" "https://www.cnn.com/" | head -c 600
