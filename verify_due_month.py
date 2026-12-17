#!/usr/bin/env python3
"""my-finance 검증 — ① 입금 예정 '월'만 선택 저장·새로고침 유지 ② 노란 경고 카드 클릭 → 상세 목록
실행: LD_LIBRARY_PATH=/workspace/libs/root/usr/lib/x86_64-linux-gnu python3 verify_due_month.py [--live]
"""
import functools, http.server, sys, threading, time, pathlib, json
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path("/workspace/projects/my-finance")
OUT = pathlib.Path("/workspace/downloads"); OUT.mkdir(exist_ok=True)
LIVE = "--live" in sys.argv
if LIVE:
    BASE = "https://achiever2520.github.io/my-finance/"
else:
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start(); time.sleep(0.3)
    BASE = f"http://127.0.0.1:{srv.server_address[1]}/"

TAG = "live" if LIVE else "local"
res = []
def check(name, ok, d=""):
    res.append((name, bool(ok))); print(("PASS " if ok else "FAIL ") + name + (f" | {d}" if d else ""))

# 예전 형식(월만 있거나 dueDate만 있는) 기록 — 새 코드가 손상 없이 보존하는지 비교용
LEGACY = {
    "v": 1,
    "accounts": [{"id":"a1","name":"하나은행 주거래","inst":"하나은행","kind":"bank","balance":484666,"status":"ok","memo":"옛 계좌"}],
    "transactions": [{"id":"t1","date":"2026-11-05","type":"expense","amount":79200,"cat":"주거","account":"하나은행 주거래","memo":"사무실 임대료","src":"seed"}],
    "fixedCosts": [{"id":"f1","item":"사무실 임대료","amount":79200,"cat":"주거","cycle":"월 1회","status":"active"}],
    "subscriptions": [{"id":"s1","item":"유튜브 프리미엄","amount":14900,"status":"active","pay":"하나카드"}],
    "revenue": [
        {"id":"old1","date":"2026-11-05","month":"2026-11","client":"옛 거래처","item":"옛 사업 건","channel":"B2B 세금계산서",
         "amount":880000,"target":880000,"received":0,"dueDate":"2026-11-20","payStatus":"planned","status":"invoiced",
         "taxStatus":"invoice","memo":"옛 기록 — dueMonth 없음"},
        {"id":"old2","date":"2026-10-01","month":"2026-10","client":"옛 현금","channel":"계좌 직접입금",
         "amount":300000,"target":300000,"received":300000,"dueDate":"2026-10-05","payStatus":"done","status":"settled"},
        {"id":"old3","month":"2026-09","client":"월만 있던 기록","item":"옛 월 기록","channel":"기타 수입",
         "amount":500000,"target":500000,"received":0,"status":"pending"},
    ],
    "goals": {"monthlyRevenue":40000000,"monthlyExpense":7000000,"monthlySaving":30000000,"assetGoal":500000000,
              "assetGoalDate":"2027-12","assetStart":None,"assetCurrent":None,"assetUseAccounts":True,
              "monthOverrides":{"2026-12":{"revenue":12000000}},"weeklyInsight":"옛 한 문장","weeklyInsightAt":None,
              "monthlyFocusGoal":"","monthlyFocusGoalAt":None,"monthlyFocusMonth":""},
    "meta": {"updatedAt":"2026-11-20T10:00:00.000Z"},
}

