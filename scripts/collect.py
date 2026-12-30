"""과표기준가 정적 JSON 만들기 (금융투자협회 전자공시, 하루치 전 펀드 1회 조회).

사용: python scripts/collect.py                      # 매일 갱신: 마지막 수집일 ~ 오늘(KST)
      python scripts/collect.py 20260101 20261229    # 기간 지정 (끊기면 다시 실행하면 이어 받는다)
- 영업일마다 1번, 순차로 호출한다. 응답 원본은 저장하지 않고 ETF 행만 .cache/ 에 남긴다.
- 오류·잘린 응답·종목 수 급감이면 바로 멈춘다. data/ 는 전 기간을 다 받은 뒤에만 바꾼다.
- 종목코드와 협회 펀드코드의 연결은 data/funds.json. 새 상장은 펀드명이 정확히 하나로 맞을 때만 자동 연결한다.
- 종목 목록(data/index.json)은 etf-selector의 마스터에서 만든다.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = ROOT / ".cache"
MASTER = ROOT.parent / "etf-selector" / "data" / "krx_etf_master.json"
URL = "https://dis.kofia.or.kr/proframeWeb/XMLSERVICES/"
SINCE = dt.date(2026, 1, 1)  # 2025년 이전은 받지 않는다
# 분리과세 부동산 ETF는 화면에서도 계산 대상이 아니라 받지 않는다
TARGET_TAX = {"배당소득세(보유기간과세)", "배당소득세(해외주식투자전용ETF)"}

BODY = (
    '<?xml version="1.0" encoding="utf-8"?><message><proframeHeader><pfmAppName>FS-DIS2</pfmAppName>'
    "<pfmSvcName>DISFundStdPriceSO</pfmSvcName><pfmFnName>select</pfmFnName></proframeHeader>"
    "<systemHeader></systemHeader><DISCondFuncDTO><tmpV30>{d}</tmpV30><tmpV11></tmpV11>"
    "<tmpV3/><tmpV4/><tmpV5/><tmpV7/><tmpV12/><tmpV50/><tmpV51/></DISCondFuncDTO></message>"
)


def parse_day(xml):
    """{펀드코드: [펀드명, 설정일, 기준가, 과표기준가]}. 상장지수(ETF) 펀드만. 자료 없는 날은 {}."""
    if not xml.rstrip().endswith("</message></root>"):
        raise ValueError("응답이 잘렸습니다")
    rows = re.findall(r"<selectMeta>(.*?)</selectMeta>", xml, re.S)
    if not rows:
        if "<dbio_total_count_>0<" not in xml:
            raise ValueError("알 수 없는 응답 형식")
        return {}
    out = {}
    for row in rows:
        v = {k: html.unescape(s) for k, s in re.findall(r"<(tmpV\d+)>([^<]*)</\1>", row)}
        if "상장지수" in v.get("tmpV2", ""):
            price, tax = (float(v.get(k, "").replace(",", "") or 0) for k in ("tmpV6", "tmpV7"))
            out[v["tmpV12"]] = [v["tmpV2"], v.get("tmpV4", ""), price, tax]
    if not out:
        raise ValueError("ETF 행이 하나도 없습니다")
    return out


def fetch_day(day):
    req = urllib.request.Request(
        URL,
        data=BODY.format(d=day.strftime("%Y%m%d")).encode("utf-8"),
        headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/xml", "Referer": "https://dis.kofia.or.kr/"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        body = r.read()
        try:
            return parse_day(body.decode("utf-8"))
        except ValueError:
            text = body.decode("utf-8", "replace")
            print("응답", r.status, r.headers.get("Content-Type"), r.headers.get("Content-Length"), len(body))
            print("앞:", repr(text[:600]))
            print("뒤:", repr(text[-300:]), flush=True)
            raise


def norm(name):
    s = unicodedata.normalize("NFKC", name).upper().translate(str.maketrans("[]{}", "()()"))
    return re.sub(r"[\s·ㆍ・,]", "", s)


def link(etfs, rows, funds):
    """아직 연결 안 된 종목 중 펀드명이 정확히 1:1로 맞고 설정일이 상장 직전인 것만 잇는다."""
    by_name = {}
    for code, row in rows.items():
        by_name.setdefault(norm(row[0]), []).append(code)
    used, new = set(funds.values()), {}
    for ticker, e in etfs.items():
        hits = by_name.get(norm(e["fullName"]), [])
        if ticker in funds or len(hits) != 1 or hits[0] in used or not rows[hits[0]][1]:
            continue
        gap = dt.datetime.strptime(e["listingDate"], "%Y/%m/%d") - dt.datetime.strptime(rows[hits[0]][1], "%Y%m%d")
        if 0 <= gap.days <= 60:
            new[ticker] = hits[0]
            used.add(hits[0])
    return new


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def dump(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


def collect(start, end, today, use_cache):
    """start~end 평일의 {날짜: 행}. use_cache면 이미 받은 날은 호출하지 않는다."""
    CACHE.mkdir(exist_ok=True)
    days, day, empty, prev, calls = {}, start, 0, 0, 0
    while day <= end:
        if day.weekday() < 5:
            path = CACHE / f"{day:%Y%m%d}.json"
            rows = load(path) if use_cache else None
            fetched = rows is None
            if fetched:
                time.sleep(2 if calls else 0)
                rows = fetch_day(day)
                calls += 1
                print(day, len(rows) or "자료 없음(휴장 또는 미공시)", flush=True)
            if not rows:
                empty += 1
                if empty >= 8:
                    sys.exit(f"중단: {day}까지 평일 {empty}일 연속 자료 없음. data/는 바꾸지 않았습니다.")
            elif len(rows) < prev * 0.95:
                if (today - day).days <= 1:
                    print(day, f"ETF 행이 {prev} → {len(rows)}: 공시 중으로 보고 건너뜁니다")
                    break
                sys.exit(f"중단: {day} ETF 행이 {prev} → {len(rows)}로 급감. data/는 바꾸지 않았습니다.")
            else:
                if fetched:
                    dump(path, rows)
                prev, empty = len(rows), 0
                days[day.isoformat()] = rows
        day += dt.timedelta(days=1)
    print("협회 호출", calls, "회, 자료 있는 날", len(days))
    return days


def jumps(days, fund, stored):
    """과표기준가만 튄 값 [(날짜, 직전 날짜, 직전 과표, 새 과표)].
    같은 날짜 저장값과 20% 넘게 다르거나, 20% 넘게 변했는데 기준가는 같은 방향으로 그 절반도 안 움직인 값."""
    before = max((d for d in stored if days and d < min(days)), default=None)
    prev = (before, 0, stored[before]) if before else None  # 저장값에는 기준가가 없다
    bad = []
    for d in sorted(days):
        row = days[d].get(fund)
        if not row or row[3] <= 0:
            continue
        price, tax = row[2], row[3]
        if d in stored:
            if abs(tax / stored[d] - 1) > 0.2:
                bad.append((d, d, stored[d], tax))
        elif prev:
            moved = tax / prev[2] - 1
            follow = price / prev[1] - 1 if prev[1] else 0
            if abs(moved) > 0.2 and follow / moved < 0.5:
                bad.append((d, prev[0], prev[2], tax))
        prev = (d, price, tax)
    return bad


def main(args):
    master = load(MASTER)
    etfs = {e["ticker"]: e for e in master["etfs"]}
    targets = {t: e for t, e in etfs.items() if e["taxType"] in TARGET_TAX}
    old = load(DATA / "index.json", {}).get("etfs", [])
    for label, now, before in (("전체", len(etfs), len(old)),
                               ("과세 대상", len(targets), sum(r[2] in TARGET_TAX for r in old))):
        if now < before * 0.95:
            sys.exit(f"중단: 마스터 {label} 종목 수가 {before} → {now}로 5% 넘게 줄었습니다. data/는 바꾸지 않았습니다.")
    book = load(DATA / "funds.json", {"funds": {}, "manual": [], "unlinked": {}})
    funds = book["funds"]
    series = {t: load(DATA / f"{t}.json", {}).get("base", {}) for t in targets}
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()

    if args:
        start, end = (dt.datetime.strptime(x, "%Y%m%d").date() for x in args)
    else:
        # 마지막 수집일은 정정이 있을 수 있어 다시 받는다
        last = max((max(s) for s in series.values() if s), default=None)
        start, end = dt.date.fromisoformat(last) if last else SINCE, today
    start = max(start, SINCE)
    days = collect(start, end, today, bool(args))

    new = link(targets, days[max(days)], funds) if days else {}
    funds.update(new)
    # 매일 갱신에서 새로 연결한 종목은 상장일부터 다시 받는다
    listed = [dt.datetime.strptime(targets[t]["listingDate"], "%Y/%m/%d").date() for t in new]
    if not args and listed and max(min(listed), SINCE) < start:
        days = {**collect(max(min(listed), SINCE), start - dt.timedelta(days=1), today, True), **days}

    # 한 종목이라도 이상하면 아무 data 파일도 쓰기 전에 멈춘다
    bad = [(t, *b) for t in targets for b in jumps(days, funds.get(t), series[t])]
    if bad:
        for d in {x for b in bad for x in b[1:3]}:  # 다음 실행에서 다시 받도록 캐시를 지운다
            (CACHE / f"{d.replace('-', '')}.json").unlink(missing_ok=True)
        sys.exit("중단: 과표기준가만 크게 바뀐 값이 있습니다. data/는 바꾸지 않았습니다.\n" + "\n".join(
            f"{t} {d}: {was} → {got}" for t, d, _, was, got in bad[:10]))

    changed = 0
    for ticker, e in targets.items():
        fund = funds.get(ticker)
        base = dict(series[ticker])
        for d, rows in days.items():
            if fund in rows and rows[fund][3] > 0:
                base[d] = rows[fund][3]
        if base == series[ticker]:
            continue
        base = dict(sorted(base.items()))
        dump(DATA / f"{ticker}.json", {
            "code": ticker, "name": e["name"], "fund": fund, "source": "금융투자협회 전자공시서비스",
            "first": min(base), "last": max(base), "base": base})
        series[ticker] = base
        changed += 1

    book["unlinked"] = {t: e["fullName"] for t, e in targets.items() if t not in funds}
    dump(DATA / "funds.json", book)
    dump(DATA / "index.json", {
        "asOf": master["meta"].get("dataDate"),
        # [코드, 이름, 과세유형, 상장일, 과표기준가 데이터 유무]
        "etfs": [[c, e["name"], e["taxType"], e["listingDate"].replace("/", "-"), int(bool(series.get(c)))]
                 for c, e in etfs.items()],
    })
    print(f"대상 {len(targets)}종, 데이터 있음 {sum(map(bool, series.values()))}종, 바뀐 파일 {changed}개, "
          f"새 연결 {len(new)}종, 미연결 {len(book['unlinked'])}종")


if __name__ == "__main__":
    main(sys.argv[1:3])
