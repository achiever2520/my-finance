#!/usr/bin/env python3
"""검증 — ① 홈 상단 한 문장(💡 이번 주 인사이트 · 🎯 이번 달 목표) ② 사업·매출 탭 정리(사업 요소만)
실행: LD_LIBRARY_PATH=/workspace/libs/root/usr/lib/x86_64-linux-gnu python3 verify_top_memo.py [--live]
샘플 모드로 돌린다(실제 계정 데이터는 건드리지 않는다).
"""
import functools, http.server, sys, threading, time, pathlib, json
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

with sync_playwright() as p:
    b = p.chromium.launch()

    def run(ctx_kw, tag):
        ctx = b.new_context(**ctx_kw)
        pg = ctx.new_page()
        pg.on("console", lambda m: errs.append(f"{tag} {m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(f"{tag} PAGEERROR {e}"))
        pg.goto(BASE, wait_until="load"); pg.wait_for_timeout(1500)
        pg.click("#sampleBtn"); pg.wait_for_timeout(1000)

        # ── ① 홈 상단 한 문장 카드 ──
        check(f"[{tag}] 홈 상단 한 문장 카드 보임", pg.is_visible("#memoCard"))
        box_memo = pg.locator("#memoCard").bounding_box()
        box_goal = pg.locator("#goalCard").bounding_box()
        check(f"[{tag}] 카드 위치 — 목표 카드보다 위", box_memo and box_goal and box_memo["y"] < box_goal["y"],
              f"memo.y={box_memo and round(box_memo['y'])} goal.y={box_goal and round(box_goal['y'])}")
        ph_w = pg.get_attribute("#memoWeekly", "placeholder") or ""
        ph_m = pg.get_attribute("#memoMonthly", "placeholder") or ""
        check(f"[{tag}] 인사이트 플레이스홀더(한 줄 예시)", ph_w.startswith("예:") and len(ph_w) <= 24, ph_w)
        check(f"[{tag}] 목표 플레이스홀더(한 줄 예시)", ph_m.startswith("예:") and len(ph_m) <= 24, ph_m)
        h1 = pg.evaluate("() => ['#memoWeekly','#memoMonthly'].map(s=>Math.round(document.querySelector(s).getBoundingClientRect().height))")
        check(f"[{tag}] 두 칸 모두 한 줄 높이", all(h <= 26 for h in h1), h1)
        lbl_home = pg.inner_text("#memoCard")
        check(f"[{tag}] 라벨 — 이번 주 가장 중요한 돈 인사이트", "이번 주 가장 중요한 돈 인사이트" in lbl_home, lbl_home.replace("\n", " / "))
        check(f"[{tag}] 라벨 — 이번 달 가장 큰 재정적 목표", "이번 달 가장 큰 재정적 목표" in lbl_home)
        pg.screenshot(path=str(OUT / f"mf_top_memo_home_{tag}_{TAG}.png"))

        before = pg.evaluate("() => ({rev:state.revenue.length, tx:state.transactions.length, goals:state.goals})")
        g0 = before.get("goals") or {}
        rev_n, tx_n = before.get("rev"), before.get("tx")
        check(f"[{tag}] 기존 목표 보존 확인용 기준값(월 목표 40,000,000)", g0.get("monthlyRevenue") == 40000000, g0.get("monthlyRevenue"))

        # Enter 로 저장
        pg.click("#memoWeekly")
        pg.fill("#memoWeekly", "이번 주는 단가 인상이 제일 크게 작용했다 — 시간을 파는 일을 줄이자")
        pg.press("#memoWeekly", "Enter"); pg.wait_for_timeout(600)
        st = pg.evaluate(JS_STATE)
        w_val = ((st.get("goals") or {}).get("weeklyInsight") or "")
        check(f"[{tag}] Enter 저장 → goals.weeklyInsight", "단가 인상" in w_val, w_val)
        check(f"[{tag}] 저장 토스트", "이번 주 인사이트를 저장했어요" in pg.inner_text("#toast"), pg.inner_text("#toast"))

        # 포커스 해제(blur) 저장
        pg.click("#memoMonthly")
        pg.fill("#memoMonthly", "12월 안에 B2B 2건 계약으로 매출 1,000만원 채우기")
        pg.click("#viewTitle"); pg.wait_for_timeout(700)
        st = pg.evaluate(JS_STATE)
        m_val = ((st.get("goals") or {}).get("monthlyFocusGoal") or "")
        check(f"[{tag}] 포커스 해제 저장 → goals.monthlyFocusGoal", "B2B 2건" in m_val, m_val)
        check(f"[{tag}] 이번 달 목표 기록 월 저장", ((st.get("goals") or {}).get("monthlyFocusMonth") or "") == "2026-12",
              (st.get("goals") or {}).get("monthlyFocusMonth"))

        # 기존 데이터·기존 목표 필드 100% 보존
        g1 = st.get("goals") or {}
        keep_ok = (g1.get("monthlyRevenue") == 40000000 and g1.get("monthlyExpense") == 7000000
                   and g1.get("monthlySaving") == 30000000 and g1.get("assetGoal") == 500000000
                   and g1.get("assetGoalDate") == "2027-12")
        check(f"[{tag}] 기존 goals 필드 그대로", keep_ok, {k: g1.get(k) for k in ["monthlyRevenue","monthlyExpense","monthlySaving","assetGoal","assetGoalDate"]})
        now = pg.evaluate("() => ({rev:state.revenue.length, tx:state.transactions.length})")
        check(f"[{tag}] revenue·transactions 건수 그대로", now["rev"] == rev_n and now["tx"] == tx_n,
              f"revenue {rev_n}->{now['rev']}, tx {tx_n}->{now['tx']}")
        keys = pg.evaluate("() => Object.keys(snapshot().goals)")
        check(f"[{tag}] 동기화 스냅샷(→finance_state.goals)에 새 필드 포함",
              "weeklyInsight" in keys and "monthlyFocusGoal" in keys and "monthlyRevenue" in keys, keys)

        # 새로고침 후 유지
        pg.reload(wait_until="load"); pg.wait_for_timeout(1200)
        pg.click("#sampleBtn"); pg.wait_for_timeout(900)
        check(f"[{tag}] 새로고침 후 인사이트 유지", "단가 인상" in pg.input_value("#memoWeekly"), pg.input_value("#memoWeekly"))
        check(f"[{tag}] 새로고침 후 목표 유지", "B2B 2건" in pg.input_value("#memoMonthly"))
        pg.screenshot(path=str(OUT / f"mf_top_memo_reload_{tag}_{TAG}.png"))

        # 지우기 + 되돌리기
        pg.click("[data-memo-clear='weekly']"); pg.wait_for_timeout(500)
        st = pg.evaluate(JS_STATE)
        check(f"[{tag}] ✕ 로 지우면 goals 비워짐", ((st.get("goals") or {}).get("weeklyInsight") or "") == "",
              (st.get("goals") or {}).get("weeklyInsight"))
        check(f"[{tag}] 지움 토스트에 되돌리기", "되돌리기" in pg.inner_text("#toast"), pg.inner_text("#toast"))
        pg.click("#toastUndoBtn"); pg.wait_for_timeout(600)
        st = pg.evaluate(JS_STATE)
        check(f"[{tag}] 되돌리기 → 문장 복구", "단가 인상" in ((st.get("goals") or {}).get("weeklyInsight") or ""),
              (st.get("goals") or {}).get("weeklyInsight"))

        # ── ② 사업·매출 탭 정리 ──
        sel = ".side nav button[data-view='biz']" if tag == "desktop" else ".tabbar button[data-view='biz']"
        pg.click(sel); pg.wait_for_timeout(700)
        biz = pg.inner_text("#view-biz")
        check(f"[{tag}] 상단 목표 라벨 40,000,000원", "40,000,000원" in pg.inner_text("#bizGoalLabel"), pg.inner_text("#bizGoalLabel"))
        check(f"[{tag}] 월 이동 네비에 선택 월 표기", "12월" in pg.inner_text("#bizMNav"), pg.inner_text("#bizMNav"))
        check(f"[{tag}] 월 표기 중복 없음(헤더에 월 두 번 안 나옴)",
              pg.inner_text("#bizGoalCard .card-h").count("12월") + pg.inner_text("#bizGoalCard .goal-head").count("12월") <= 1,
              pg.inner_text("#bizGoalCard .card-h") + " | " + pg.inner_text("#bizGoalCard .goal-head"))
        check(f"[{tag}] 목표 카드 통계 — 실제 입금·입금 예정(미수금)·남은 금액",
              all(x in pg.inner_text("#bizGoalCard") for x in ["실제 입금", "입금 예정·미수금", "목표까지 남은 금액"]))
        hint = pg.inner_text("#bizGoalHint")
        check(f"[{tag}] 목표 카드에 '등록 매출 합계' 근거 표시", "등록 매출 합계" in hint, hint)
        check(f"[{tag}] '목표(예정) 매출' 오해 라벨 제거", "목표(예정)" not in biz)
        ms = pg.inner_text("#bizMStats")
        check(f"[{tag}] 월별 카드 — 등록 매출 합계/실제 입금/미수금", all(x in ms for x in ["등록 매출 합계", "실제 입금", "미수금"]), ms.replace("\n", " / "))
        check(f"[{tag}] 월별 카드에 가계부 수입·지출·순현금흐름 없음",
              not any(x in ms for x in ["수입(가계부)", "지출", "순현금흐름"]), ms.replace("\n", " / "))
        ch = pg.inner_text("#bizChannels")
        check(f"[{tag}] 채널 카드에 기간 명시", "2026.11 ~ 2026.12" in ch, ch.split("\n")[1] if len(ch.split("\n")) > 1 else ch)
        check(f"[{tag}] 채널 카드에 건수", "6건" in ch, ch.split("\n")[1] if len(ch.split("\n")) > 1 else ch)
        check(f"[{tag}] 채널별 4종 표기+설명", all(x in ch for x in ["래피드 정산", "클래스101", "B2B 세금계산서", "계좌 직접입금", "판매 플랫폼 정산"]), ch.replace("\n", " / ")[:220])
        check(f"[{tag}] 채널 카드에 전체 매출 라벨", "전체 매출" in ch)
        check(f"[{tag}] 입금 목록 요약 줄", "등록 매출" in pg.inner_text("#bizSum"), pg.inner_text("#bizSum"))
        check(f"[{tag}] 옛 KPI 그리드 제거", pg.locator("#bizKpis").count() == 0)
        check(f"[{tag}] 입금 목록 — 12월 2건 그대로", pg.eval_on_selector_all("[data-dep]", "els=>els.length") == 2,
              pg.eval_on_selector_all("[data-dep]", "els=>els.length"))
        check(f"[{tag}] ✓ 전액 입금 버튼 살아 있음", pg.locator("[data-payfull]").count() > 0)
        pg.screenshot(path=str(OUT / f"mf_biz_top_{tag}_{TAG}.png"))
        pg.eval_on_selector("#bizChannelCard", "el=>el.scrollIntoView({block:'center'})"); pg.wait_for_timeout(400)
        pg.locator("#bizChannelCard").screenshot(path=str(OUT / f"mf_biz_channel_{tag}_{TAG}.png"))
        pg.eval_on_selector("#bizMonthly", "el=>el.scrollIntoView({block:'center'})"); pg.wait_for_timeout(400)
        pg.locator("#bizMonthly").screenshot(path=str(OUT / f"mf_biz_monthly_{tag}_{TAG}.png"))

        # 월 이동해도 목표·기간 문구가 어긋나지 않는지(11월)
        pg.click("[data-mstep='-1'][data-mctx='biz']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 11월로 이동 — 목표 라벨 유지·네비 월 바뀜",
              "40,000,000원" in pg.inner_text("#bizGoalLabel") and "11월" in pg.inner_text("#bizMNav"),
              pg.inner_text("#bizMNav"))
        check(f"[{tag}] 11월 목록 4건 그대로", pg.eval_on_selector_all("[data-dep]", "els=>els.length") == 4,
              pg.eval_on_selector_all("[data-dep]", "els=>els.length"))
        check(f"[{tag}] 11월 요약 줄도 그 달 기준", "등록 매출" in pg.inner_text("#bizSum") and "4건" in pg.inner_text("#bizSum"), pg.inner_text("#bizSum"))

        # 홈·가계부에는 월별 수입·지출이 그대로 남아 있는지(역할 분리 확인)
        pg.click(".side nav button[data-view='home']" if tag == "desktop" else ".tabbar button[data-view='home']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 홈 월별 수입·지출 카드 유지", "수입" in pg.inner_text("#homeMonthly") or pg.locator("#homeMChart").count() == 1)
        pg.click(".side nav button[data-view='ledger']" if tag == "desktop" else ".tabbar button[data-view='ledger']"); pg.wait_for_timeout(600)
        check(f"[{tag}] 가계부 월별 수입·지출 유지", pg.is_visible("#ledMonthly") and "수입" in pg.inner_text("#ledDetail"))
        pg.screenshot(path=str(OUT / f"mf_ledger_{tag}_{TAG}.png"))

        # ── ③ + 기록 → 💸 입금 예정 폼: 단가·인원 제거, 예정일 월/일 ──
        pg.click(sel); pg.wait_for_timeout(600)
        cnt0 = pg.evaluate("() => state.revenue.length")
        pg.click("#fab"); pg.wait_for_timeout(500)
        check(f"[{tag}] 입금 예정 폼에서 단가·인원 칸 제거",
              pg.locator("#entryPlanUnit").count() == 0 and pg.locator("#entryPlanHead").count() == 0)
        due_type = pg.get_attribute("#entryPlanDue", "type") or "text"
        check(f"[{tag}] 예정일이 네이티브 date 피커가 아님", due_type != "date", due_type)
        check(f"[{tag}] 입금 예정 '월' 칩 3개 + 예정일은 선택 칸",
              pg.locator("#entryPlanMonths button").count() == 3
              and "선택" in (pg.get_attribute("#entryPlanDue", "placeholder") or ""),
              pg.get_attribute("#entryPlanDue", "placeholder"))
        pg.fill("#entryAmount", "500000")
        pg.fill("#entryPlanItem", "검증 · 12월 코칭")
        pg.fill("#entryPlanClient", "검증고객")
        pg.fill("#entryPlanDue", "12/25"); pg.wait_for_timeout(250)
        check(f"[{tag}] 12/25 → 2026.12.25로 해석 안내", "2026.12.25" in pg.inner_text("#entryPlanDueHint"), pg.inner_text("#entryPlanDueHint"))
        pg.fill("#entryPlanDue", "abc")
        pg.click("#entrySave"); pg.wait_for_timeout(400)
        check(f"[{tag}] 잘못된 예정일은 저장 막음", "월/일" in pg.inner_text("#toast"), pg.inner_text("#toast"))
        check(f"[{tag}] 막힌 동안 저장 안 됨", pg.evaluate("() => state.revenue.length") == cnt0)
        pg.fill("#entryPlanDue", "12/25")
        pg.click("#entrySave"); pg.wait_for_timeout(700)
        rec = pg.evaluate("() => state.revenue[0]")
        check(f"[{tag}] 예정일 2026-12-25·귀속월 2026-12 저장", rec.get("dueDate") == "2026-12-25" and rec.get("month") == "2026-12",
              f"{rec.get('dueDate')} / {rec.get('month')}")
        check(f"[{tag}] 새 기록에 단가·인원 없음", "unitPrice" not in rec and "headcount" not in rec, list(rec.keys()))
        check(f"[{tag}] 받을 예정 금액 그대로 500,000", rec.get("target") == 500000 and rec.get("received") == 0, rec.get("target"))
        pg.screenshot(path=str(OUT / f"mf_plan_entry_{tag}_{TAG}.png"))

        # ── ④ 단가·인원이 있는 예전 기록은 표시·수정 보존 ──
        pg.evaluate("""() => {
          const k='mf_sample_v1', s=JSON.parse(localStorage.getItem(k));
          s.revenue.unshift({id:'legacy1', date:'2026-12-10', month:'2026-12',
            item:'예전 단가 기록', client:'예전고객', channel:'계좌 직접입금',
            amount:1200000, target:1200000, received:600000, unitPrice:600000, headcount:2,
            dueDate:'2026-12-20', payStatus:'partial', status:'invoiced', memo:'단가·인원 보존 확인'});
          localStorage.setItem(k, JSON.stringify(s));
        }""")
        pg.reload(wait_until="load"); pg.wait_for_timeout(1200)
        pg.click("#sampleBtn"); pg.wait_for_timeout(900)
        pg.click(sel); pg.wait_for_timeout(700)
        row = pg.inner_text("[data-dep='legacy1']")
        check(f"[{tag}] 예전 기록 단가×인원 표시 유지", "600,000원 × 2명" in row, row.replace("\n", " / ")[:160])
        pg.click("[data-revedit='legacy1']"); pg.wait_for_timeout(500)
        check(f"[{tag}] 수정 창에도 단가·인원 입력칸 없음",
              pg.locator("#bizUnit").count() == 0 and pg.locator("#bizHead").count() == 0)
        check(f"[{tag}] 수정 창 예정일이 12/20로 표기", pg.input_value("#bizDueDate") == "12/20", pg.input_value("#bizDueDate"))
        pg.fill("#bizMemo", "단가·인원 보존 확인 · 수정함")
        pg.click("#bizSave"); pg.wait_for_timeout(700)
        leg = pg.evaluate("() => state.revenue.find(r => r.id === 'legacy1')")
        check(f"[{tag}] 수정해도 unitPrice·headcount 그대로", leg.get("unitPrice") == 600000 and leg.get("headcount") == 2,
              f"{leg.get('unitPrice')} / {leg.get('headcount')}")
        check(f"[{tag}] 수정해도 예정일 유지", leg.get("dueDate") == "2026-12-20", leg.get("dueDate"))

        # 데이터 보존 최종 확인 (revenue 6 → 입금예정 1건 추가 + legacy 1건)
        st2 = pg.evaluate(JS_STATE)
        check(f"[{tag}] 최종 — revenue 8건·transactions 12건",
              len(st2.get("revenue") or []) == 8 and len(st2.get("transactions") or []) == 12,
              f"{len(st2.get('revenue') or [])} / {len(st2.get('transactions') or [])}")
        ctx.close()

    run({"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "locale": "ko-KR",
         "timezone_id": "Asia/Seoul", "is_mobile": True, "has_touch": True}, "mobile")
    run({"viewport": {"width": 1280, "height": 900}, "locale": "ko-KR", "timezone_id": "Asia/Seoul"}, "desktop")
    b.close()

check("콘솔 에러 0", not errs, errs[:5])
print("\n=== %d/%d PASS (%s) ===" % (sum(1 for x in res if x[1]), len(res), TAG))
sys.exit(0 if all(x[1] for x in res) else 1)
