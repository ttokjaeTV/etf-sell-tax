// 실행: node tests/engine.test.mjs  (기대값은 모두 손계산)
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const src = html.split('/* ENGINE START */')[1].split('/* ENGINE END */')[0];
const calc = new Function(src + 'return calcEtfTax;')();
let n = 0;
const B = (date, qty, price, base) => ({ n: ++n, type: 'buy', date, qty, price, base, fee: 0 });
const S = (date, qty, price, base, fee = 0) => ({ n: ++n, type: 'sell', date, qty, price, base, fee });
const D = (date, amount, declared, taxed = declared) => ({ date, amount, declared, taxed });
const A = (date, amount, declared, settleBase) => ({ date, amount, declared, taxed: null, settleBase });   // 과세액 추정
const d1 = '2026-01-05', d2 = '2026-02-05', d3 = '2026-03-05', d4 = '2026-04-06';
let cases = 0;
function t(name, trades, dists, want) {
  const r = calc(trades, dists); assert.deepEqual(r.errors, [], name);
  const s = r.sells.at(-1) ?? {};
  const got = { avgBase: r.avgBase, avgPrice: r.avgPrice, qty: r.qty, income: r.income, tax: r.tax, real: s.realGain, base: s.baseGain, national: s.national, local: s.local, hasDist: s.hasDist };
  for (const k in want) typeof want[k] === 'number' ? assert.ok(Math.abs(got[k] - want[k]) < 1e-6, `${name} ${k}: ${got[k]} ≠ ${want[k]}`) : assert.equal(got[k], want[k], name + ' ' + k);
  cases++;
}
// 평단 10,500 · 평균 과표 9,300 → 차익 75,000 / 과표 35,000 → 국세 4,900 + 지방 490
t('분할 매수 후 일부 매도', [B(d1, 100, 10000, 9000), B(d2, 100, 11000, 9600), S(d3, 50, 12000, 10000)], [], { avgPrice: 10500, avgBase: 9300, qty: 150, real: 75000, base: 35000, income: 35000, national: 4900, local: 490, tax: 5390 });
// 35,000 − 500 = 34,500 → 4,830 + 483→480
t('수수료', [B(d1, 100, 10000, 9000), B(d2, 100, 11000, 9600), S(d3, 50, 12000, 10000, 500)], [], { income: 34500, tax: 5310 });
t('과표 하락 + 가격 상승', [B(d1, 100, 10000, 9500), S(d2, 100, 11000, 9300)], [], { real: 100000, base: -20000, income: 0, tax: 0 });
t('가격 손실 + 과표 상승', [B(d1, 100, 10000, 9000), S(d2, 100, 9900, 9500)], [], { income: 0, tax: 0 });
// 실제 차익 10,000 < 과표 50,000 → 1,400 + 140
t('실제 차익이 더 작음', [B(d1, 100, 10000, 9000), S(d2, 100, 10100, 9500)], [], { income: 10000, tax: 1540 });
// 과세표준액 전부 과세 → 매수 과표 그대로 9,000, (9,200−9,000)×100
t('분배 전액 과세', [B(d1, 100, 10000, 9000), S(d3, 100, 10500, 9200)], [D(d2, 300, 100)], { avgBase: 9000, income: 20000, national: 2800, local: 280, tax: 3080, hasDist: true });
// 100 중 40만 과세 → 매수 과표 8,940, 26,000 → 3,640 + 364→360
t('분배 일부 과세', [B(d1, 100, 10000, 9000), S(d3, 100, 10500, 9200)], [D(d2, 300, 100, 40)], { avgBase: 8940, income: 26000, tax: 4000 });
// 공시 100인데 150 과세 → 매수 과표 9,050, 15,000 → 2,100 + 210
t('분배 더 과세', [B(d1, 100, 10000, 9000), S(d3, 100, 10500, 9200)], [D(d2, 300, 100, 150)], { avgBase: 9050, income: 15000, tax: 2310 });
// 추정값: 498400 2026-12-14 (결산 시 과표 9,851.78 · 공시 59.44)
t('추정: 이익이 공시보다 큼', [B(d1, 1, 10000, 9700)], [A(d2, 312, 59.44, 9851.78)], { avgBase: 9700 });
// 결산 시 과표가 내 과표보다 낮아 과세 0 → 9,900 − 59.44
t('추정: 이익 없음', [B(d1, 1, 10000, 9900)], [A(d2, 312, 59.44, 9851.78)], { avgBase: 9840.56 });
// 이익 30만 과세 → 9,000 − 70 = 8,930 (결산 9,030 − 100과 같음). (9,200−8,930)×100 = 27,000 → 3,780 + 378→370
t('추정: 일부 과세', [B(d1, 100, 10000, 9000), S(d3, 100, 10500, 9200)], [A(d2, 300, 100, 9030)], { avgBase: 8930, income: 27000, tax: 4150 });
t('추정: 공시 0', [B(d1, 1, 10000, 9000)], [A(d2, 97, 0, 9938)], { avgBase: 9000 });
t('추정: 결산 시 과표 모르면 공시값', [B(d1, 1, 10000, 9000)], [A(d2, 300, 100, null)], { avgBase: 9000 });
// 첫 분배로 평균 과표 8,930, 둘째 분배는 조정된 평균 기준: 8,950 − 8,930 = 20 과세 → 8,930 − 30
t('추정: 연속 분배', [B(d1, 1, 10000, 9000)], [A(d2, 300, 100, 9030), A(d3, 300, 50, 8950)], { avgBase: 8900 });
t('직접 넣은 0이 추정보다 우선', [B(d1, 1, 10000, 9000)], [{ ...A(d2, 300, 100, 9500), taxed: 0 }], { avgBase: 8900 });
// 배당락일에 산 사람은 분배를 못 받고, 배당락일에 판 사람은 받는다
t('배당락일 매수', [B(d2, 100, 10000, 9000), S(d3, 100, 10500, 9200)], [D(d2, 300, 100, 40)], { avgBase: 9000, hasDist: false });
t('배당락일 매도', [B(d1, 100, 10000, 9000), S(d2, 100, 10500, 9200)], [D(d2, 300, 100, 40)], { avgBase: 8940, hasDist: true });
// 첫 매도 6,000 → 국세 840 → 0. 재매수 뒤 평단 11,200 · 과표 9,300 → 10,000 → 1,540
t('일부 매도 후 재매수', [B(d1, 100, 10000, 9000), S(d2, 60, 10100, 9100), B(d3, 60, 12000, 9500), S(d4, 100, 13000, 9400)], [], { avgPrice: 11200, avgBase: 9300, real: 180000, base: 10000, income: 16000, tax: 1540 });
// 합산: 차익 40,000 · 과표 10,000 → 10,000 (건별로 나누면 5,000이 되어 틀림)
t('같은 날 이익·손실 매도 합산', [B(d1, 100, 10000, 9000), S(d2, 50, 11000, 9100), S(d2, 50, 9800, 9100)], [], { real: 40000, base: 10000, income: 10000, tax: 1540 });
t('국세 1,000원 미만', [B(d1, 1, 10000, 1000), S(d2, 1, 90000, 8142)], [], { income: 7142, tax: 0 });
t('국세 1,000원 이상', [B(d1, 1, 10000, 1000), S(d2, 1, 90000, 8143)], [], { income: 7143, national: 1000, local: 100, tax: 1100 });
t('매수만', [B(d1, 30, 10000, 9000), B(d2, 10, 12000, 9400)], [], { avgBase: 9100, avgPrice: 10500, qty: 40, tax: 0 });
t('모두 판 뒤 다시 매수하면 분배 표시 초기화', [B(d1, 10, 10000, 9000), S(d2, 10, 10000, 9000), B(d3, 10, 10000, 9500), S(d4, 10, 11000, 9600)], [D(d2, 300, 100)], { avgBase: 9500, hasDist: false });

const bad = (name, trades, dists = []) => { assert.ok(calc(trades, dists).errors.length, name); cases++; };
bad('보유 초과 매도', [B(d1, 10, 10000, 9000), S(d2, 11, 10000, 9000)]);
bad('매수보다 앞선 매도', [B(d2, 10, 10000, 9000), S(d1, 5, 10000, 9000)]);
bad('빈 과표', [B(d1, 10, 10000, NaN)]);
bad('0 과표', [B(d1, 10, 10000, 0)]);
bad('음수 단가', [B(d1, 10, -1, 9000)]);
bad('소수 수량', [B(d1, 1.5, 10000, 9000)]);
bad('빈 날짜', [B('', 1, 10000, 9000)]);
bad('음수 수수료', [B(d1, 1, 10000, 9000), S(d2, 1, 10000, 9000, -1)]);
bad('분배금보다 큰 과세', [B(d1, 1, 10000, 9000)], [D(d2, 100, 50, 101)]);
bad('같은 배당락일 두 번', [B(d1, 1, 10000, 9000)], [D(d2, 100, 50), D(d2, 100, 50)]);
console.log(`통과 ${cases}건`);
