"""과표기준가 정적 JSON 만들기 (금융투자협회 전자공시, 펀드별 기간 조회).

사용: python scripts/collect.py 20260101 20261229
- FUNDS에 적은 종목만 받는다. 한 번 호출에 약 6개월치만 오므로 기간을 나눠 차례로 호출한다.
- 오류가 나거나 빈 응답이면 바로 멈추고, 이미 있는 파일은 건드리지 않는다.
- data/index.json(종목 목록)은 etf-selector의 마스터에서 만든다.
"""
import datetime as dt
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MASTER = ROOT.parent / "etf-selector" / "data" / "krx_etf_master.json"
URL = "https://dis.kofia.or.kr/proframeWeb/XMLSERVICES/"

# 종목코드: (협회 펀드코드, 협회 회사코드)
FUNDS = {
    "458730": ("K55301E27634", "A01048"),
    "498400": ("K55105EG3659", "A01005"),
    "475080": ("K55105E76727", "A01005"),
}

BODY = (
    '<?xml version="1.0" encoding="utf-8"?><message><proframeHeader><pfmAppName>FS-COM</pfmAppName>'
    "<pfmSvcName>COMFundPriceModSO</pfmSvcName><pfmFnName>priceModSrch</pfmFnName></proframeHeader>"
    "<systemHeader></systemHeader><COMFundUnityInfoInputDTO><standardCd>{fund}</standardCd>"
    "<companyCd>{co}</companyCd><vSrchTrmFrom>{a}</vSrchTrmFrom><vSrchTrmTo>{b}</vSrchTrmTo>"
    "<vSrchStd>1</vSrchStd></COMFundUnityInfoInputDTO></message>"
)


def fetch(fund, co, a, b):
    req = urllib.request.Request(
        URL,
        data=BODY.format(fund=fund, co=co, a=a, b=b).encode("utf-8"),
        headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/xml", "Referer": "https://dis.kofia.or.kr/"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        xml = r.read().decode("utf-8")
    out = {}
    for row in re.findall(r"<priceModList>(.*?)</priceModList>", xml, re.S):
        d = re.search(r"<standardDt>(\d{8})</standardDt>", row)
        v = re.search(r"<standardassStdCot>([\d.,]+)</standardassStdCot>", row)
        if d and v and float(v[1].replace(",", "")) > 0:
            out[f"{d[1][:4]}-{d[1][4:6]}-{d[1][6:]}"] = float(v[1].replace(",", ""))
    return out


def windows(a, b, days=150):
    s, e = (dt.datetime.strptime(x, "%Y%m%d").date() for x in (a, b))
    while s <= e:
        t = min(s + dt.timedelta(days=days), e)
        yield s.strftime("%Y%m%d"), t.strftime("%Y%m%d")
        s = t + dt.timedelta(days=1)


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main(a, b):
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    etfs = {e["ticker"]: e for e in master["etfs"]}
    for code, (fund, co) in FUNDS.items():
        path = DATA / f"{code}.json"
        base = json.loads(path.read_text(encoding="utf-8"))["base"] if path.exists() else {}
        for x, y in windows(a, b):
            got = fetch(fund, co, x, y)
            if not got:
                sys.exit(f"중단: {code} {x}~{y} 응답에 값이 없습니다. 파일은 바꾸지 않았습니다.")
            print(code, x, y, len(got), min(got), max(got))
            base.update(got)
            time.sleep(1.5)
        base = dict(sorted(base.items()))
        dump(path, {"code": code, "name": etfs[code]["name"], "fund": fund,
                    "source": "금융투자협회 전자공시서비스", "first": min(base), "last": max(base), "base": base})
    have = {p.stem for p in DATA.glob("*.json")} - {"index"}
    dump(DATA / "index.json", {
        "asOf": master["meta"].get("dataDate"),
        # [코드, 이름, 과세유형, 상장일, 과표기준가 데이터 유무]
        "etfs": [[c, e["name"], e["taxType"], e["listingDate"].replace("/", "-"), int(c in have)] for c, e in etfs.items()],
    })
    print("index", len(etfs), "종, 데이터 있음", sorted(have))


if __name__ == "__main__":
    main(*sys.argv[1:3])
