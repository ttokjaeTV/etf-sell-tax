# 국내상장 ETF 과표기준가 매도세금 계산기 · 똑재TV

국내상장 해외·채권·커버드콜 등 보유기간과세 ETF를 일반계좌에서 팔 때 떼는 배당소득세를, 실제 차익과 과표기준가 증가분 중 적은 쪽으로 계산합니다. 종목과 매수일을 고르면 과표기준가가 자동으로 채워지고, 데이터가 없는 날짜는 직접 입력합니다.

사이트(배포 후): https://ttokjaetv.github.io/etf-sell-tax/

단일 HTML 계산기입니다(`index.html`). ISA·연금계좌·국내주식형 ETF는 계산 대상이 아닙니다.

## 데이터

- `data/index.json` 종목 목록, `data/{종목코드}.json` 일별 과표기준가(금융투자협회 전자공시, 미리 받아 둔 정적 파일)
- 분배 이력은 `portfolio-sheet-data` 저장소의 `etf_tax_base.json`을 읽습니다. 이 파일은 분배금별 과세표준액이라 과표기준가와 다른 값입니다.
- 대상: 보유기간과세 ETF와 해외주식투자전용 ETF. 분리과세 부동산·비과세 ETF는 계산 대상이 아니라 받지 않습니다. 2025년 이전 값은 없습니다.
- 매일 갱신: `python scripts/collect.py` (마지막 수집일~오늘). 기간 지정: `python scripts/collect.py 20260101 20261230`
  - 영업일당 협회 1회 호출(응답 약 38MB), 순차. 원본은 저장하지 않고 ETF 행만 `.cache/`에 남겨 끊기면 이어 받습니다.
  - 응답이 잘렸거나 종목 수가 급감하면 `data/`를 바꾸지 않고 멈춥니다.
- `data/funds.json`: 종목코드와 협회 펀드코드 연결. 새 상장은 펀드명이 정확히 하나로 맞을 때만 자동 연결하고, 안 맞으면 `unlinked`에 남습니다. 확인한 뒤 `funds`에 직접 넣습니다(`manual`은 사람이 확인해 넣은 종목). 직접 넣은 뒤에는 `python scripts/collect.py 20260101 <오늘>`을 한 번 실행해야 과거 값이 채워집니다.
- 자동 갱신: 운영자 PC의 Windows 작업 스케줄러가 평일 18:23에 `scripts/run_local.ps1`(수집 → commit → push)을 실행합니다. 기록은 `.cache/run_local.log`. `.github/workflows/collect.yml`은 수동 실행만 남겼습니다(GitHub 러너에서는 협회 접속이 실패했습니다).

## 점검

- 계산 테스트: `node tests/engine.test.mjs`
- 수집 테스트: `python tests/collect_test.py`
- 로컬 실행: `50_github` 폴더에서 `python -m http.server 8791 --bind 127.0.0.1` 후 http://localhost:8791/etf-sell-tax/
