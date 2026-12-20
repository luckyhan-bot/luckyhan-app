// 화면 미리보기용 가짜 자료 (앱에는 안 들어감). 주소 끝 #c 면 3개월 봉차트
window.__MOCK__ = function (S, done) {
  S.idx.kospi = { v: 5150.48, chg: -3.18, pct: -0.06, open: true, ok: true, flow: { p: -2451, f: -2675, i: 4440, date: '12/18' } };
  S.idx.kosdaq = { v: 707.9, chg: 3.2, pct: 0.45, open: true, ok: true, flow: { p: 1320, f: -410, i: -880, date: '12/18' } };
  S.idx.fut = { v: 782.55, chg: -2.2, pct: -0.28, open: true, ok: true, month: '3월물', flow: { p: 1159, f: 8154, i: -9434, date: '12/18' } };
  S.mac.nq = { v: 25312.5, chg: 182.25, pct: 0.73, ok: true };
  S.mac.us10y = { v: 4.883, chg: -0.046, ok: true };
  S.mac.wti = { v: 58.42, chg: -0.71, pct: -1.2, ok: true };
  S.wlState['kr:005930'] = { v: 177800, chg: -1200, pct: -0.67, ok: true, d: 0 };
  S.wlState['kr:000660'] = { v: 1194000, chg: -74000, pct: -5.84, ok: true, d: 0 };
  var pts = [], i, base = 179000;
  if (location.hash === '#c') {
    for (i = 0; i < 64; i++) {
      var o = base, c = base + Math.round(Math.sin(i / 5) * 4000 + (i % 3 - 1) * 2500);
      pts.push({ o: o, c: c, h: Math.max(o, c) + 1800, l: Math.min(o, c) - 1500, vol: 12000000 + (i * 7919 % 9000000), lab: (9 + Math.floor(i / 21)) + '/' + (1 + i % 21) });
      base = c;
    }
    S.setChart({ info: { v: 177800, chg: -1200, pct: -0.67 }, kind: 'candle', pts: pts });
  } else {
    for (i = 0; i < 390; i++) {
      var h = 9 + Math.floor(i / 60), m = i % 60;
      pts.push({ c: 178000 + Math.round(Math.sin(i / 40) * 2200 - i * 3), vol: 20000 + (i * 7919 % 90000) + (i < 10 ? 500000 : 0), lab: (h < 10 ? '0' + h : h) + ':' + (m < 10 ? '0' + m : m) });
    }
    S.setChart({ info: { v: 177800, chg: -1200, pct: -0.67 }, kind: 'line', pts: pts, prev: 179000 });
  }
  done();
};
