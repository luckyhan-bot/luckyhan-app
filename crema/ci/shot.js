// 크레마 크기로 화면 사진 찍기 (CI 전용): node shot.js 파일 너비 높이 출력
const { chromium } = require('playwright');
(async () => {
  const [, , file, w, h, out] = process.argv;
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: 2 });
  const errs = [];
  p.on('pageerror', e => errs.push(String(e)));
  p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await p.goto('file://' + file);
  await p.waitForTimeout(800);
  await p.screenshot({ path: out });
  console.log(out, 'errors:', JSON.stringify(errs));
  await b.close();
})();
