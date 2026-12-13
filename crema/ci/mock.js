// 화면 미리보기용 가짜 자료 (앱에는 안 들어감)
window.__MOCK__ = function (state, wlState, MACRO, done) {
  function line(base, n, amp) { var a = []; for (var i = 0; i < n; i++) a.push(base + Math.sin(i / 7) * amp + i * amp / 40); return a; }
  var d = {
    kospi: [2512.34, -12.3, -0.49, true], kosdaq: [707.9, 3.2, 0.45, true], krw: [1324.5, -4.1, -0.31, null],
    dow: [48120.33, 120.5, 0.25, false], nasdaq: [23588.02, 260.1, 1.12, false], sp500: [7066.2, 21.3, 0.3, false],
    sox: [7123.4, -88.2, -1.22, false], us10y: [4.182, 0.031, 0, null], wti: [58.42, -0.71, -1.2, null],
    gold: [3744.1, 12.3, 0.33, null], btc: [97533, 1450, 1.5, null]
  };
  for (var k in d) {
    var x = d[k];
    state[k] = { v: x[0], chg: x[1], pct: x[2], prev: x[0] - x[1], open: x[3], line: line(x[0] - x[1], 70, Math.abs(x[1]) || 1), ok: k !== 'gold' };
  }
  state.fg = { v: 24, prev: 27, rating: 'extreme fear', ok: true };
  wlState['kr:005930'] = { v: 71200, chg: -800, pct: -1.11, ok: true, d: 0 };
  wlState['kr:000660'] = { v: 612000, chg: 9000, pct: 1.49, ok: true, d: 0 };
  done();
};
