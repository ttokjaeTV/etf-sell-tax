"""python tests/collect_test.py : 협회 응답 해석과 종목 연결 점검."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import collect as C  # noqa: E402

END = "</message></root>"
row = ("<selectMeta><tmpV2>가나 ETF[주식]증권상장지수투자신탁</tmpV2><tmpV4>20260102</tmpV4><tmpV6>10,000.5</tmpV6>"
       "<tmpV7>9900.01</tmpV7><tmpV12>K1</tmpV12></selectMeta>")
rows = C.parse_day(row + END)
assert rows == {"K1": ["가나 ETF[주식]증권상장지수투자신탁", "20260102", 10000.5, 9900.01]}
assert C.parse_day("<dbio_total_count_>0</dbio_total_count_>" + END) == {}
for bad in (row, "<error/>" + END, "<selectMeta><tmpV2>일반펀드</tmpV2></selectMeta>" + END):
    try:
        C.parse_day(bad)
    except ValueError:
        continue
    raise AssertionError(bad)

etf = {"A": {"fullName": "가나ETF(주식) 증권상장지수투자신탁", "listingDate": "2026/01/06"}}
assert C.link(etf, rows, {}) == {"A": "K1"}
assert C.link(etf, rows, {"B": "K1"}) == {}  # 이미 다른 종목이 쓰는 펀드
assert C.link(etf, {**rows, "K2": rows["K1"]}, {}) == {}  # 같은 이름이 둘이면 잇지 않는다
assert C.link({"A": {**etf["A"], "listingDate": "2026/06/01"}}, rows, {}) == {}  # 설정일이 너무 앞섬


def day(price, tax):
    return {"K1": ["x", "20260102", price, tax]}


before = day(19364.08, 19362.35)
for price, tax, ok in ((19364.08, 1.0, False),        # 과표만 1.0
                       (13186.54, 13184.93, True),    # 은선물처럼 같이 하락
                       (21961.0, 23525.0, True),      # 기준가 +13% / 과표 +21%
                       (25000.0, 13000.0, False),     # 방향이 반대
                       (19400.0, 19400.0, True)):
    got = C.jumps({"2026-02-02": before, "2026-02-03": day(price, tax)}, "K1", {})
    assert (got == []) == ok, (price, tax, got)
assert C.jumps({"2026-02-03": day(19364.08, 1.0)}, "K1", {"2026-02-03": 19362.35})  # 다시 받은 같은 날이 1.0
assert C.jumps({"2026-02-03": day(19364.08, 1.0)}, "K1", {"2026-02-02": 19362.35})  # 직전 기준가를 모를 때
assert C.jumps({"2026-02-03": day(13186.54, 13184.93)}, "K1", {"2026-02-03": 13184.93}) == []
assert C.jumps({}, "K1", {"2026-02-02": 1.0}) == []
print("OK")
