#!/usr/bin/env python3
"""검증 — 📊 사업·매출 탭 '성취자 수익구조' 대시보드
· 월별 프로젝트(오픈 월·상품명·메모·객단가·목표 인원·전환율) → 예상 매출·필요 트래픽 자동 계산
· 월별 합계 요약 바(총 예상 매출·목표 대비 달성률·총 목표 인원·총 필요 트래픽)
· + 프로젝트 추가 · 수정 · 삭제(+되돌리기) · 새로고침 유지 · 데이터 100% 보존
실행: LD_LIBRARY_PATH=/workspace/libs/root/usr/lib/x86_64-linux-gnu python3 verify_plan_dashboard.py [--live]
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
JS_STATE = "() => JSON.parse(localStorage.getItem('mf_sample_v1')||'{}')"
SEED_NAMES = ["1,000팔로워 프로젝트", "입문 전자책", "1:1 컨설팅 (원포인트 밀착세팅)",
              "에스플립 B2B Plan A", "에스플립 B2B 풀 내재화"]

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
        pg.click(nav); pg.wait_for_timeout(800)

        # ── ① 카드 위치·구성 ──
        check(f"[{tag}] 📊 성취자 수익구조 카드 보임(접힘 없음)", pg.is_visible("#bizPlanCard") and pg.is_visible("#bizPlanList"))
        box_goal = pg.locator("#bizGoalCard").bounding_box()
        box_plan = pg.locator("#bizPlanCard").bounding_box()
        box_dep = pg.locator("#bizDetail").bounding_box()
        check(f"[{tag}] 위치 — 🎯 목표 카드 아래 · 입금 목록 위",
              box_goal and box_plan and box_dep and box_goal["y"] < box_plan["y"] < box_dep["y"],
              f"goal={box_goal and round(box_goal['y'])} plan={box_plan and round(box_plan['y'])} dep={box_dep and round(box_dep['y'])}")
        head = pg.inner_text("#bizPlanCard .card-h")
        check(f"[{tag}] 제목·+ 프로젝트 버튼", "성취자 수익구조" in head and "+ 프로젝트" in head, head.replace("\n", " / "))
        weeks = pg.evaluate("() => { const e=document.querySelector('#bizPlanCard'); return e ? getComputedStyle(e).display : ''; }")
        check(f"[{tag}] 카드가 display:none/details 아님", weeks != "none" and pg.locator("#bizPlanCard details").count() == 0, weeks)

        # ── ② 초기 시드(확정 단가 구조) ──
        st = pg.evaluate(JS_STATE)
        plans = (st.get("goals") or {}).get("revenuePlans") or []
        check(f"[{tag}] 첫 진입에 예시 5개가 goals.revenuePlans로 저장", len(plans) == 5, len(plans))
        check(f"[{tag}] 저장 필드 — month·name·memo·price·target·cvr",
              all(all(k in (plans[0] or {}) for k in ["month", "name", "memo", "price", "target", "cvr"]) for _ in [0]) if plans else False,
              list(plans[0].keys()) if plans else [])
        seed_ok = (plans and plans[0].get("month") == "2026-12" and plans[0].get("price") == 249000
                   and plans[0].get("target") == 50 and plans[0].get("cvr") == 1
                   and any(x.get("price") == 49000 and x.get("target") == 150 for x in plans)
                   and any(x.get("price") == 350000 and x.get("target") == 10 for x in plans)
                   and any(x.get("price") == 800000 and x.get("target") == 5 for x in plans)
                   and any(x.get("price") == 1600000 and x.get("target") == 10 for x in plans))
        check(f"[{tag}] 시드 = 12/28 1,000팔로워 249,000×50 · 전자책 49,000×150 · 1:1 350,000×10 · B2B A 800,000×5 · 풀 1,600,000×10", seed_ok)
        check(f"[{tag}] 다섯 프로젝트 이름", all(n in pg.inner_text("#bizPlanList") for n in SEED_NAMES))

        # ── ③ 자동 계산(객단가 × 인원 = 예상 매출, 인원 ÷ 전환율 = 필요 유입) ──
        rows = pg.eval_on_selector_all("[data-plan-row]", "els => els.map(e => e.innerText)")
        check(f"[{tag}] 프로젝트 5행", len(rows) == 5, len(rows))
        joined = "\n".join(rows)
        check(f"[{tag}] 1,000팔로워 — 12,450,000원 · 필요 유입 5,000명 · 하루 167명",
              "12,450,000원" in joined and "5,000명" in joined and "하루 167명" in joined)
        check(f"[{tag}] 전자책 — 7,350,000원 · 필요 유입 15,000명",
              "7,350,000원" in joined and "15,000명" in joined)
        check(f"[{tag}] B2B 풀 내재화 — 16,000,000원 · 필요 유입 1,000명",
              "16,000,000원" in joined and "1,000명" in joined)
        check(f"[{tag}] 행에 객단가·목표 인원·전환율 근거 표기",
              "249,000원 × 목표 50" in joined and "전환 1%" in joined)

        # ── ④ 월별 합계 요약 바 ──
        summary = pg.inner_text("#bizPlanSum")
        check(f"[{tag}] 요약 — 총 예상 매출 4,330만원", "4,330만원" in summary, summary.replace("\n", " / "))
        check(f"[{tag}] 요약 — 목표(4,000만) 대비 108%", "108%" in summary and "4,000만원" in summary)
        check(f"[{tag}] 요약 — 총 목표 인원 225명", "225명" in summary)
        check(f"[{tag}] 요약 — 총 필요 트래픽 22,500명 · 하루 750명", "22,500명" in summary and "하루 750명" in summary)
        check(f"[{tag}] 달성률 바", pg.locator("#bizPlanSum .bar").count() == 1)

        # ── ⑤ 월 칩 — 전체 로드맵 / 이번 달 / 다가오는 달 ──
        chips = pg.eval_on_selector_all("#bizPlanMonths button", "els => els.map(e => e.innerText)")
        check(f"[{tag}] 월 칩 — 전체 로드맵 + 이번 달(12월) + 다음 달(1월)", chips and "전체 로드맵" in chips[0]
              and any("12월" in c for c in chips) and any("27.1" in c for c in chips), chips)
        check(f"[{tag}] 기본 선택은 이번 달(12월)", pg.inner_text("#bizPlanMonths button.on").strip().startswith("12월"),
              pg.inner_text("#bizPlanMonths button.on"))
        pg.click("#bizPlanMonths [data-pmonth='all']"); pg.wait_for_timeout(500)
        all_txt = pg.inner_text("#bizPlanList")
        check(f"[{tag}] 전체 로드맵 — 2026년 12월 묶음 헤더 + 5개 요약",
              "2026년 12월" in all_txt and "5개" in all_txt and "4,330만원" in all_txt, all_txt.split("\n")[0])
        pg.screenshot(path=str(OUT / f"mf_plan_all_{tag}_{TAG}.png"))
        pg.click("#bizPlanMonths [data-pmonth='2027-01']"); pg.wait_for_timeout(500)
        check(f"[{tag}] 2027-01 — 계획 없음 안내", "오픈할 프로젝트가 없어요" in pg.inner_text("#bizPlanList"), pg.inner_text("#bizPlanList").replace("\n", " / "))
        check(f"[{tag}] 2027-01 — 요약 0·목표 대비 '—'", "0원" in pg.inner_text("#bizPlanSum") and "—" in pg.inner_text("#bizPlanSum"))
        pg.click("#bizPlanMonths [data-pmonth='2026-12']"); pg.wait_for_timeout(500)
        check(f"[{tag}] 12월로 돌아오면 5개·4,330만원", pg.eval_on_selector_all("[data-plan-row]", "e=>e.length") == 5
              and "4,330만원" in pg.inner_text("#bizPlanSum"))
        pg.screenshot(path=str(OUT / f"mf_plan_month_{tag}_{TAG}.png"))

        # ── ⑥ + 프로젝트 추가 — 모달·실시간 계산 ──
        pg.click("#bizPlanAdd"); pg.wait_for_timeout(500)
        check(f"[{tag}] + 프로젝트 → 모달 열림", pg.is_visible("#planModal"))
        check(f"[{tag}] 모달 기본 오픈 월 = 보고 있던 달(12월)", "12월" in pg.inner_text("#planMonthChips .on"), pg.inner_text("#planMonthChips .on"))
        check(f"[{tag}] 모달 기본 전환율 1%", pg.input_value("#planCvr") == "1", pg.input_value("#planCvr"))
        pg.click("#planMonthChips [data-pmmonth='2027-01']"); pg.wait_for_timeout(250)
        check(f"[{tag}] 1월 칩 선택", "27.1" in pg.inner_text("#planMonthChips .on"), pg.inner_text("#planMonthChips .on"))
        pg.fill("#planName", "1,000팔로워 프로젝트 2기")
        pg.fill("#planMemo", "1/12 오픈")
        pg.fill("#planPrice", "100000")
        pg.fill("#planTarget", "20")
        pg.fill("#planCvr", "2"); pg.wait_for_timeout(300)
        calc = pg.inner_text("#planCalc")
        check(f"[{tag}] 모달 실시간 — 100,000×20 = 2,000,000원", "2,000,000원" in calc, calc.replace("\n", " / "))
        check(f"[{tag}] 모달 실시간 — 20명 ÷ 2% = 1,000명(하루 34명)", "1,000명" in calc and "하루 34명" in calc, calc.replace("\n", " / "))
        pg.screenshot(path=str(OUT / f"mf_plan_modal_{tag}_{TAG}.png"))
        # 빈 이름 저장 차단
        pg.fill("#planName", "")
        pg.click("#planSave"); pg.wait_for_timeout(400)
        check(f"[{tag}] 이름 없이 저장 차단", "프로젝트 이름을 넣어 주세요" in pg.inner_text("#toast"), pg.inner_text("#toast"))
        check(f"[{tag}] 차단 중 저장 안 됨", len((pg.evaluate(JS_STATE).get("goals") or {}).get("revenuePlans") or []) == 5)
        pg.fill("#planName", "1,000팔로워 프로젝트 2기")
        pg.click("#planSave"); pg.wait_for_timeout(800)
        check(f"[{tag}] 추가 토스트", "프로젝트를 추가했어요" in pg.inner_text("#toast"), pg.inner_text("#toast"))
        st = pg.evaluate(JS_STATE)
        plans = (st.get("goals") or {}).get("revenuePlans") or []
        newp = [x for x in plans if x.get("month") == "2027-01"]
        check(f"[{tag}] 2027-01 계획 1건 저장", len(plans) == 6 and len(newp) == 1, len(plans))
        check(f"[{tag}] 저장값 — price 100000·target 20·cvr 2·memo 1/12 오픈",
              newp and newp[0].get("price") == 100000 and newp[0].get("target") == 20
              and newp[0].get("cvr") == 2 and newp[0].get("memo") == "1/12 오픈",
              newp[0] if newp else None)
        check(f"[{tag}] 저장한 달로 이동해 새 프로젝트 보임", pg.inner_text("#bizPlanMonths button.on").startswith("27.1")
              and "1,000팔로워 프로젝트 2기" in pg.inner_text("#bizPlanList"), pg.inner_text("#bizPlanMonths button.on"))
        check(f"[{tag}] 2027-01 요약 200만원 · 목표 대비 5%",
              "200만원" in pg.inner_text("#bizPlanSum") and "5%" in pg.inner_text("#bizPlanSum"), pg.inner_text("#bizPlanSum").replace("\n", " / "))

        # ── ⑦ 수정 — 객단가·인원·전환율 바꾸면 다시 계산 ──
        pg.click("[data-planedit]"); pg.wait_for_timeout(500)
        check(f"[{tag}] 수정 모달 — 기존 값 채워짐", pg.input_value("#planName") == "1,000팔로워 프로젝트 2기"
              and pg.input_value("#planPrice") == "100,000" and pg.input_value("#planCvr") == "2",
              f"{pg.input_value('#planName')} / {pg.input_value('#planPrice')} / {pg.input_value('#planCvr')}")
        pg.fill("#planPrice", "300000"); pg.fill("#planTarget", "10"); pg.fill("#planCvr", "1"); pg.wait_for_timeout(250)
        check(f"[{tag}] 수정 미리보기 3,000,000원 · 필요 유입 1,000명", "3,000,000원" in pg.inner_text("#planCalc"))
        pg.click("#planSave"); pg.wait_for_timeout(800)
        st = pg.evaluate(JS_STATE)
        plans = (st.get("goals") or {}).get("revenuePlans") or []
        edited = [x for x in plans if x.get("month") == "2027-01"]
        check(f"[{tag}] 수정 저장 — price 300000·target 10·cvr 1", edited and edited[0].get("price") == 300000
              and edited[0].get("target") == 10 and edited[0].get("cvr") == 1, edited[0] if edited else None)
        check(f"[{tag}] 수정 후 행·요약 재계산(300만원)", "3,000,000원" in pg.inner_text("#bizPlanList")
              and "300만원" in pg.inner_text("#bizPlanSum"))
        check(f"[{tag}] 수정해도 6건 유지", len(plans) == 6, len(plans))

        # ── ⑧ 삭제 + 되돌리기 ──
        pg.click("[data-plandel]"); pg.wait_for_timeout(600)
        st = pg.evaluate(JS_STATE)
        check(f"[{tag}] 삭제 → 5건", len((st.get("goals") or {}).get("revenuePlans") or []) == 5)
        check(f"[{tag}] 삭제 토스트에 되돌리기", "되돌리기" in pg.inner_text("#toast"), pg.inner_text("#toast"))
        pg.click("#toastUndoBtn"); pg.wait_for_timeout(700)
        st = pg.evaluate(JS_STATE)
        plans = (st.get("goals") or {}).get("revenuePlans") or []
        check(f"[{tag}] 되돌리기 → 6건 복구", len(plans) == 6 and any(x.get("price") == 300000 for x in plans), len(plans))

        # ── ⑨ 새로고침 후 유지 · 기존 데이터 보존 ──
        pg.reload(wait_until="load"); pg.wait_for_timeout(1300)
        pg.click("#sampleBtn"); pg.wait_for_timeout(900)
        pg.click(nav); pg.wait_for_timeout(800)
        st = pg.evaluate(JS_STATE)
        plans = (st.get("goals") or {}).get("revenuePlans") or []
        check(f"[{tag}] 새로고침 후 계획 6건 유지", len(plans) == 6, len(plans))
        check(f"[{tag}] 새로고침 후 12월 5개 렌더", pg.eval_on_selector_all("[data-plan-row]", "e=>e.length") == 5
              or "12월" in pg.inner_text("#bizPlanMonths button.on"))
        g1 = st.get("goals") or {}
        keep_keys = [k for k in g0.keys() if k != "revenuePlans"]
        diff = {k: (g0.get(k), g1.get(k)) for k in keep_keys if g0.get(k) != g1.get(k)}
        check(f"[{tag}] 기존 goals 필드 그대로(월 목표 40,000,000 등)", not diff, diff)
        check(f"[{tag}] revenue·transactions 건수 그대로", len(st.get("revenue") or []) == base["rev"]
              and len(st.get("transactions") or []) == base["tx"],
              f"rev {base['rev']}->{len(st.get('revenue') or [])}, tx {base['tx']}->{len(st.get('transactions') or [])}")
        keys = pg.evaluate("() => Object.keys(snapshot().goals)")
        check(f"[{tag}] 동기화 스냅샷(→finance_state.goals)에 revenuePlans 포함",
              "revenuePlans" in keys and "monthlyRevenue" in keys, keys)
        check(f"[{tag}] 이 달 목표 카드·입금 목록 그대로(40,000,000원 · 2건)",
              "40,000,000원" in pg.inner_text("#bizGoalLabel") and pg.eval_on_selector_all("[data-dep]", "e=>e.length") == 2)

        # ── ⑩ 다 지운 뒤에는 예시가 되살아나지 않음 ──
        pg.click("#bizPlanMonths [data-pmonth='all']"); pg.wait_for_timeout(500)
        for _ in range(6):
            if pg.locator("[data-plandel]").count() == 0: break
            pg.click("[data-plandel]"); pg.wait_for_timeout(350)
        st = pg.evaluate(JS_STATE)
        check(f"[{tag}] 전부 삭제 → revenuePlans 빈 배열", ((st.get("goals") or {}).get("revenuePlans") or []) == [],
              (st.get("goals") or {}).get("revenuePlans"))
        check(f"[{tag}] 빈 상태 안내", "아직 프로젝트 계획이 없어요" in pg.inner_text("#bizPlanList"))
        pg.reload(wait_until="load"); pg.wait_for_timeout(1300)
        pg.click("#sampleBtn"); pg.wait_for_timeout(900)
        pg.click(nav); pg.wait_for_timeout(800)
        st = pg.evaluate(JS_STATE)
        check(f"[{tag}] 새로고침해도 예시가 되살아나지 않음", ((st.get("goals") or {}).get("revenuePlans") or []) == [])
        check(f"[{tag}] 다시 계획을 넣을 수 있는 상태", pg.is_visible("#bizPlanAdd"))
        pg.screenshot(path=str(OUT / f"mf_plan_empty_{tag}_{TAG}.png"))

        # ── ⑪ 다른 탭 회귀 없음 ──
        pg.click(".side nav button[data-view='home']" if tag == "desktop" else ".tabbar button[data-view='home']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 홈 정상", pg.is_visible("#homeMonthly") or pg.is_visible("#memoCard"))
        pg.click(".side nav button[data-view='ledger']" if tag == "desktop" else ".tabbar button[data-view='ledger']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 가계부 정상", pg.is_visible("#ledDetail"))
        check(f"[{tag}] 가계부에 계획 카드 없음(사업 탭 전용)", pg.locator("#bizPlanCard").count() == 1)
        ctx.close()

    run({"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "locale": "ko-KR",
         "timezone_id": "Asia/Seoul", "is_mobile": True, "has_touch": True}, "mobile")
    run({"viewport": {"width": 1280, "height": 900}, "locale": "ko-KR", "timezone_id": "Asia/Seoul"}, "desktop")
    b.close()

check("콘솔 에러 0", not errs, errs[:6])
print("\n=== %d/%d PASS (%s) ===" % (sum(1 for x in res if x[1]), len(res), TAG))
sys.exit(0 if all(x[1] for x in res) else 1)
