#!/usr/bin/env python3
"""검증 — 🎨 사업·매출 컬러·위계 리디자인 + 🎯 다음 달 목표 + 📅 프로젝트 오픈 달력
· 목표 카드: 딥 네이비 히어로(흰 숫자·블루/그린 진행 바) / 수익구조: 중립 바탕 + 화이트 KPI + B2C(블루)·B2B(오렌지) 틴트·테두리·왼쪽 바·배지
· 입금·월별·채널 카드: 화이트 + 타이틀 배지 + 상단 컬러 라인
· 목표 카드 › 로 2027-01 … 2027-12(12개월 뒤)까지 이동 + 달별 목표 저장(goals.monthOverrides)
· + 프로젝트: 오픈 시작일·마감일(선택, 미입력=상시) → 📅 오픈 달력에 기간 막대(달 넘어가면 ↳ 이어짐)
· 막대·날짜를 누르면 그 프로젝트 수정 모달 / 데이터 100% 보존 / 콘솔 에러 0
실행: LD_LIBRARY_PATH=/workspace/libs/root/usr/lib/x86_64-linux-gnu python3 verify_biz_design.py [--live]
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
def hue_gap(a, b):
    """두 hex 색의 색상각(H) 차이 — 한색 계열끼리 붙어 있던 예전 문제를 잡기 위한 검사"""
    import colorsys
    def h(x):
        x = x.lstrip("#"); r, g, bl = (int(x[i:i+2], 16) / 255 for i in (0, 2, 4))
        return colorsys.rgb_to_hsv(r, g, bl)[0] * 360
    d = abs(h(a) - h(b))
    return min(d, 360 - d)
JS_STATE = "() => JSON.parse(localStorage.getItem('mf_sample_v1')||'{}')"
PREV = ""  # 색 계산 도우미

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

        # ── ① 컬러·위계 — 목표는 딥 네이비 히어로, 수익구조는 블루 틴트 + 화이트 KPI ──
        goal_bg = pg.eval_on_selector("#bizGoalCard", "e => getComputedStyle(e).backgroundImage")
        goal_ink = pg.eval_on_selector("#bizGoalCard", "e => getComputedStyle(e).color")
        check(f"[{tag}] 🎯 목표 카드 = 딥 네이비 히어로(그라데이션)", "linear-gradient" in goal_bg, goal_bg[:60])
        check(f"[{tag}] 목표 카드 글자 = 흰색", goal_ink.replace(" ", "") in ("rgb(255,255,255)", "rgb(255,255,255,)"), goal_ink)
        numcol = pg.eval_on_selector("#bizGoalLabel", "e => getComputedStyle(e).color")
        check(f"[{tag}] 목표 숫자 흰색·굵게", numcol.replace(" ", "") == "rgb(255,255,255)"
              and int(pg.eval_on_selector("#bizGoalLabel", "e => getComputedStyle(e).fontWeight")) >= 700, numcol)
        barbg = pg.eval_on_selector("#bizGoalBar", "e => getComputedStyle(e).backgroundImage")
        check(f"[{tag}] 진행 바 = 블루→그린 그라데이션", "linear-gradient" in barbg and ("49, 130, 246" in barbg or "34, 211, 165" in barbg), barbg[:70])
        plan_bg = pg.eval_on_selector("#bizPlanCard", "e => getComputedStyle(e).backgroundColor")
        plan_img = pg.eval_on_selector("#bizPlanCard", "e => getComputedStyle(e).backgroundImage")
        plan_bd = pg.eval_on_selector("#bizPlanCard", "e => getComputedStyle(e).borderTopColor")
        check(f"[{tag}] 📊 수익구조 카드 = 중립 바탕(블루·보라 틴트 아님)", rgb(plan_bg) != "rgb(255,255,255)" and plan_img != "none", f"{plan_bg} / {plan_img[:40]}")
        check(f"[{tag}] 수익구조 테두리 = 중립 #E4E9F1", rgb(plan_bd) == "rgb(228,233,241)", plan_bd)
        kpi_bg = pg.eval_on_selector("#bizPlanSum .psum > div", "e => getComputedStyle(e).backgroundColor")
        check(f"[{tag}] 안쪽 요약 KPI = 선명한 화이트", rgb(kpi_bg) == "rgb(255,255,255)", kpi_bg)
        body_bg = pg.eval_on_selector("body", "e => getComputedStyle(e).backgroundColor")
        check(f"[{tag}] 페이지 바탕 = 쿨그레이(화이트 아님)", rgb(body_bg) != "rgb(255,255,255)" and rgb(body_bg).startswith("rgb(23"), body_bg)
        cbd = pg.eval_on_selector("#bizDetail", "e => getComputedStyle(e).borderTopWidth + ' ' + getComputedStyle(e).borderTopColor")
        check(f"[{tag}] 입금 카드 상단 블루 라인", cbd.startswith("3px") and "49, 130, 246" in cbd, cbd)
        check(f"[{tag}] 섹션 타이틀 배지", pg.locator("#bizDetail .secb").count() == 1 and pg.locator("#bizMonthly .secb").count() == 1
              and pg.locator("#bizChannelCard .secb").count() == 1)

        # ── ② 성취자 B2C / 에스플립 B2B 컬러 바·칩 — 블루 vs 앰버 오렌지로 확실히 분리 ──
        rows = pg.evaluate("""() => Array.from(document.querySelectorAll('#bizPlanList .pitem')).map(e => ({
            id: e.dataset.planRow, cls: e.className,
            bar: getComputedStyle(e, '::before').backgroundColor,
            bg: getComputedStyle(e).backgroundColor,
            bd: getComputedStyle(e).borderTopColor,
            ink: getComputedStyle(e.querySelector('.kchip')).color,
            chipbg: getComputedStyle(e.querySelector('.kchip')).backgroundColor,
            chip: (e.querySelector('.kchip') || {}).textContent || '' }))""")
        b2c = [r for r in rows if "에스플립" not in r["id"] and "b2b" not in r["cls"]]
        b2b = [r for r in rows if "b2b" in r["cls"]]
        check(f"[{tag}] B2C 행 3개 = 블루(#2563EB) 왼쪽 바 · 블루 틴트 · #DBEAFE 테두리 · B2C 칩",
              len(b2c) == 3 and all(rgb(r["bar"]) == "rgb(37,99,235)" and rgb(r["bg"]) == "rgb(239,246,255)"
                                    and rgb(r["bd"]) == "rgb(219,234,254)" and r["chip"] == "B2C" for r in b2c),
              [(r["bar"], r["bg"], r["bd"]) for r in b2c][:2])
        check(f"[{tag}] B2B 행 2개 = 앰버 오렌지(#EA580C) 왼쪽 바 · #FFF7ED 틴트 · #FED7AA 테두리 · B2B 칩",
              len(b2b) == 2 and all(rgb(r["bar"]) == "rgb(234,88,12)" and rgb(r["bg"]) == "rgb(255,247,237)"
                                    and rgb(r["bd"]) == "rgb(254,215,170)" and r["chip"] == "B2B" for r in b2b),
              [(r["bar"], r["bg"], r["bd"]) for r in b2b])
        check(f"[{tag}] B2C 칩 글자 #1D4ED8 · B2B 칩 글자 #C2410C",
              all(rgb(r["ink"]) == "rgb(29,78,216)" for r in b2c) and all(rgb(r["ink"]) == "rgb(194,65,12)" for r in b2b),
              (b2c[0]["ink"], b2b[0]["ink"]))
        check(f"[{tag}] B2C 금액 = 블루 · B2B 금액 = 오렌지",
              all(rgb(pg.eval_on_selector(f"[data-plan-row='{r['id']}'] .pamt", "e => getComputedStyle(e).color")) == "rgb(29,78,216)" for r in b2c)
              and all(rgb(pg.eval_on_selector(f"[data-plan-row='{r['id']}'] .pamt", "e => getComputedStyle(e).color")) == "rgb(194,65,12)" for r in b2b))
        check(f"[{tag}] 목록 행에 오픈 기간 배지(12/28~1/4 · 8일 · 상시)",
              "12/28~1/4 · 8일" in pg.inner_text("#bizPlanList") and pg.inner_text("#bizPlanList").count("상시") >= 4,
              pg.inner_text("#bizPlanList")[:80].replace("\n", " / "))

        # ── ③ 🎯 목표 카드 — 다음 달(2027-01)로 이동 + 그 달 목표 저장 ──
        check(f"[{tag}] 기본 = 이번 달(12월)", pg.evaluate("bizMonth") == "2026-12", pg.evaluate("bizMonth"))
        nextbtn = pg.locator("#bizMNav [data-mstep='1']")
        check(f"[{tag}] 목표 카드 › 활성(막혀 있지 않음)", nextbtn.is_enabled())
        nextbtn.click(); pg.wait_for_timeout(600)
        check(f"[{tag}] › → 2027년 1월", pg.evaluate("bizMonth") == "2027-01" and "27.1" in pg.inner_text("#bizMNav .mlab"),
              f"{pg.evaluate('bizMonth')} / {pg.inner_text('#bizMNav .mlab')}")
        check(f"[{tag}] 1월 목표 라벨 = 기본 목표 40,000,000원(이 달 전용 아님)",
              "40,000,000원" in pg.inner_text("#bizGoalLabel") and "기본 목표" in pg.inner_text("#bizGoalMonth"),
              f"{pg.inner_text('#bizGoalLabel')} / {pg.inner_text('#bizGoalMonth')}")
        pg.fill("#bizGoalInput", "12000000"); pg.click("#bizGoalSave"); pg.wait_for_timeout(700)
        st = pg.evaluate(JS_STATE); ov = (st.get("goals") or {}).get("monthOverrides") or {}
        check(f"[{tag}] 1월 목표 저장 → monthOverrides['2027-01'].revenue = 12,000,000",
              (ov.get("2027-01") or {}).get("revenue") == 12000000, ov)
        check(f"[{tag}] 이번 달(2026-12) 목표는 건드리지 않음", "2026-12" not in ov, ov)
        check(f"[{tag}] 저장 토스트에 2027년 1월", "2027년 1월" in pg.inner_text("#toast"), pg.inner_text("#toast"))
        check(f"[{tag}] 1월 카드 = 12,000,000원 · 이 달만",
              "12,000,000원" in pg.inner_text("#bizGoalLabel") and "이 달만" in pg.inner_text("#bizGoalMonth"),
              f"{pg.inner_text('#bizGoalLabel')} / {pg.inner_text('#bizGoalMonth')}")
        pg.screenshot(path=str(OUT / f"mf_goal_nextmonth_{tag}_{TAG}.png"))

        # 12개월 뒤까지 계속 갈 수 있는지
        steps = 0
        while pg.locator("#bizMNav [data-mstep='1']").is_enabled() and steps < 24:
            pg.locator("#bizMNav [data-mstep='1']").click(); pg.wait_for_timeout(260); steps += 1
        check(f"[{tag}] › 로 12개월 뒤(2027-12)까지 이동", pg.evaluate("bizMonth") == "2027-12" and steps == 11,
              f"2027-01 + {steps} → {pg.evaluate('bizMonth')}")
        check(f"[{tag}] 마지막 달에서는 ›가 막힘", not pg.locator("#bizMNav [data-mstep='1']").is_enabled())
        back = 0
        while pg.evaluate("bizMonth") != "2026-12" and back < 24:
            pg.locator("#bizMNav [data-mstep='-1']").click(); pg.wait_for_timeout(240); back += 1
        check(f"[{tag}] ‹ 로 이번 달 복귀", pg.evaluate("bizMonth") == "2026-12", pg.evaluate("bizMonth"))
        check(f"[{tag}] 이번 달 목표는 여전히 40,000,000원", "40,000,000원" in pg.inner_text("#bizGoalLabel"))

        # ── ④ 📅 오픈 달력 ──
        pg.click("#bizPlanView [data-pview='cal']"); pg.wait_for_timeout(700)
        check(f"[{tag}] [📅 오픈 달력] 전환 — 달력 보이고 목록은 숨김",
              pg.is_visible("#bizCal") and not pg.is_visible("#bizPlanList"))
        check(f"[{tag}] 전환 버튼 aria-selected", pg.get_attribute("#bizPlanView [data-pview='cal']", "aria-selected") == "true")
        calhead = pg.inner_text("#bizCal .cal-h")
        check(f"[{tag}] 달력 제목 = 2026년 12월", "2026년 12월" in calhead, calhead.replace("\n", " "))
        check(f"[{tag}] 요일 7칸", pg.locator("#bizCal .cal-dow i").count() == 7)
        check(f"[{tag}] 12월 날짜 30·31 있음", pg.locator("#bizCal [data-calday='2026-12-31']").count() == 1)
        bars = pg.locator("#bizCal .cal-bar")
        check(f"[{tag}] 기간 프로젝트 막대 1개", bars.count() == 1, bars.count())
        bar = pg.locator("#bizCal .cal-bar[data-calplan='plan-seed-1000f']")
        check(f"[{tag}] 1,000팔로워 막대 = 블루 그라데이션",
              "linear-gradient" in pg.eval_on_selector("#bizCal .cal-bar", "e => getComputedStyle(e).backgroundImage"))
        check(f"[{tag}] 막대 글자 = 이름 + 8일", "1,000팔로워" in bar.inner_text() and "8일" in bar.inner_text(), bar.inner_text())
        bb = bar.bounding_box()
        c28 = pg.locator("#bizCal [data-calday='2026-12-28']").bounding_box()
        c02 = pg.locator("#bizCal [data-calday='2027-01-02']").bounding_box()
        check(f"[{tag}] 막대가 12/28 칸 왼쪽 ~ 1/2 칸 오른쪽에 맞춰짐(날짜 칸 위)",
              bb and c28 and c02 and abs(bb["x"] - c28["x"]) <= 2 and abs((bb["x"] + bb["width"]) - (c02["x"] + c02["width"])) <= 2
              and bb["y"] >= c28["y"] + c28["height"] - 2,
              f"bar {round(bb['x']) if bb else '?'}~{round((bb['x']+bb['width']) if bb else 0)} vs 28 {round(c28['x']) if c28 else '?'} / 1·2 {round((c02['x']+c02['width']) if c02 else '?')}")
        act = pg.eval_on_selector("#bizCal [data-calday='2026-12-29']", "e => e.className")
        check(f"[{tag}] 오픈 중인 날 = 표시(.act) + 점", "act" in act and pg.locator("#bizCal [data-calday='2026-12-29'] .dot").count() == 1, act)
        check(f"[{tag}] 상시 오픈 칩 4개", pg.locator("#bizCal .cal-chip").count() == 4, pg.locator("#bizCal .cal-chip").count())
        check(f"[{tag}] 범례 — 성취자 B2C · 에스플립 B2B",
              "성취자 B2C" in pg.inner_text("#bizCal .cal-legend") and "에스플립 B2B" in pg.inner_text("#bizCal .cal-legend"))
        # 달력에서도 B2C=블루 / B2B=오렌지로 똑같이 갈리는지
        lg = pg.eval_on_selector_all("#bizCal .cal-legend i", "els => els.map(e => getComputedStyle(e).backgroundColor)")
        check(f"[{tag}] 범례 색 = 블루·오렌지(#2563EB · #EA580C)",
              [rgb(x) for x in lg] == ["rgb(37,99,235)", "rgb(234,88,12)"], lg)
        cc = pg.eval_on_selector_all("#bizCal .cal-chip", """els => els.map(e => ({t:e.textContent.trim(), bg:getComputedStyle(e).backgroundColor,
              col:getComputedStyle(e).color, bd:getComputedStyle(e).borderTopColor}))""")
        cc2 = [c for c in cc if c["t"].startswith("B2C")]
        cb2 = [c for c in cc if c["t"].startswith("B2B")]
        check(f"[{tag}] 상시 칩 B2C = #EFF6FF 바탕·#1D4ED8 글자·#DBEAFE 테두리",
              len(cc2) == 2 and all(rgb(c["bg"]) == "rgb(239,246,255)" and rgb(c["col"]) == "rgb(29,78,216)"
                                    and rgb(c["bd"]) == "rgb(219,234,254)" for c in cc2), cc2[:1])
        check(f"[{tag}] 상시 칩 B2B = #FFF7ED 바탕·#C2410C 글자·#FED7AA 테두리",
              len(cb2) == 2 and all(rgb(c["bg"]) == "rgb(255,247,237)" and rgb(c["col"]) == "rgb(194,65,12)"
                                    and rgb(c["bd"]) == "rgb(254,215,170)" for c in cb2), cb2[:1])
        dots = pg.eval_on_selector_all("#bizCal .cal-d .dot", "els => els.map(e => getComputedStyle(e).backgroundColor)")
        check(f"[{tag}] 날짜 점 색 = B2C 블루(#2563EB)", dots and all(rgb(x) == "rgb(37,99,235)" for x in dots), dots[:3])
        check(f"[{tag}] B2C·B2B 색상이 색상환에서 확실히 분리(색상각 90도 이상)", hue_gap("#2563EB", "#EA580C") >= 90,
              round(hue_gap("#2563EB", "#EA580C"), 1))
        if tag == "mobile":
            ov = pg.eval_on_selector("#bizCal", "e => e.scrollWidth - e.clientWidth")
            check(f"[{tag}] 달력이 화면 밖으로 넘치지 않음", ov <= 1, ov)
        pg.locator("#bizPlanCard").screenshot(path=str(OUT / f"mf_cal_dec_{tag}_{TAG}.png"))

        # 막대 클릭 → 그 프로젝트 수정 모달
        bar.click(); pg.wait_for_timeout(600)
        check(f"[{tag}] 막대 클릭 → 수정 모달", pg.is_visible("#planModal") and "수정" in pg.inner_text("#planModalTitle"),
              pg.inner_text("#planModalTitle"))
        check(f"[{tag}] 모달에 이름·오픈 시작일·마감일 채워짐",
              pg.input_value("#planName") == "1,000팔로워 프로젝트" and pg.input_value("#planStart") == "2026-12-28"
              and pg.input_value("#planEnd") == "2027-01-04",
              f"{pg.input_value('#planName')} / {pg.input_value('#planStart')} / {pg.input_value('#planEnd')}")
        check(f"[{tag}] 모달 기간 미리보기 = 12/28~1/4 · 8일", "12/28~1/4 · 8일" in pg.inner_text("#planPeriodHint"),
              pg.inner_text("#planPeriodHint"))
        pg.click("#planModal [data-close]"); pg.wait_for_timeout(500)

        # 날짜 클릭 — 1개면 바로 모달, 0개면 그 날 목록
        pg.click("#bizCal [data-calday='2026-12-29']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 날짜(12/29) 클릭 → 프로젝트 1개라 바로 모달",
              pg.is_visible("#planModal") and pg.input_value("#planName") == "1,000팔로워 프로젝트",
              pg.input_value("#planName") if pg.is_visible("#planModal") else "no modal")
        pg.click("#planModal [data-close]"); pg.wait_for_timeout(500)
        pg.click("#bizCal [data-calday='2026-12-05']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 오픈 0개 날 → 아래에 '오픈 중 0개' 안내",
              "오픈 중 0개" in pg.inner_text("#bizCal") and "이 날은 오픈 중인 프로젝트가 없어요" in pg.inner_text("#bizCal"))
        check(f"[{tag}] 모달은 열리지 않음", not pg.is_visible("#planModal"))

        # 다음 달(2027-01)로 — 달을 넘어가는 기간이 ↳로 이어짐
        pg.click("#bizCal [data-mstep='1']"); pg.wait_for_timeout(700)
        check(f"[{tag}] 달력 › → 2027년 1월", "2027년 1월" in pg.inner_text("#bizCal .cal-h"), pg.inner_text("#bizCal .cal-h"))
        jan_bars = pg.eval_on_selector_all("#bizCal .cal-bar", "els => els.map(e => e.innerText)")
        check(f"[{tag}] 1월에도 막대(이어지는 구간 ↳)",
              len(jan_bars) >= 1 and any("↳" in b for b in jan_bars) and any("1,000팔로워" in b for b in jan_bars), jan_bars)
        pg.locator("#bizCal").screenshot(path=str(OUT / f"mf_cal_jan_{tag}_{TAG}.png"))
        pg.click("#bizCal [data-mstep='-1']"); pg.wait_for_timeout(600)

        # ── ⑤ + 프로젝트 — 기간 넣고 저장 → 달력에 새 막대(바이올렛) ──
        pg.click("#bizPlanAdd"); pg.wait_for_timeout(600)
        check(f"[{tag}] 모달에 오픈 시작일·마감일 입력칸", pg.is_visible("#planStart") and pg.is_visible("#planEnd"))
        pg.click("#planMonthChips [data-pmmonth='2027-02']"); pg.wait_for_timeout(250)
        pg.fill("#planName", "에스플립 B2B 2월 캠페인"); pg.fill("#planMemo", "2월 한정")
        pg.fill("#planPrice", "1000000"); pg.fill("#planTarget", "4")
        pg.fill("#planStart", "2027-02-10"); pg.fill("#planEnd", "2027-02-20"); pg.wait_for_timeout(250)
        check(f"[{tag}] 기간 미리보기 = 2/10~2/20 · 11일", "2/10~2/20 · 11일" in pg.inner_text("#planPeriodHint"),
              pg.inner_text("#planPeriodHint"))
        pg.click("#planSave"); pg.wait_for_timeout(900)
        st = pg.evaluate(JS_STATE); plans = (st.get("goals") or {}).get("revenuePlans") or []
        np_ = [x for x in plans if x.get("month") == "2027-02"]
        check(f"[{tag}] openStart·openEnd 선택 필드로 저장(기존 필드 그대로)",
              np_ and np_[0].get("openStart") == "2027-02-10" and np_[0].get("openEnd") == "2027-02-20"
              and np_[0].get("price") == 1000000 and np_[0].get("name") == "에스플립 B2B 2월 캠페인",
              np_[0] if np_ else None)
        check(f"[{tag}] 저장 후 그 달로 이동", pg.evaluate("bizMonth") == "2027-02", pg.evaluate("bizMonth"))
        pg.click("#bizPlanView [data-pview='cal']"); pg.wait_for_timeout(700)
        nb = pg.eval_on_selector_all("#bizCal .cal-bar", "els => els.map(e => ({t:e.innerText, bg:getComputedStyle(e).backgroundImage, col:getComputedStyle(e).gridColumnStart+'-'+getComputedStyle(e).gridColumnEnd}))")
        check(f"[{tag}] 2027-02 달력에 새 막대", "2027년 2월" in pg.inner_text("#bizCal .cal-h") and len(nb) >= 1,
              (pg.inner_text("#bizCal .cal-h"), len(nb)))
        check(f"[{tag}] B2B 막대 = 오렌지 · 11일",
              all("234, 88, 12" in x["bg"] for x in nb) and any("11일" in x["t"] for x in nb), nb[:2])
        pg.locator("#bizPlanCard").screenshot(path=str(OUT / f"mf_cal_feb_{tag}_{TAG}.png"))

        # ── ⑥ 기간 검증 — 마감이 시작보다 빠르면 저장 안 됨 / 시작만 넣으면 하루 ──
        pg.click("#bizPlanAdd"); pg.wait_for_timeout(500)
        pg.click("#planMonthChips [data-pmmonth='2027-03']"); pg.wait_for_timeout(200)
        pg.fill("#planName", "잘못된 기간 테스트"); pg.fill("#planPrice", "100000"); pg.fill("#planTarget", "1")
        pg.fill("#planStart", "2027-03-10"); pg.fill("#planEnd", "2027-03-01"); pg.wait_for_timeout(250)
        check(f"[{tag}] 마감<시작이면 경고", "마감일이 오픈 시작일보다 빨라요" in pg.inner_text("#planPeriodHint"))
        pg.click("#planSave"); pg.wait_for_timeout(600)
        st = pg.evaluate(JS_STATE); plans = (st.get("goals") or {}).get("revenuePlans") or []
        check(f"[{tag}] 저장 차단 + 안내", "마감일은 오픈 시작일보다 뒤여야 해요" in pg.inner_text("#toast")
              and not [x for x in plans if x.get("month") == "2027-03"], pg.inner_text("#toast"))
        pg.fill("#planEnd", "")
        pg.fill("#planName", "하루짜리 테스트"); pg.click("#planSave"); pg.wait_for_timeout(800)
        st = pg.evaluate(JS_STATE); plans = (st.get("goals") or {}).get("revenuePlans") or []
        one = [x for x in plans if x.get("month") == "2027-03"]
        check(f"[{tag}] 시작일만 넣으면 마감=시작(하루)로 저장",
              one and one[0].get("openStart") == "2027-03-10" and one[0].get("openEnd") == "2027-03-10", one[0] if one else None)

        # ── ⑦ 새로고침 후 유지 · 기존 데이터 100% 보존 ──
        pg.reload(wait_until="load"); pg.wait_for_timeout(1400)
        pg.click("#sampleBtn"); pg.wait_for_timeout(1000)
        pg.click(nav); pg.wait_for_timeout(900)
        st = pg.evaluate(JS_STATE)
        plans = (st.get("goals") or {}).get("revenuePlans") or []
        check(f"[{tag}] 새로고침 후 계획 7건 유지", len(plans) == 7, len(plans))
        check(f"[{tag}] 새로고침 후 기간 필드 유지", any(x.get("openStart") == "2026-12-28" and x.get("openEnd") == "2027-01-04" for x in plans))
        ov = (st.get("goals") or {}).get("monthOverrides") or {}
        check(f"[{tag}] 새로고침 후 1월 목표 유지", (ov.get("2027-01") or {}).get("revenue") == 12000000, ov)
        g1 = st.get("goals") or {}
        keep = [k for k in g0.keys() if k not in ("revenuePlans", "monthOverrides")]
        diff = {k: (g0.get(k), g1.get(k)) for k in keep if g0.get(k) != g1.get(k)}
        check(f"[{tag}] 기존 goals 필드(월 목표 40,000,000 등) 그대로", not diff, diff)
        check(f"[{tag}] revenue·transactions 건수 그대로", len(st.get("revenue") or []) == base["rev"]
              and len(st.get("transactions") or []) == base["tx"])
        check(f"[{tag}] 목표 카드 = 40,000,000원 · 입금 목록 2건 그대로",
              "40,000,000원" in pg.inner_text("#bizGoalLabel") and pg.eval_on_selector_all("[data-dep]", "e=>e.length") == 2)
        pg.click("#bizPlanView [data-pview='cal']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 새로고침 후 달력도 정상", pg.is_visible("#bizCal") and pg.inner_text("#bizCal .cal-h").find("2026년 12월") >= 0,
              pg.inner_text("#bizCal .cal-h"))
        pg.screenshot(path=str(OUT / f"mf_after_reload_{tag}_{TAG}.png"))
        # 다른 탭 회귀 없음
        pg.click(".side nav button[data-view='home']" if tag == "desktop" else ".tabbar button[data-view='home']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 홈 정상", pg.is_visible("#homeMonthly") or pg.is_visible("#memoCard"))
        pg.click(".side nav button[data-view='ledger']" if tag == "desktop" else ".tabbar button[data-view='ledger']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 가계부 정상", pg.is_visible("#ledDetail"))
        ctx.close()

    run({"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "locale": "ko-KR",
         "timezone_id": "Asia/Seoul", "is_mobile": True, "has_touch": True}, "mobile")
    run({"viewport": {"width": 1280, "height": 900}, "locale": "ko-KR", "timezone_id": "Asia/Seoul"}, "desktop")
    b.close()

check("콘솔 에러 0", not errs, errs[:6])
print("\n=== %d/%d PASS (%s) ===" % (sum(1 for x in res if x[1]), len(res), TAG))
sys.exit(0 if all(x[1] for x in res) else 1)
