# 국내상장 ETF 과표기준가 매도세금 계산기 · 똑재TV

국내상장 해외·채권·커버드콜 등 보유기간과세 ETF를 일반계좌에서 팔 때 떼는 배당소득세를, 실제 차익과 과표기준가 증가분 중 적은 쪽으로 계산합니다. 종목과 매수일을 고르면 과표기준가가 자동으로 채워지고, 데이터가 없는 날짜는 직접 입력합니다.

사이트(배포 후): https://ttokjaetv.github.io/etf-sell-tax/

단일 HTML 계산기입니다(`index.html`). ISA·연금계좌·국내주식형 ETF는 계산 대상이 아닙니다.

## 데이터

- `data/index.json` 종목 목록, `data/{종목코드}.json` 일별 과표기준가(금융투자협회 전자공시, 미리 받아 둔 정적 파일)
- 분배 이력은 `portfolio-sheet-data` 저장소의 `etf_tax_base.json`을 읽습니다. 이 파일은 분배금별 과세표준액이라 과표기준가와 다른 값입니다.
- 수집: `python scripts/collect.py 20260101 20261229` (표본 3종, 순차 호출)

## 점검

- 계산 테스트: `node tests/engine.test.mjs`
- 로컬 실행: `50_github` 폴더에서 `python -m http.server 8791 --bind 127.0.0.1` 후 http://localhost:8791/etf-sell-tax/