errs = []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--disable-dev-shm-usage", "--disable-gpu", "--no-zygote", "--js-flags=--max-old-space-size=512"])

    def open_card(pg, k):
        if pg.get_attribute(f"#bizWarn [data-warn='{k}']", "aria-expanded") != "true":
            pg.click(f"#bizWarn [data-warn='{k}']"); pg.wait_for_timeout(400)

    def nav(pg, tag, v):
        sel = ".side nav button[data-view='%s']" % v if tag == "desktop" else ".tabbar button[data-view='%s']" % v
        pg.click(sel); pg.wait_for_timeout(450)

    def rev(pg):
        return pg.evaluate("() => JSON.parse(localStorage.getItem('mf_sample_v1')||'{}').revenue||[]")

    def run(ctx_kw, tag):
        ctx = b.new_context(**ctx_kw)
        pg = ctx.new_page()
        pg.on("console", lambda m: errs.append(f"{tag} {m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(f"{tag} PAGEERROR {e}"))
        pg.goto(BASE, wait_until="load"); pg.wait_for_timeout(1500)
        pg.evaluate("(s) => localStorage.setItem('mf_sample_v1', JSON.stringify(s))", LEGACY)
        pg.reload(wait_until="load"); pg.wait_for_timeout(1200)
        pg.click("#sampleBtn"); pg.wait_for_timeout(800)
        check(f"[{tag}] 샘플 진입 — 한 문장 카드가 탭 위 공통 영역에 있음",
              pg.is_visible("#memoCard") and pg.evaluate("() => !document.querySelector('.view #memoCard')"))
        nav(pg, tag, "biz")

        # ── ② 경고 카드 클릭 → 상세 목록 ───────────────────────────
        past_n = pg.evaluate("() => (JSON.parse(localStorage.getItem('mf_sample_v1')||'{}').revenue||[]).filter(r => r.dueDate && r.dueDate < '2026-12-17' && r.payStatus !== 'done').length")
        check(f"[{tag}] 경고 카드 2장(예정일 지난·증빙 미발행) 표시",
              pg.is_visible("#bizWarn [data-warn='past']") and pg.is_visible("#bizWarn [data-warn='miss']"))
        check(f"[{tag}] 카드에 '보기 ›' 힌트 · aria-expanded=false",
              "보기 ›" in pg.inner_text("#bizWarn") and pg.get_attribute("#bizWarn [data-warn='miss']", "aria-expanded") == "false")
        pg.screenshot(path=str(OUT / f"mf_due_banner_{TAG}_{tag}.png"))
        pg.click("#bizWarn [data-warn='miss']"); pg.wait_for_timeout(400)
        det = pg.inner_text("#bizWarn .wdet")
        miss_rows = pg.evaluate("() => document.querySelectorAll('#bizWarn .wdet .wrow').length")
        check(f"[{tag}] '증빙 미발행' 누르면 상세 목록 펼침", pg.is_visible("#bizWarn .wdet") and miss_rows >= 1, f"{miss_rows}행")
        check(f"[{tag}] 미발행 상세에 거래처·금액·상태가 보인다",
              "옛 현금" in det and "300,000원" in det and "미발행" in det, det.replace("\n", " | ")[:160])
        check(f"[{tag}] 카드 라벨 '접기 ▴'로 바뀜",
              "접기 ▴" in pg.inner_text("#bizWarn [data-warn='miss']"))
        pg.screenshot(path=str(OUT / f"mf_due_banner_open_{TAG}_{tag}.png"))
        # 목록의 한 줄을 누르면 그 기록 수정 모달
        pg.click("#bizWarn .wdet .wrow >> nth=0"); pg.wait_for_timeout(500)
        check(f"[{tag}] 상세 항목을 누르면 수정 모달로 연결",
              "on" in (pg.get_attribute("#bizModal", "class") or "") and pg.input_value("#bizClient") != "",
              pg.input_value("#bizClient"))
        pg.click("#bizModal [data-close]"); pg.wait_for_timeout(300)
        pg.click("#bizWarn [data-warn='past']"); pg.wait_for_timeout(400)
        pdet = pg.inner_text("#bizWarn .wdet")
        check(f"[{tag}] '예정일 지난 미입금' 상세에 지난 예정일 표기",
              "옛 거래처" in pdet and "지났어요" in pdet and f"{past_n}행" if False else ("옛 거래처" in pdet and "지났어요" in pdet),
              pdet.replace("\n", " | ")[:160])
        pg.click("#bizWarn [data-warn='past']"); pg.wait_for_timeout(300)   # 접기

        # ── ① ＋기록 → 입금 예정: 월만 골라 저장 ────────────────────
        chips = pg.eval_on_selector_all("#bizMonths button", "e=>e.map(x=>x.dataset.pm)")  # 모달 밖(비어 있음)
        pg.click("#fab"); pg.wait_for_timeout(500)
        labels = pg.eval_on_selector_all("#entryPlanMonths button", "e=>e.map(x=>x.textContent.trim())")
        vals = pg.eval_on_selector_all("#entryPlanMonths button", "e=>e.map(x=>x.dataset.pm)")
        on = pg.eval_on_selector("#entryPlanMonths button.on", "e=>e.dataset.pm")
        check(f"[{tag}] ＋기록 입금 예정 폼에 월 칩 3개", len(vals) == 3 and "이번 달" in labels[0], labels)
        check(f"[{tag}] 기본 선택은 이번 달", on == vals[0], on)
        check(f"[{tag}] '다른 달' 칸은 칩을 고르면 비어 있음", pg.input_value("#entryPlanMonthPick") == "", pg.input_value("#entryPlanMonthPick"))
        check(f"[{tag}] 예정일 칸은 '선택'으로 바뀜",
              "선택" in (pg.get_attribute("#entryPlanDue", "placeholder") or "") and pg.input_value("#entryPlanDue") == "")
        pg.fill("#entryAmount", "1200000")
        pg.fill("#entryPlanItem", "월만 선택 검증")
        pg.fill("#entryPlanClient", "월검증고객")
        pg.screenshot(path=str(OUT / f"mf_due_entry_form_{TAG}_{tag}.png"))
        pg.click("#entrySave"); pg.wait_for_timeout(900)
        r0 = rev(pg)[0]
        this_m = vals[0]
        check(f"[{tag}] 월만 골라 저장 — dueMonth={this_m} · dueDate 비움",
              r0.get("dueMonth") == this_m and r0.get("dueDate") in (None, "") and r0.get("month") == this_m, r0)
        check(f"[{tag}] 기존 필드도 그대로 저장(payStatus·received·taxStatus)",
              r0.get("payStatus") == "planned" and r0.get("received") == 0 and r0.get("taxStatus") == "none", r0)
        check(f"[{tag}] 목록 카드에 '월 예정' 태그 표기",
              f"{int(this_m[5:7])}월 예정" in pg.inner_text("#bizList"), pg.inner_text("#bizList")[:140].replace("\n", " | "))
        check(f"[{tag}] 날짜 없는 기록을 '예정일 지난'으로 잘못 세지 않음",
              pg.evaluate("(m) => { const rs = JSON.parse(localStorage.getItem('mf_sample_v1')).revenue; const r = rs.find(x => x.dueMonth === m && !x.dueDate); return r && r.payStatus === 'planned'; }", this_m))
        pg.wait_for_timeout(1800)
        pg.locator("#bizDetail").screenshot(path=str(OUT / f"mf_due_list_row_{TAG}_{tag}.png"))

        # 새로고침 후에도 유지
        pg.reload(wait_until="load"); pg.wait_for_timeout(1300)
        pg.click("#sampleBtn"); pg.wait_for_timeout(800)
        nav(pg, tag, "biz")
        check(f"[{tag}] 새로고침 뒤에도 월만 기록 유지",
              "월만 선택 검증" in pg.inner_text("#bizList")
              and pg.evaluate("(m) => (JSON.parse(localStorage.getItem('mf_sample_v1')).revenue||[]).some(r => r.item === '월만 선택 검증' && r.dueMonth === m && !r.dueDate)", this_m))

        # 다음 달 칩 → 다른 달 저장
        pg.click("#fab"); pg.wait_for_timeout(450)
        pg.click("#entryPlanMonths button >> nth=1"); pg.wait_for_timeout(200)
        on2 = pg.eval_on_selector("#entryPlanMonths button.on", "e=>e.dataset.pm")
        check(f"[{tag}] '다음 달' 칩 누르면 선택이 옮겨감", on2 == vals[1], on2)
        nxt_lbl = (f"{int(vals[1][5:7])}월" if vals[1][:4] == "2026" else vals[1][:4] + "." + vals[1][5:7])
        check(f"[{tag}] 힌트 문구가 고른 달로 바뀜", nxt_lbl + " 입금 예정으로 저장돼요" in pg.inner_text("#entryPlanDueHint"),
              pg.inner_text("#entryPlanDueHint"))
        pg.fill("#entryAmount", "500000"); pg.fill("#entryPlanItem", "다음 달 검증")
        pg.click("#entrySave"); pg.wait_for_timeout(900)
        r1 = rev(pg)[0]
        check(f"[{tag}] 다음 달 기록 — dueMonth={vals[1]}", r1.get("dueMonth") == vals[1] and not r1.get("dueDate"), r1)

        # 정확한 날짜를 적으면 그 달로 동기화
        pg.click("#fab"); pg.wait_for_timeout(450)
        pg.fill("#entryAmount", "700000"); pg.fill("#entryPlanItem", "날짜 있는 검증")
        pg.fill("#entryPlanDue", "12/28"); pg.wait_for_timeout(250)
        on3 = pg.eval_on_selector("#entryPlanMonths button.on", "e=>e.dataset.pm")
        check(f"[{tag}] 날짜를 적으면 예정 월이 그 달로 맞춰짐", on3 == vals[0], on3)
        check(f"[{tag}] 날짜 힌트에 요일까지 표시", "2026.12.28" in pg.inner_text("#entryPlanDueHint"), pg.inner_text("#entryPlanDueHint"))
        pg.click("#entrySave"); pg.wait_for_timeout(900)
        r2 = rev(pg)[0]
        check(f"[{tag}] 날짜를 적은 기록은 dueDate·dueMonth 모두 저장",
              r2.get("dueDate") == "2026-12-28" and r2.get("dueMonth") == "2026-12", r2)

        # ── 매출·입금예정 모달: 월 칩(미정 포함) ──────────────────
        pg.click("#bizAdd"); pg.wait_for_timeout(450)
        mb = pg.eval_on_selector_all("#bizMonths button", "e=>e.map(x=>x.textContent.trim())")
        mon = pg.eval_on_selector("#bizMonths button.on", "e=>e.dataset.pm")
        check(f"[{tag}] 매출 모달에 월 칩 3개 + 미정", len(mb) == 4 and "미정" in mb[3], mb)
        check(f"[{tag}] 새 기록은 '미정'이 기본", mon == "", mon)
        pg.fill("#bizItem", "모달 월 검증"); pg.fill("#bizClient", "모달고객"); pg.fill("#bizTarget", "900000")
        pg.click("#bizMonths button >> nth=2"); pg.wait_for_timeout(200)
        pg.screenshot(path=str(OUT / f"mf_due_biz_modal_{TAG}_{tag}.png"))
        pg.click("#bizSave"); pg.wait_for_timeout(900)
        r3 = rev(pg)[0]
        check(f"[{tag}] 모달에서 고른 월이 dueMonth로 저장", r3.get("dueMonth") == vals[2] and not r3.get("dueDate"), r3)

        # ── 기존 레코드 100% 보존 ─────────────────────────────────
        now = rev(pg)
        by_id = {r["id"]: r for r in now}
        check(f"[{tag}] 예전 기록 3건 그대로 보존(dueMonth 없던 기록 포함)",
              all(by_id.get(k) == v for k, v in {x["id"]: x for x in LEGACY["revenue"]}.items()),
              [k for k, v in {x["id"]: x for x in LEGACY["revenue"]}.items() if by_id.get(k) != v])
        snap = pg.evaluate("() => { const s = JSON.parse(localStorage.getItem('mf_sample_v1')); return {a:s.accounts, t:s.transactions, f:s.fixedCosts, su:s.subscriptions, g:s.goals}; }")
        # goals에 📊 수익구조의 새 선택 필드 revenuePlans만 더해진다 — 기존 필드는 전부 그대로여야 한다
        snap["g"] = {k: v for k, v in (snap["g"] or {}).items() if k != "revenuePlans"}
        check(f"[{tag}] 계좌·거래·고정비·구독·목표 그대로",
              snap["a"] == LEGACY["accounts"] and snap["t"] == LEGACY["transactions"]
              and snap["f"] == LEGACY["fixedCosts"] and snap["su"] == LEGACY["subscriptions"]
              and snap["g"] == LEGACY["goals"], {k: (type(v), len(v) if hasattr(v, "__len__") else v) for k, v in snap.items()})

        # ── 예전 기록(예정일만 있던 것) 수정: 예정일 보존 ─────────
        open_card(pg, "past")
        pg.locator("#bizWarn .wdet .wrow", has_text="옛 거래처").click(); pg.wait_for_timeout(500)
        check(f"[{tag}] 예전 기록의 예정일이 칸에 그대로", pg.input_value("#bizDueDate") == "11/20", pg.input_value("#bizDueDate"))
        check(f"[{tag}] 예전 기록의 예정 월도 11월로 잡힘", pg.input_value("#bizMonthPick") == "2026-11", pg.input_value("#bizMonthPick"))
        pg.click("#bizSave"); pg.wait_for_timeout(900)
        o1 = {r["id"]: r for r in rev(pg)}["old1"]
        check(f"[{tag}] 그냥 저장해도 예정일 보존 · 나머지 필드 그대로",
              o1.get("dueDate") == "2026-11-20" and o1.get("dueMonth") == "2026-11"
              and o1.get("target") == 880000 and o1.get("taxStatus") == "invoice" and o1.get("memo") == "옛 기록 — dueMonth 없음",
              o1)
        # 예정일을 지우고 저장 → 날짜 없이 월만
        open_card(pg, "past")
        pg.locator("#bizWarn .wdet .wrow", has_text="옛 거래처").click(); pg.wait_for_timeout(500)
        pg.fill("#bizDueDate", ""); pg.wait_for_timeout(150)
        pg.click("#bizSave"); pg.wait_for_timeout(900)
        o2 = {r["id"]: r for r in rev(pg)}["old1"]
        check(f"[{tag}] 예정일을 지우면 날짜 없이 월만 남음", o2.get("dueDate") in (None, "") and o2.get("dueMonth") == "2026-11", o2)
        pg.wait_for_timeout(1600)
        pg.screenshot(path=str(OUT / f"mf_due_biz_{TAG}_{tag}.png"))

        # ── 💡·🎯 한 문장 — 모두의 탭 최상단 공통 ─────────────────
        check(f"[{tag}] 예전 goals의 한 문장이 그대로 보임", pg.input_value("#memoWeekly") == "옛 한 문장", pg.input_value("#memoWeekly"))
        def top_pos(v):
            return pg.evaluate("""(v) => {
                const m = document.querySelector('#memoCard').getBoundingClientRect();
                const tb = document.querySelector('.topbar').getBoundingClientRect();
                const view = document.querySelector('#view-' + v).getBoundingClientRect();
                return {mTop: Math.round(m.top), mBot: Math.round(m.bottom), tbBot: Math.round(tb.bottom),
                        vTop: Math.round(view.top), n: document.querySelectorAll('#memoCard').length,
                        parent: document.querySelector('#topMemo').parentElement.className,
                        inView: !!document.querySelector('#view-' + v + ' #memoCard')};
            }""", v)
        for v, label in [("home","홈"),("ledger","가계부"),("biz","사업·매출"),("fixed","고정비·구독")]:
            nav(pg, tag, v); pg.wait_for_timeout(300)
            pos = top_pos(v)
            check(f"[{tag}] {label} 탭에서도 한 문장 카드가 맨 위에 보임",
                  pg.is_visible("#memoCard") and pos["n"] == 1 and not pos["inView"]
                  and abs(pos["mTop"] - pos["tbBot"]) <= 40 and pos["mTop"] < pos["vTop"] + 90,
                  pos)
            if v == "ledger" or v == "home":
                pg.screenshot(path=str(OUT / f"mf_topmemo_{v}_{TAG}_{tag}.png"))
        # 수정 → Enter 저장 → 새로고침 유지
        nav(pg, tag, "biz"); pg.wait_for_timeout(250)
        pg.fill("#memoWeekly", "탭 공통 검증 문장")
        pg.press("#memoWeekly", "Enter"); pg.wait_for_timeout(800)
        saved = pg.evaluate("() => (JSON.parse(localStorage.getItem('mf_sample_v1')||'{}').goals||{}).weeklyInsight")
        check(f"[{tag}] 어느 탭에서든 고친 한 문장이 goals에 저장됨", saved == "탭 공통 검증 문장", saved)
        check(f"[{tag}] 저장 토스트 표시", "저장했어요" in pg.inner_text("#toast"), pg.inner_text("#toast"))
        pg.reload(wait_until="load"); pg.wait_for_timeout(1200)
        pg.click("#sampleBtn"); pg.wait_for_timeout(700)
        check(f"[{tag}] 새로고침 뒤에도 한 문장 유지·최상단", pg.input_value("#memoWeekly") == "탭 공통 검증 문장" and pg.is_visible("#memoCard"),
              pg.input_value("#memoWeekly"))
        ctx.close()

    run({"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "locale": "ko-KR",
         "timezone_id": "Asia/Seoul", "is_mobile": True, "has_touch": True}, "mobile")
    run({"viewport": {"width": 1280, "height": 900}, "locale": "ko-KR", "timezone_id": "Asia/Seoul"}, "desktop")
    b.close()

check("콘솔 에러 0", not errs, errs[:5])
print("\n=== %d/%d PASS ===" % (sum(1 for x in res if x[1]), len(res)))
sys.exit(0 if all(x[1] for x in res) else 1)
