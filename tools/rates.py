# 한국은행 ECOS 731Y001(주요국 통화의 대원화환율, 일별 매매기준율)을 rates.json에 저장. 하나라도 못 받으면 저장하지 않음
import json, os, sys, time, datetime as D, urllib.request
KEY = os.environ.get("ECOS_API_KEY") or "sample"   # sample 키는 한 번에 10건이라 2주씩 나눠 받음
ITEM = {"USD":"0000001","JPY":"0000002","EUR":"0000003","CNY":"0000053","GBP":"0000012","HKD":"0000015","SGD":"0000024","AUD":"0000017","CAD":"0000013","CHF":"0000014","TWD":"0000031","THB":"0000028","VND":"0000035","IDR":"0000029"}
UNIT100 = {"JPY","VND","IDR"}
FILE = "rates.json"; START = D.date(2023, 12, 18)
today = (D.datetime.now(D.timezone.utc) + D.timedelta(hours=9)).date()
old = json.load(open(FILE, encoding="utf8")) if os.path.exists(FILE) else {"r": {}}

def get(code, a, b):
    u = f"https://ecos.bok.or.kr/api/StatisticSearch/{KEY}/json/kr/1/10/731Y001/D/{a:%Y%m%d}/{b:%Y%m%d}/{code}"
    err = None
    for n in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "tax-portal-rates"}), timeout=30) as f: j = json.load(f)
            if "StatisticSearch" in j:
                s = j["StatisticSearch"]
                if int(s["list_total_count"]) != len(s["row"]): raise RuntimeError(f"건수 다름 {s['list_total_count']} {len(s['row'])}")
                return s["row"]
            if j.get("RESULT", {}).get("CODE") == "INFO-200":   # 해당 기간 자료 없음(연휴). 일시 오류일 수 있어 한 번 더 확인
                if n: return []
                time.sleep(2); continue
            raise RuntimeError(json.dumps(j, ensure_ascii=False)[:200])
        except Exception as e: err = e; time.sleep(2 + 4 * n)
    if err is None: return []
    raise SystemExit(f"한국은행 자료를 받지 못함: {code} {a} {b} {err}")

out = {}
for cur, code in ITEM.items():
    have = dict(old["r"].get(cur, {})); a = D.datetime.strptime(max(have), "%Y%m%d").date() - D.timedelta(days=9) if have else START
    while a <= today:
        b = min(a + D.timedelta(days=11), today)   # 12일 안에는 영업일이 최대 10일
        for r in get(code, a, b):
            if r["ITEM_CODE1"] != code or r["UNIT_NAME"].strip() != "원": raise SystemExit(f"항목이 다름: {r}")
            if ("100" in r["ITEM_NAME1"]) != (cur in UNIT100): raise SystemExit(f"단위가 다름: {r['ITEM_NAME1']}")
            v = float(r["DATA_VALUE"])
            if v <= 0: raise SystemExit(f"값이 이상함: {r}")
            have[r["TIME"]] = v
        a = b + D.timedelta(days=1); time.sleep(0.15)
    out[cur] = dict(sorted(have.items()))
# 모든 통화는 같은 날 고시되므로 한 통화만 빠진 날이 있으면 그 날짜를 다시 받고, 그래도 없으면 저장하지 않음
days = set().union(*out.values())
for cur, v in out.items():
    for d in sorted(days - set(v)):
        x = D.datetime.strptime(d, "%Y%m%d").date()
        for n in range(4):
            row = get(ITEM[cur], x, x)
            if row: v[d] = float(row[0]["DATA_VALUE"]); break
            time.sleep(3)
        if d not in v and d != max(days): raise SystemExit(f"빠진 날짜: {cur} {d}")   # 오늘치는 통화마다 올라오는 시각이 다를 수 있음
    out[cur] = dict(sorted(v.items()))
if out == old["r"]: print("바뀐 환율 없음"); sys.exit()
rows = ",\n".join(f'"{c}":' + json.dumps(v, separators=(",", ":")) for c, v in out.items())
open(FILE, "w", encoding="utf8").write('{"src":"한국은행 ECOS 731Y001 매매기준율","r":{\n' + rows + "\n}}\n")
print({c: (len(v), max(v)) for c, v in out.items()})
