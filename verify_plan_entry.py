#!/usr/bin/env python3
"""＋ 기록 → 💸 입금 예정 버튼/저장 검증 (샘플 모드 · 데스크톱·모바일)
실행: LD_LIBRARY_PATH=/workspace/libs/root/usr/lib/x86_64-linux-gnu python3 verify_plan_entry.py [--live]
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

res = []
def check(name, ok, d=""):
    res.append((name, bool(ok))); print(("PASS " if ok else "FAIL ") + name + (f" | {d}" if d else ""))

errs = []
with sync_playwright() as p:
    b = p.chromium.launch()

    def nav(pg, tag, v):
        sel = ".side nav button[data-view='%s']" % v if tag == "desktop" else ".tabbar button[data-view='%s']" % v
        pg.click(sel); pg.wait_for_timeout(400)

    def run(ctx_kw, tag):
        ctx = b.new_context(**ctx_kw)
        pg = ctx.new_page()
        pg.on("console", lambda m: errs.append(f"{tag} {m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(f"{tag} PAGEERROR {e}"))
        pg.goto(BASE, wait_until="load")
        pg.wait_for_timeout(1500)
        pg.click("#sampleBtn"); pg.wait_for_timeout(900)
        if tag == "desktop":
            check("[desktop] 사이드바 레이아웃", pg.is_visible(".side"))
        before = pg.evaluate("() => (JSON.parse(localStorage.getItem('mf_sample_v1')||'{}').revenue||[]).length")
        # 사업·매출 탭으로 이동 후 + 기록
        nav(pg, tag, "biz")
        pg.click("#fab"); pg.wait_for_timeout(400)
        labels = pg.eval_on_selector_all("#entryType button", "els=>els.map(e=>e.textContent.trim())")
        check(f"[{tag}] ＋기록 모달에 입금 예정 버튼", any("입금 예정" in x for x in labels), labels)
        check(f"[{tag}] 사업 탭에서 열면 입금 예정 탭이 먼저 선택됨",
              pg.get_attribute("#entryType button[data-t='planned']", "class").find("on") >= 0 if False else
              "on" in (pg.get_attribute("#entryType button[data-t='planned']", "class") or ""))
        pg.click("#entryType button[data-t='planned']"); pg.wait_for_timeout(250)
        check(f"[{tag}] 입금 예정 폼 노출 · 지출 필드 숨김",
              pg.is_visible("#entryPlan") and not pg.is_visible("#entryCats") and not pg.is_visible("#entryDateRow")
              and not pg.is_visible("#entryExclWrap"))
        check(f"[{tag}] 예정일·세금계산서·채널 필드",
              pg.is_visible("#entryPlanDue") and pg.is_visible("#entryPlanTax") and pg.is_visible("#entryPlanChannel"))
        check(f"[{tag}] 세금계산서 기본값 미발행", pg.input_value("#entryPlanTax") == "none")
        pg.screenshot(path=str(OUT / f"my_finance_plan_entry_{tag}.png"))
        # 빈 값 가드
        nb = pg.evaluate("() => (JSON.parse(localStorage.getItem('mf_sample_v1')||'{}').revenue||[]).length")
        pg.click("#entrySave"); pg.wait_for_timeout(300)
        t1 = pg.inner_text("#toast")
        check(f"[{tag}] 예정 금액 없이 저장 막음", "예정 금액" in t1, t1)
        pg.fill("#entryAmount", "500000"); pg.click("#entrySave"); pg.wait_for_timeout(300)
        t2 = pg.inner_text("#toast")
        check(f"[{tag}] 서비스명·거래처 없이 저장 막음", "서비스명" in t2, t2)
        check(f"[{tag}] 가드 중에는 저장 안 됨",
              pg.evaluate("() => (JSON.parse(localStorage.getItem('mf_sample_v1')||'{}').revenue||[]).length") == nb)
        # 단가 × 인원 → 금액 자동
        pg.fill("#entryAmount", "")
        pg.fill("#entryPlanUnit", "600000"); pg.wait_for_timeout(150)
        pg.fill("#entryPlanHead", "2"); pg.wait_for_timeout(250)
        amt = pg.input_value("#entryAmount")
        check(f"[{tag}] 단가 600,000 × 2명 → 예정 금액 1,200,000", amt == "1,200,000", amt)
        pg.fill("#entryPlanItem", "라이브 검증 · 12월 코칭")
        pg.fill("#entryPlanClient", "검증고객")
        pg.fill("#entryPlanDue", "2026-12-25")
        pg.select_option("#entryPlanTax", "invoice")
        pg.fill("#entryMemo", "입금 예정 검증 메모")
        pg.click("#entrySave"); pg.wait_for_timeout(700)
        after = pg.evaluate("() => JSON.parse(localStorage.getItem('mf_sample_v1')||'{}').revenue||[]")
        exp = (before + 1) if before else 7   # 샘플 모드는 첫 저장 때 로컬에 쓰이므로 기준값은 6건
        check(f"[{tag}] revenue 배열에 입금 예정 1건 추가", len(after) == exp, f"{len(after)}건(기존 샘플 6건 + 1)")
        rec = after[0]
        check(f"[{tag}] 저장 필드 payStatus=planned · status=pending",
              rec.get("payStatus") == "planned" and rec.get("status") == "pending", rec)
        check(f"[{tag}] 저장 필드 item/client/dueDate/taxStatus/amount",
              rec.get("item") == "라이브 검증 · 12월 코칭" and rec.get("client") == "검증고객"
              and rec.get("dueDate") == "2026-12-25" and rec.get("taxStatus") == "invoice"
              and rec.get("amount") == 1200000 and rec.get("received") == 0, rec)
        check(f"[{tag}] 기존 필드 보존(다른 레코드 6건 그대로)", len(after) == 7 and after[1].get("id") == "r1")
        biztext = pg.inner_text("#bizList")
        check(f"[{tag}] 사업·매출 목록에 새 기록 반영", "라이브 검증 · 12월 코칭" in biztext)
        check(f"[{tag}] 목록 배지 '입금 예정'", "입금 예정" in pg.inner_text("#bizDueStats") + pg.inner_text("#bizList"))
        pg.wait_for_timeout(2400)
        pg.screenshot(path=str(OUT / f"my_finance_plan_biz_{tag}.png"))
        pg.eval_on_selector("#bizDetail", "el=>el.scrollIntoView({block:'center'})"); pg.wait_for_timeout(400)
        pg.locator("#bizDetail").screenshot(path=str(OUT / f"my_finance_plan_row_{tag}.png"))
        # 지출 모드 회귀: ＋기록 → 지출은 그대로 동작
        nav(pg, tag, "ledger")
        nbefore = pg.evaluate("() => JSON.parse(localStorage.getItem('mf_sample_v1')||'{}').transactions.length")
        pg.click("#fab"); pg.wait_for_timeout(300)
        check(f"[{tag}] 가계부 탭에서는 지출이 기본", "on" in (pg.get_attribute("#entryType button[data-t='expense']", "class") or ""))
        pg.fill("#entryAmount", "4500"); pg.fill("#entryMemo", "회귀 검증")
        pg.click("#entrySave"); pg.wait_for_timeout(500)
        nafter = pg.evaluate("() => JSON.parse(localStorage.getItem('mf_sample_v1')||'{}').transactions.length")
        check(f"[{tag}] 기존 지출 빠른 입력 그대로 동작", nafter == nbefore + 1, f"{nbefore} -> {nafter}")
        ctx.close()

    run({"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "locale": "ko-KR",
         "timezone_id": "Asia/Seoul", "is_mobile": True, "has_touch": True}, "mobile")
    run({"viewport": {"width": 1280, "height": 900}, "locale": "ko-KR", "timezone_id": "Asia/Seoul"}, "desktop")
    b.close()

check("콘솔 에러 0", not errs, errs[:5])
print("\n=== %d/%d PASS ===" % (sum(1 for x in res if x[1]), len(res)))
sys.exit(0 if all(x[1] for x in res) else 1)
