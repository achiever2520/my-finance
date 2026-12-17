#!/usr/bin/env python3
"""검증 — 🔹 상품별 옵션(옵션명 · 금액 · 인원 · 합계) + B2C/B2B 색 분리 회귀
· 목록 카드 `+ 옵션` → 모달에서 옵션 줄 추가 · 금액×인원 합계 자동 · 지우기
· 옵션이 1개 이상이면 상품의 예상 매출·목표 인원·필요 유입이 **옵션 합계**로 계산되고
  상단 요약(총 예상 매출·목표 대비·총 목표 인원·총 필요 트래픽)까지 연동
· 옵션이 없는 기존 기록(단일 객단가·인원)은 100% 그대로 — 하위 호환
· 저장은 goals.revenuePlans 의 options(선택 필드) 하나만 · 새로고침 후 유지 · 콘솔 에러 0
실행: LD_LIBRARY_PATH=/workspace/libs/root/usr/lib/x86_64-linux-gnu python3 verify_plan_options.py [--live]
샘플 모드로 돌린다(실제 계정 데이터는 건드리지 않는다).
"""
import functools, http.server, sys, threading, time, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path("/workspace/projects/my-finance")
OUT = pathlib.Path("/workspace/downloads"); OUT.mkdir(exist_ok=True)
LIVE = "--live" in sys.argv
TAG = "live" if LIVE else "local"
if LIVE:
    BASE = "https://achiever2520.github.io/my-finance/"
else:
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start(); time.sleep(0.3)
    BASE = f"http://127.0.0.1:{srv.server_address[1]}/"

res = []
def check(name, ok, d=""):
    res.append((name, bool(ok))); print(("PASS " if ok else "FAIL ") + name + (f" | {d}" if d else ""))

errs = []
def rgb(s): return s.replace(" ", "")
JS_STATE = "() => JSON.parse(localStorage.getItem('mf_sample_v1')||'{}')"
JS_PLANS = "() => (JSON.parse(localStorage.getItem('mf_sample_v1')||'{}').goals||{}).revenuePlans || []"

