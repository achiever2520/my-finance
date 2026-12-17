#!/usr/bin/env python3
"""my-finance 로컬 검증: 잠금 화면·샘플 모드·탭·입력·필터·스크린샷."""
import os, json, subprocess, sys, time, threading, http.server, socketserver, functools, pathlib, re

ROOT = pathlib.Path("/workspace/projects/my-finance")
PORT = 0
SHOT = pathlib.Path("/workspace/downloads")
SHOT.mkdir(exist_ok=True)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


_srv = http.server.HTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(ROOT)))
PORT = _srv.server_address[1]
threading.Thread(target=_srv.serve_forever, daemon=True).start(); time.sleep(0.5)

from playwright.sync_api import sync_playwright

results = []
def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (" | " + str(detail) if detail else ""))

# 실제 금융 문자열 목록은 저장소에 넣지 않는다(로컬 파일에서 읽는다).
_FF = os.environ.get("MF_FORBIDDEN", "/workspace/downloads/my_finance_forbidden.txt")
FORBIDDEN = [l.strip() for l in open(_FF, encoding="utf-8") if l.strip()] if os.path.exists(_FF) else []

errors, failed = [], []

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width":390,"height":844}, device_scale_factor=2,
                        locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type=="error" else None)
    page.on("requestfailed", lambda r: failed.append(r.url))
    page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load")
    page.wait_for_timeout(1200)

    check("HTTP 200 (local)", page.evaluate("document.readyState")=="complete")
    check("잠금 화면 노출", page.is_visible("#lock"))
    check("앱 화면 숨김", not page.is_visible("#app"))
    check("로그인 폼 존재", page.is_visible("#authEmail") and page.is_visible("#authSubmit"))
    check("카카오 버튼 존재", page.is_visible("#kakaoBtn"))
    check("샘플 버튼 존재", page.is_visible("#sampleBtn"))
    body = page.content()
    leaked = [s for s in FORBIDDEN if s in body]
    check("비로그인 HTML에 실제 금융데이터 없음", not leaked, leaked)
    check("Pretendard 폰트 로드", page.evaluate("getComputedStyle(document.body).fontFamily").find("Pretendard")>=0)
    page.screenshot(path=str(SHOT/"my_finance_login.png"))
    print("  ↳ downloads/my_finance_login.png")

    # ── 샘플 모드
    page.click("#sampleBtn")
    page.wait_for_timeout(500)
    check("샘플 진입: 앱 표시", page.is_visible("#app"))
    check("샘플 배너", page.is_visible("#sampleBanner"))
    check("홈 순현금흐름 표시", page.inner_text("#homeNet").strip() != "")
    check("홈 계좌 5개", page.evaluate("document.querySelectorAll('#acctList [data-acct]').length")==5)
    check("다가오는 결제 렌더", page.evaluate("document.querySelectorAll('#upcomingList .row').length")>=3,
          page.evaluate("document.querySelectorAll('#upcomingList .row').length"))
    check("목표 바 렌더", page.evaluate("document.querySelector('#revBar').style.width") != "")
    page.screenshot(path=str(SHOT/"my_finance_sample_dashboard.png"), full_page=False)
    print("  ↳ downloads/my_finance_sample_dashboard.png")

    # ── 탭 이동
    for v, title in [("ledger","가계부"),("biz","사업·매출"),("fixed","고정비·구독"),("home","홈")]:
        page.click(f".tabbar button[data-view='{v}']")
        page.wait_for_timeout(250)
        check(f"탭 {title}", page.inner_text("#viewTitle").strip()==title)

    # ── 가계부 필터
    page.click(".tabbar button[data-view='ledger']")
    page.wait_for_timeout(300)
    n_all = page.evaluate("document.querySelectorAll('#ledList .tx').length")
    check("가계부 거래 렌더", n_all==12, n_all)
    page.select_option("#ledType", "income")
    page.wait_for_timeout(200)
    check("구분 필터(수입)", page.evaluate("document.querySelectorAll('#ledList .tx').length")==3,
          page.evaluate("document.querySelectorAll('#ledList .tx').length"))
    page.select_option("#ledType", "all")
    page.fill("#ledQuery", "월세")
    page.wait_for_timeout(200)
    check("검색 필터", page.evaluate("document.querySelectorAll('#ledList .tx').length")==1,
          page.evaluate("document.querySelectorAll('#ledList .tx').length"))
    page.fill("#ledQuery", "")
    page.wait_for_timeout(150)

    # ── 빠른 입력
    page.click("#fab")
    page.wait_for_timeout(300)
    page.fill("#entryAmount", "12345")
    page.fill("#entryMemo", "검증 지출")
    page.click("#entrySave")
    page.wait_for_timeout(500)
    check("빠른 입력 저장", page.evaluate("document.querySelectorAll('#ledList .tx').length")==13,
          page.evaluate("document.querySelectorAll('#ledList .tx').length"))

    # ── 집계 제외(지출 아님) 토글
    page.click("#fab"); page.wait_for_timeout(280)
    check("빠른 입력에 집계 제외 체크박스", page.is_visible("#entryExcluded"))
    page.click("#entryModal [data-close]"); page.wait_for_timeout(220)
    out_before = page.inner_text("#ledOut").strip()
    page.click("#ledList .tx[data-tx='t2']"); page.wait_for_timeout(320)
    check("상세 모달에 집계 제외 체크박스", page.is_visible("#txExcluded"))
    check("모달 체크박스 초기값 해제", page.eval_on_selector("#txExcluded", "e => e.checked") is False)
    page.check("#txExcluded"); page.click("#txSave"); page.wait_for_timeout(460)
    check("제외 저장: 행 흐리게(excluded 클래스)",
          page.evaluate("document.querySelector(\".tx[data-tx='t2']\").classList.contains('excluded')"))
    check("제외 저장: 집계 제외 배지·해제 버튼",
          "집계 제외" in page.inner_text("#ledList") and page.evaluate("document.querySelectorAll('[data-excl-off]').length")==1)
    check("제외 저장: 지출 합계에서 빠짐", page.inner_text("#ledOut").strip() != out_before, f"{out_before} → {page.inner_text('#ledOut')}")
    check("합계줄에 제외 건수·금액", (not page.eval_on_selector("#ledExclWrap", "e => e.classList.contains('hidden')"))
          and "1건" in page.inner_text("#ledExcl") and "92만" in page.inner_text("#ledExcl"), page.inner_text("#ledExcl"))
    page.click("#ledHideExcl"); page.wait_for_timeout(300)
    check("집계 제외 숨기기 필터", page.evaluate("document.querySelectorAll('#ledList .tx').length")==12,
          page.evaluate("document.querySelectorAll('#ledList .tx').length"))
    page.click("#ledHideExcl"); page.wait_for_timeout(300)
    page.click("[data-excl-off='t2']"); page.wait_for_timeout(420)
    check("해제 버튼 → 집계 복귀", page.inner_text("#ledOut").strip()==out_before
          and page.eval_on_selector("#ledExclWrap", "e => e.classList.contains('hidden')"), page.inner_text("#ledOut"))

    # ── 고정비 상태 토글
    page.click(".tabbar button[data-view='fixed']")
    page.wait_for_timeout(300)
    fsum_before = page.inner_text("#fixedTotal")
    page.click("[data-fstatus='f1']")
    page.wait_for_timeout(300)
    check("고정비 상태 토글 반영", page.inner_text("#fixedTotal") != fsum_before, f"{fsum_before} → {page.inner_text('fixedTotal') if False else page.inner_text('#fixedTotal')}")

    # ── 매출 탭
    page.click(".tabbar button[data-view='biz']")
    page.wait_for_timeout(300)
    bch = page.inner_text("#bizChannels")
    check("채널별 매출 — 전체 매출·기간 표기", "전체 매출" in bch and "2026.11 ~ 2026.12" in bch, bch.replace("\n"," / ")[:120])
    check("채널 설명 4종", all(x in bch for x in ["래피드 정산","클래스101","B2B 세금계산서","계좌 직접입금"]))
    check("증빙 미발행·미수 경고 카드", page.evaluate("document.querySelectorAll('#bizWarn .wcard').length")>=1)
    page.click("#bizWarn .wcard"); page.wait_for_timeout(300)
    check("경고 카드를 누르면 상세 목록", page.evaluate("document.querySelectorAll('#bizWarn .wdet .wrow').length")>=1)
    page.click("#bizWarn .wcard"); page.wait_for_timeout(200)

    # ── 이번 달 목표 카드 + 서비스·단가·인원·세금 메모 구조
    check("사업 매출 목표 카드", page.is_visible("#bizGoalCard") and "사업 매출 목표" in page.inner_text("#bizGoalCard"))
    check("사업 탭에 가계부 수입·순현금흐름 없음", "수입(가계부)" not in page.inner_text("#view-biz") and "순현금흐름" not in page.inner_text("#view-biz"))
    check("목표 카드에 달성률·남은 금액", page.is_visible("#bizGoalPct") and page.is_visible("#bizGoalRemain"))
    page.click("#bizAdd"); page.wait_for_timeout(320)
    check("매출 모달: 서비스명·총액·세금·예정일(월/일)",
          page.is_visible("#bizItem") and page.is_visible("#bizTarget") and page.is_visible("#bizTax")
          and page.get_attribute("#bizDueDate", "type") != "date" and page.locator("#bizUnit").count() == 0
          and page.locator("#bizHead").count() == 0)
    check("세금 항목 선택지 4종",
          ["미발행", "현금영수증 발행", "전자세금계산서 발행", "플랫폼·카드정산(해당없음)"]
          == page.eval_on_selector_all("#bizTax option", "els => els.map(e => e.textContent)"))
    page.fill("#bizTarget", "200000"); page.wait_for_timeout(200)
    check("총액 입력 그대로", page.eval_on_selector("#bizTarget", "e => e.value") == "200,000",
          page.eval_on_selector("#bizTarget", "e => e.value"))
    page.fill("#bizDueDate", "12/25"); page.wait_for_timeout(250)
    check("월/일 예정일 해석 안내", "2026.12.25" in page.inner_text("#bizDueHint"), page.inner_text("#bizDueHint"))
    page.click("#bizModal [data-close]"); page.wait_for_timeout(220)

    # ── 설정 모달
    page.click("#settingsBtn")
    page.wait_for_timeout(300)
    check("설정 모달", page.is_visible("#setModal"))
    check("저장 위치 표기", "샘플" in page.inner_text("#setStorage"), page.inner_text("#setStorage"))
    page.click("#setModal [data-close]")

    # ── 데스크톱
    ctx2 = b.new_context(viewport={"width":1280,"height":900}, locale="ko-KR", timezone_id="Asia/Seoul")
    p2 = ctx2.new_page()
    p2.on("console", lambda m: errors.append(m.text) if m.type=="error" else None)
    p2.goto(f"http://127.0.0.1:{PORT}/index.html?sample=1", wait_until="load")
    p2.wait_for_timeout(1200)
    check("데스크톱 사이드바", p2.is_visible(".side"))
    check("데스크톱 샘플 자동 진입", p2.is_visible("#app"))
    p2.screenshot(path=str(SHOT/"my_finance_desktop.png"))
    print("  ↳ downloads/my_finance_desktop.png")
    b.close()

check("콘솔 에러 0", not errors, errors[:4])
check("실패 요청 0", not failed, failed[:4])
print("\n=== %d/%d PASS ===" % (sum(1 for r in results if r[1]), len(results)))
sys.exit(0 if all(r[1] for r in results) else 1)
