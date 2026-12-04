#!/usr/bin/env python3
"""my-finance 로컬 검증: 잠금 화면·샘플 모드·탭·입력·필터·스크린샷."""
import json, subprocess, sys, time, threading, http.server, socketserver, functools, pathlib, re

ROOT = pathlib.Path("/workspace/projects/my-finance")
PORT = 0
SHOT = pathlib.Path("/workspace/downloads")
SHOT.mkdir(exist_ok=True)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


_srv = http.server.HTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=str(ROOT)))
PORT = _srv.server_address[1]
threading.Thread(target=_srv.serve_forever, daemon=True).start(); time.sleep(0.5)

from playwright.sync_api import sync_playwright

results = []
def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (" | " + str(detail) if detail else ""))

FORBIDDEN = ["394-910471", "394910471", "484,666", "484666", "2,276,618", "2276618",
             "황아진", "010-8488", "9764kim", "413-04-58119", "582-04-02584",
             "7,057,751", "15,160,796", "weaka1", "3333-38-4227383", "취국찬", "최국찬"]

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
    check("사업 KPI 4개", page.evaluate("document.querySelectorAll('#bizKpis .kpi').length")==4)
    check("증빙 공백 경고", page.evaluate("document.querySelectorAll('#bizWarn .banner').length")>=1)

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