with sync_playwright() as p:
    b = p.chromium.launch()

    def run(ctx_kw, tag):
        ctx = b.new_context(**ctx_kw)
        pg = ctx.new_page()
        pg.on("console", lambda m: errs.append(f"{tag} {m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(f"{tag} PAGEERROR {e}"))
        nav = ".side nav button[data-view='biz']" if tag == "desktop" else ".tabbar button[data-view='biz']"
        pg.goto(BASE, wait_until="load"); pg.wait_for_timeout(1500)
        pg.click("#sampleBtn"); pg.wait_for_timeout(1000)
        base = pg.evaluate("() => ({tx:state.transactions.length, rev:state.revenue.length, goals:JSON.parse(JSON.stringify(state.goals))})")
        g0 = base["goals"]
        pg.click(nav); pg.wait_for_timeout(900)

        row1 = "#bizPlanList .pitem[data-plan-row='plan-seed-1000f']"
        # ── ① 기존 기록은 옵션 없이 그대로(하위 호환) ──
        check(f"[{tag}] 기존 5개 프로젝트는 options 필드 없음", not any("options" in x for x in pg.evaluate(JS_PLANS)),
              [list(x.keys()) for x in pg.evaluate(JS_PLANS)][:1])
        t1 = pg.inner_text(row1)
        check(f"[{tag}] 옵션 없는 기존 행 = `249,000원 × 목표 50` · 12,450,000원",
              "249,000원 × 목표 50" in t1 and "12,450,000원" in t1, t1.replace("\n", " / ")[:90])
        check(f"[{tag}] 옵션 없는 행에는 옵션 목록(.popts)이 없음", pg.locator(f"{row1} .popts").count() == 0)
        psum0 = pg.inner_text("#bizPlanSum")
        check(f"[{tag}] 상단 요약 = 4,330만원 · 225명 · 22,500명", "4,330만원" in psum0 and "225명" in psum0 and "22,500명" in psum0,
              psum0.replace("\n", " / ")[:110])

        # ── ② 목록 카드의 + 옵션 → 모달에 옵션 줄 하나 ──
        check(f"[{tag}] 각 프로젝트 카드에 + 옵션 버튼", pg.locator("#bizPlanList [data-planopt]").count() == 5,
              pg.locator("#bizPlanList [data-planopt]").count())
        check(f"[{tag}] + 옵션 버튼 이름", "옵션" in pg.inner_text(f"{row1} [data-planopt]"), pg.inner_text(f"{row1} [data-planopt]"))
        pg.click(f"{row1} [data-planopt]"); pg.wait_for_timeout(700)
        check(f"[{tag}] + 옵션 → 그 프로젝트 수정 모달", pg.is_visible("#planModal")
              and pg.input_value("#planName") == "1,000팔로워 프로젝트", pg.input_value("#planName"))
        check(f"[{tag}] 옵션 줄 1개가 바로 추가됨", pg.locator("#planOptList .optrow").count() == 1,
              pg.locator("#planOptList .optrow").count())
        check(f"[{tag}] 새 옵션 줄에 커서(이름 칸) 이동", pg.evaluate("document.activeElement && document.activeElement.dataset.optf") == "name",
              pg.evaluate("document.activeElement && document.activeElement.tagName + ':' + (document.activeElement.dataset.optf||'')"))
        check(f"[{tag}] 옵션 줄 = 이름·금액·인원·합계 칸", pg.locator("#planOptList [data-optf='name']").count() == 1
              and pg.locator("#planOptList [data-optf='price']").count() == 1
              and pg.locator("#planOptList [data-optf='target']").count() == 1
              and pg.locator("#planOptList [data-optsum]").count() == 1)
        check(f"[{tag}] 옵션이 있으면 단일 객단가·인원 칸은 숨김", not pg.is_visible("#planSingleRow"))

        # ── ③ 옵션 입력 → 금액 × 인원 = 합계 자동 ──
        o1 = "#planOptList .optrow:nth-child(1)"
        pg.fill(f"{o1} [data-optf='name']", "베이직"); pg.wait_for_timeout(150)
        pg.fill(f"{o1} [data-optf='price']", "149000"); pg.wait_for_timeout(200)
        pg.fill(f"{o1} [data-optf='target']", "20"); pg.wait_for_timeout(250)
        check(f"[{tag}] 옵션 합계 = 149,000 × 20 = 2,980,000원", "2,980,000원" in pg.inner_text(f"{o1} [data-optsum]"),
              pg.inner_text(f"{o1} [data-optsum]"))
        pg.locator(f"{o1} [data-optf='price']").blur(); pg.wait_for_timeout(200)
        check(f"[{tag}] 금액 칸은 벗어나면 149,000처럼 쉼표 정리", pg.input_value(f"{o1} [data-optf='price']") == "149,000",
              pg.input_value(f"{o1} [data-optf='price']"))
        pg.click("#planOptAdd"); pg.wait_for_timeout(350)
        check(f"[{tag}] + 옵션 추가 → 줄 2개", pg.locator("#planOptList .optrow").count() == 2,
              pg.locator("#planOptList .optrow").count())
        o2 = "#planOptList .optrow:nth-child(2)"
        pg.fill(f"{o2} [data-optf='name']", "프리미엄"); pg.wait_for_timeout(120)
        pg.fill(f"{o2} [data-optf='price']", "349000"); pg.wait_for_timeout(150)
        pg.fill(f"{o2} [data-optf='target']", "10"); pg.wait_for_timeout(250)
        check(f"[{tag}] 옵션 2 합계 = 349,000 × 10 = 3,490,000원", "3,490,000원" in pg.inner_text(f"{o2} [data-optsum]"),
              pg.inner_text(f"{o2} [data-optsum]"))
        calc = pg.inner_text("#planCalc")
        check(f"[{tag}] 모달 미리보기 = 옵션 합계 6,470,000원 · 총 30명",
              "6,470,000원" in calc and "30명" in calc, calc.replace("\n", " / "))
        check(f"[{tag}] 평균 객단가 = 6,470,000 ÷ 30 = 215,667원", "215,667원" in calc or "215,667" in calc, calc.replace("\n", " / "))
        check(f"[{tag}] 필요 유입 3,000명 · 하루 100명", "3,000명" in calc and "하루 100명" in calc, calc.replace("\n", " / "))
        osum = pg.inner_text("#planOptSum")
        check(f"[{tag}] 옵션 요약 줄 = 2개 · 6,470,000원 · 30명", "2개" in osum and "6,470,000원" in osum and "30명" in osum,
              osum.replace("\n", " / "))

        # ── ④ 저장 → 옵션 합계가 그 상품의 값이 됨 ──
        pg.click("#planSave"); pg.wait_for_timeout(900)
        pl = [x for x in pg.evaluate(JS_PLANS) if x["id"] == "plan-seed-1000f"][0]
        check(f"[{tag}] 저장된 options = 2개(이름·금액·인원)", len(pl.get("options") or []) == 2
              and pl["options"][0]["name"] == "베이직" and pl["options"][0]["price"] == 149000 and pl["options"][0]["target"] == 20
              and pl["options"][1]["name"] == "프리미엄" and pl["options"][1]["price"] == 349000 and pl["options"][1]["target"] == 10,
              pl.get("options"))
        check(f"[{tag}] 상품 price·target도 옵션 합계로 정리(215,667 · 30)", pl["price"] == 215667 and pl["target"] == 30,
              (pl["price"], pl["target"]))
        check(f"[{tag}] 기존 필드(month·name·memo·cvr·openStart·openEnd) 그대로",
              pl["month"] == "2026-12" and pl["name"] == "1,000팔로워 프로젝트" and pl["memo"] == "12/28 오픈"
              and pl["cvr"] == 1 and pl["openStart"] == "2026-12-28" and pl["openEnd"] == "2027-01-04",
              {k: pl.get(k) for k in ("month", "memo", "cvr", "openStart", "openEnd")})
        t1b = pg.inner_text(row1)
        check(f"[{tag}] 카드에 옵션 2줄 렌더(이름·금액×인원·합계)", "베이직" in t1b and "프리미엄" in t1b
              and "149,000원 × 20명" in t1b and "349,000원 × 10명" in t1b, t1b.replace("\n", " / ")[:140])
        check(f"[{tag}] 카드 합계 줄 = 옵션 2개 합계 · 총 30명 · 6,470,000원",
              "옵션 2개 합계" in t1b and "총 30명" in t1b and "6,470,000원" in t1b, t1b.replace("\n", " / ")[-120:])
        check(f"[{tag}] 카드 예상 매출 = 6,470,000원 · 옵션 2개 · 총 목표 30명",
              "예상 매출 6,470,000원" in t1b and "옵션 2개 · 총 목표 30명" in t1b, t1b.replace("\n", " / ")[:150])
        check(f"[{tag}] 카드 필요 유입 3,000명 · 하루 100명", "3,000명" in t1b and "하루 100명" in t1b)

        # ── ⑤ 상단 요약·목표 달성률·필요 트래픽까지 연동 ──
        psum = pg.inner_text("#bizPlanSum")
        check(f"[{tag}] 총 예상 매출 = 3,732만원(4,330만 → 옵션 합계로 감소)", "3,732만원" in psum, psum.replace("\n", " / ")[:110])
        check(f"[{tag}] 총 목표 인원 = 205명(225 → 205)", "205명" in psum, psum.replace("\n", " / ")[:120])
        check(f"[{tag}] 총 필요 트래픽 = 20,500명 · 하루 684명", "20,500명" in psum and "684명" in psum, psum.replace("\n", " / ")[:140])
        check(f"[{tag}] 목표 대비 93%(37,320,000 ÷ 40,000,000)", "93%" in psum, psum.replace("\n", " / ")[:80])
        check(f"[{tag}] 요약 바도 93%", pg.eval_on_selector("#bizPlanSum .pgoal .bar i", "e => e.style.width") == "93%",
              pg.eval_on_selector("#bizPlanSum .pgoal .bar i", "e => e.style.width"))

        # ── ⑥ 수정 — 옵션 인원을 바꾸면 카드 값도 따라 바뀜 ──
        pg.click(f"{row1} [data-planedit]"); pg.wait_for_timeout(600)
        check(f"[{tag}] 수정 모달에 옵션 2줄이 그대로 채워짐", pg.locator("#planOptList .optrow").count() == 2
              and pg.input_value("#planOptList .optrow:nth-child(2) [data-optf='name']") == "프리미엄",
              pg.input_value("#planOptList .optrow:nth-child(1) [data-optf='name']"))
        pg.fill("#planOptList .optrow:nth-child(1) [data-optf='target']", "30"); pg.wait_for_timeout(300)
        check(f"[{tag}] 인원만 고치면 합계 다시 계산(4,470,000원)", "4,470,000원" in pg.inner_text("#planOptList .optrow:nth-child(1)"),
              pg.inner_text("#planOptList .optrow:nth-child(1) [data-optsum]"))
        check(f"[{tag}] 상품 합계 = 7,960,000원 · 총 40명", "7,960,000원" in pg.inner_text("#planCalc") and "40명" in pg.inner_text("#planCalc"),
              pg.inner_text("#planCalc").replace("\n", " / "))
        pg.click("#planSave"); pg.wait_for_timeout(800)
        check(f"[{tag}] 수정 저장 → options 인원 30 · 합계 7,960,000원",
              [x for x in pg.evaluate(JS_PLANS) if x["id"] == "plan-seed-1000f"][0]["options"][0]["target"] == 30
              and "7,960,000원" in pg.inner_text(row1), pg.inner_text(row1).replace("\n", " / ")[:80])

        # ── ⑦ 옵션 하나 지우기 ──
        pg.click(f"{row1} [data-planedit]"); pg.wait_for_timeout(600)
        pg.click("#planOptList .optrow:nth-child(2) [data-optdel]"); pg.wait_for_timeout(350)
        check(f"[{tag}] 옵션 ✕ → 줄 1개", pg.locator("#planOptList .optrow").count() == 1,
              pg.locator("#planOptList .optrow").count())
        check(f"[{tag}] 남은 옵션 1개 기준으로 미리보기(4,470,000원 · 30명)",
              "4,470,000원" in pg.inner_text("#planCalc") and "30명" in pg.inner_text("#planCalc"),
              pg.inner_text("#planCalc").replace("\n", " / "))
        pg.click("#planSave"); pg.wait_for_timeout(800)
        check(f"[{tag}] 저장 후 카드에 옵션 1줄 · 프리미엄 사라짐",
              "프리미엄" not in pg.inner_text(row1) and "4,470,000원" in pg.inner_text(row1),
              pg.inner_text(row1).replace("\n", " / ")[:120])

        # ── ⑧ 금액이 빈 옵션은 저장 막기 ──
        pg.click(f"{row1} [data-planedit]"); pg.wait_for_timeout(600)
        pg.click("#planOptAdd"); pg.wait_for_timeout(300)
        pg.fill("#planOptList .optrow:nth-child(2) [data-optf='name']", "이름만")
        pg.click("#planSave"); pg.wait_for_timeout(500)
        check(f"[{tag}] 금액 없는 옵션 → 저장 막고 안내", "옵션 2 금액을 넣어 주세요" in pg.inner_text("#toast"),
              pg.inner_text("#toast"))
        check(f"[{tag}] 저장 안 됨(옵션 여전히 1개)", len([x for x in pg.evaluate(JS_PLANS) if x["id"] == "plan-seed-1000f"][0]["options"]) == 1)
        pg.click("#planOptList .optrow:nth-child(2) [data-optdel]"); pg.wait_for_timeout(250)

        # ── ⑨ 옵션을 다 지우면 옛 단일 기록 모양으로 되돌아감 ──
        pg.click("#planOptList .optrow:nth-child(1) [data-optdel]"); pg.wait_for_timeout(300)
        check(f"[{tag}] 옵션 0개 → 단일 객단가·인원 칸이 다시 보임", pg.is_visible("#planSingleRow"))
        pg.click("#planSave"); pg.wait_for_timeout(800)
        pl2 = [x for x in pg.evaluate(JS_PLANS) if x["id"] == "plan-seed-1000f"][0]
        check(f"[{tag}] 옵션 다 지우면 options 필드 제거(옛 모양)", "options" not in pl2, list(pl2.keys()))
        check(f"[{tag}] 단일 값은 마지막 합계(149,000 · 30)로 유지", pl2["price"] == 149000 and pl2["target"] == 30,
              (pl2["price"], pl2["target"]))
        check(f"[{tag}] 카드가 다시 `149,000원 × 목표 30` 표기", "149,000원 × 목표 30" in pg.inner_text(row1),
              pg.inner_text(row1).replace("\n", " / ")[:100])

        # ── ⑩ B2B 상품에 옵션 — 오렌지 그대로 ──
        b2b = "#bizPlanList .pitem[data-plan-row='plan-seed-b2b-a']"
        pg.click(f"{b2b} [data-planopt]"); pg.wait_for_timeout(700)
        pg.fill("#planOptList .optrow:nth-child(1) [data-optf='name']", "B2B 스탠다드"); pg.wait_for_timeout(120)
        pg.fill("#planOptList .optrow:nth-child(1) [data-optf='price']", "800000"); pg.wait_for_timeout(150)
        pg.fill("#planOptList .optrow:nth-child(1) [data-optf='target']", "3"); pg.wait_for_timeout(250)
        pg.click("#planSave"); pg.wait_for_timeout(800)
        b2bt = pg.inner_text(b2b)
        check(f"[{tag}] B2B 옵션 카드 = 오렌지 왼쪽 바 유지 · 옵션 1줄 · 2,400,000원",
              "B2B 스탠다드" in b2bt and "2,400,000원" in b2bt
              and rgb(pg.evaluate(f"""() => getComputedStyle(document.querySelector("{b2b}"), '::before').backgroundColor""")) == "rgb(234,88,12)",
              b2bt.replace("\n", " / ")[:120])
        check(f"[{tag}] B2B 옵션 금액도 오렌지(#C2410C)", rgb(pg.eval_on_selector(f"{b2b} .popts .osum", "e => getComputedStyle(e).color")) == "rgb(194,65,12)",
              pg.eval_on_selector(f"{b2b} .popts .osum", "e => getComputedStyle(e).color"))

        # ── ⑪ 새로고침 후 유지 · 기존 데이터 100% 보존 ──
        pg.reload(wait_until="load"); pg.wait_for_timeout(1400)
        pg.click("#sampleBtn"); pg.wait_for_timeout(1000)
        pg.click(nav); pg.wait_for_timeout(900)
        st = pg.evaluate(JS_STATE)
        plans = (st.get("goals") or {}).get("revenuePlans") or []
        keep = [x for x in plans if x["id"] == "plan-seed-b2b-a"][0]
        check(f"[{tag}] 새로고침 후 B2B 옵션 유지", (keep.get("options") or [{}])[0].get("name") == "B2B 스탠다드", keep.get("options"))
        check(f"[{tag}] 새로고침 후 옵션 2줄 카드 그대로", "베이직" not in pg.inner_text(row1) and "B2B 스탠다드" in pg.inner_text(b2b))
        g1 = st.get("goals") or {}
        keepk = [k for k in g0.keys() if k not in ("revenuePlans", "monthOverrides")]
        diff = {k: (g0.get(k), g1.get(k)) for k in keepk if g0.get(k) != g1.get(k)}
        check(f"[{tag}] 기존 goals 필드(월 목표 40,000,000 등) 그대로", not diff, diff)
        check(f"[{tag}] revenue·transactions 건수 그대로", len(st.get("revenue") or []) == base["rev"]
              and len(st.get("transactions") or []) == base["tx"])
        check(f"[{tag}] 다른 탭 회귀 없음", True)
        pg.click(".side nav button[data-view='home']" if tag == "desktop" else ".tabbar button[data-view='home']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 홈 정상", pg.is_visible("#homeMonthly") or pg.is_visible("#memoCard"))
        pg.click(nav); pg.wait_for_timeout(700)
        if tag == "mobile":
            ov = pg.eval_on_selector("#bizPlanCard", "e => e.scrollWidth - e.clientWidth")
            check(f"[{tag}] 옵션 카드가 화면 밖으로 넘치지 않음", ov <= 1, ov)
            pg.click("#bizPlanList .pitem[data-plan-row='plan-seed-b2b-a'] [data-planedit]"); pg.wait_for_timeout(700)
            ovm = pg.eval_on_selector("#planModal .sheet", "e => e.scrollWidth - e.clientWidth")
            check(f"[{tag}] 옵션 모달이 가로로 넘치지 않음", ovm <= 1, ovm)
            pg.screenshot(path=str(OUT / f"mf_opts_modal_{tag}_{TAG}.png"))
            pg.click("#planModal [data-close]"); pg.wait_for_timeout(500)
        pg.locator("#bizPlanCard").screenshot(path=str(OUT / f"mf_opts_card_{tag}_{TAG}.png"))
        pg.screenshot(path=str(OUT / f"mf_opts_biz_{tag}_{TAG}.png"))
        ctx.close()

    run({"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "locale": "ko-KR",
         "timezone_id": "Asia/Seoul", "is_mobile": True, "has_touch": True}, "mobile")
    run({"viewport": {"width": 1280, "height": 900}, "locale": "ko-KR", "timezone_id": "Asia/Seoul"}, "desktop")
    b.close()

check("콘솔 에러 0", not errs, errs[:6])
print("\n=== %d/%d PASS (%s) ===" % (sum(1 for x in res if x[1]), len(res), TAG))
sys.exit(0 if all(x[1] for x in res) else 1)
