#!/usr/bin/env python3
"""라이브 배포 검증 — https://achiever2520.github.io/my-finance/
   · HTTP 200 / 비로그인 HTML에 실제 금융 데이터 0건
   · 잠금 화면 · 샘플 모드 · 탭 · 콘솔 에러 0
   · 스크린샷 downloads/my_finance_login.png / my_finance_sample_dashboard.png
실행: LD_LIBRARY_PATH=... python3 verify_live.py
"""
import os, json, pathlib, sys, urllib.request, functools, http.server, threading, time
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path("/workspace/projects/my-finance")
if "--local" in sys.argv:          # 배포 전 로컬 확인용
    class _Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    _srv = http.server.HTTPServer(("127.0.0.1", 0), functools.partial(_Q, directory=str(ROOT)))
    threading.Thread(target=_srv.serve_forever, daemon=True).start(); time.sleep(0.4)
    URL = f"http://127.0.0.1:{_srv.server_address[1]}/index.html"
else:
    URL = "https://achiever2520.github.io/my-finance/"
OUT = pathlib.Path("/workspace/downloads")
OUT.mkdir(exist_ok=True)

# 실제 금융 문자열 목록은 저장소에 넣지 않는다(로컬 파일에서 읽는다).
_FF = os.environ.get("MF_FORBIDDEN", "/workspace/downloads/my_finance_forbidden.txt")
FORBIDDEN = [l.strip() for l in open(_FF, encoding="utf-8") if l.strip()] if os.path.exists(_FF) else []

res = []
def check(n, ok, d=""):
    res.append((n, bool(ok), d)); print(("PASS " if ok else "FAIL ") + n + (" | " + str(d) if d else ""))

# 1) 원본 응답
r = urllib.request.urlopen(URL, timeout=30)
html = r.read().decode("utf-8", "ignore")
check("HTTP 200", r.status == 200, r.status)
check("title", "<title>5억 금고</title>" in html)
check("홈 화면 이름(manifest·apple-mobile-web-app-title)", 'rel="manifest"' in html
      and 'apple-mobile-web-app-title" content="5억 금고' in html)
check("브랜드 이름 = 5억 금고", "<h1>5억 금고</h1>" in html and "<h1>my finance</h1>" not in html)
try:
    _m = json.loads(urllib.request.urlopen(urllib.request.urljoin(URL, "manifest.json"), timeout=25).read().decode("utf-8"))
    check("manifest.json — name·short_name = 5억 금고", _m.get("name") == "5억 금고" and _m.get("short_name") == "5억 금고",
          (_m.get("name"), _m.get("short_name")))
    check("manifest 아이콘 192·512", any(i.get("sizes") == "192x192" for i in _m.get("icons", []))
          and any(i.get("sizes") == "512x512" for i in _m.get("icons", [])))
except Exception as e:
    check("manifest.json 도달", False, e)
leaked = [s for s in FORBIDDEN if s in html]
check("배포 HTML에 금융 데이터 0건", not leaked, leaked)
check("외부 스크립트는 Pretendard + supabase-js 뿐",
      html.count("<script src=") == 1 and "supabase-js" in html)
check("카카오 버튼 피드백·명시적 이동 코드 포함",
      "카카오 로그인 이동 중" in html and "window.location.assign(data.url)" in html)

errs, failed = [], []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width":390,"height":844}, device_scale_factor=2,
                        locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("requestfailed", lambda q: failed.append(q.url))
    pg.goto(URL, wait_until="load"); pg.wait_for_timeout(1600)

    check("잠금 화면", pg.is_visible("#lock"))
    check("앱 화면 숨김(비로그인)", not pg.is_visible("#app"))
    check("로그인·카카오·샘플 버튼",
          pg.is_visible("#authSubmit") and pg.is_visible("#kakaoBtn") and pg.is_visible("#sampleBtn"))
    dom = pg.content()
    leaked2 = [s for s in FORBIDDEN if s in dom]
    check("비로그인 DOM에 금융 데이터 0건", not leaked2, leaked2)
    pg.screenshot(path=str(OUT / "my_finance_login.png"))
    print("  ↳ downloads/my_finance_login.png")

    pg.click("#sampleBtn"); pg.wait_for_timeout(700)
    check("샘플 모드 진입", pg.is_visible("#app") and pg.is_visible("#sampleBanner"))
    check("홈 금액 렌더", pg.inner_text("#homeNet").strip().endswith("원"))
    check("계좌 5개", pg.evaluate("document.querySelectorAll('#acctList [data-acct]').length") == 5)
    check("다가오는 결제", pg.evaluate("document.querySelectorAll('#upcomingList .row').length") >= 3)
    check("샘플 값은 전부 더미", "샘플" in pg.inner_text("#acctList"))
    pg.wait_for_timeout(2600)  # 토스트가 사라진 뒤 촬영
    pg.screenshot(path=str(OUT / "my_finance_sample_dashboard.png"))
    print("  ↳ downloads/my_finance_sample_dashboard.png")

    for v, t in [("ledger","가계부"),("biz","사업·매출"),("fixed","고정비·구독")]:
        pg.click(f".tabbar button[data-view='{v}']"); pg.wait_for_timeout(300)
        check(f"탭 {t}", pg.inner_text("#viewTitle").strip() == t)
    pg.click(".tabbar button[data-view='ledger']"); pg.wait_for_timeout(250)
    pg.click("#fab"); pg.wait_for_timeout(300)
    pg.fill("#entryAmount", "5500"); pg.fill("#entryMemo", "라이브 검증")
    pg.click("#entrySave"); pg.wait_for_timeout(500)
    check("라이브 빠른 입력", pg.evaluate("document.querySelectorAll('#ledList .tx').length") == 13,
          pg.evaluate("document.querySelectorAll('#ledList .tx').length"))
    pg.screenshot(path=str(OUT / "my_finance_sample_ledger.png"))

    c2 = b.new_context(viewport={"width":1280,"height":900}, locale="ko-KR", timezone_id="Asia/Seoul")
    p2 = c2.new_page()
    p2.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    p2.goto(URL + "?sample=1", wait_until="load"); p2.wait_for_timeout(1500)
    check("데스크톱 사이드바", p2.is_visible(".side"))
    p2.screenshot(path=str(OUT / "my_finance_desktop.png"))
    print("  ↳ downloads/my_finance_desktop.png")

    # 인증 경로(계정을 새로 만들지 않는 범위)
    c3 = b.new_context(viewport={"width":390,"height":844}, locale="ko-KR")
    p3 = c3.new_page()
    p3.goto(URL, wait_until="load"); p3.wait_for_timeout(1500)
    p3.fill("#authEmail", "qa-check@example.com"); p3.fill("#authPw", "not-a-real-password-1")
    p3.click("#authSubmit"); p3.wait_for_timeout(4000)
    msg = p3.inner_text("#authMsg").strip()
    check("Supabase 이메일 로그인 응답", "비밀번호" in msg or "이메일" in msg, msg)
    check("로그인 실패 시 앱 화면 안 열림", not p3.is_visible("#app"))

    c4 = b.new_context(viewport={"width":390,"height":844}, locale="ko-KR")
    p4 = c4.new_page()
    p4.goto(URL, wait_until="load"); p4.wait_for_timeout(1400)
    p4.click("#kakaoBtn", no_wait_after=True)
    try:
        p4.wait_for_url(lambda u: "kakao" in u, timeout=20000)
        ok = True
    except Exception:
        ok = False
    check("카카오 OAuth로 이동", ok, p4.url[:80])

    # 카카오 버튼 피드백: 클릭과 동시에 상태를 읽어 '이동 중...' 표시·잠금 확인
    c5 = b.new_context(viewport={"width":390,"height":844}, locale="ko-KR", timezone_id="Asia/Seoul")
    p5 = c5.new_page()
    p5.goto(URL, wait_until="load"); p5.wait_for_timeout(1500)
    fb = p5.evaluate("() => { const b=document.querySelector('#kakaoBtn'); b.click(); return {t:(b.textContent||'').trim(), d:!!b.disabled}; }")
    check("카카오 클릭 즉시 '이동 중...' 피드백·버튼 잠금", "이동 중" in fb["t"] and fb["d"] is True, fb)
    p5.wait_for_timeout(300)
    c5.close()

    # 이동이 막힌 경우: 10초 뒤 버튼 복구 + 안내 (OAuth 응답을 스텁해 페이지 유지)
    c6 = b.new_context(viewport={"width":390,"height":844}, locale="ko-KR", timezone_id="Asia/Seoul")
    p6 = c6.new_page()
    p6.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    p6.goto(URL, wait_until="load"); p6.wait_for_timeout(1500)
    p6.evaluate("() => { sb.auth.signInWithOAuth = async () => ({data:{url:'#kakao-blocked'}, error:null}); }")
    p6.click("#kakaoBtn", no_wait_after=True); p6.wait_for_timeout(900)
    mid = p6.evaluate("({t:document.querySelector('#kakaoBtn').textContent.trim(), d:document.querySelector('#kakaoBtn').disabled})")
    check("카카오 이동 중 버튼 잠김·'이동 중' 표시", "이동 중" in mid["t"] and mid["d"] is True, mid)
    p6.wait_for_timeout(10500)
    fb2 = p6.evaluate("({t:document.querySelector('#kakaoBtn').textContent.trim(), d:document.querySelector('#kakaoBtn').disabled, m:document.querySelector('#authMsg').textContent.trim()})")
    check("10초 안에 이동 안 되면 버튼 복구 + 안내", fb2["d"] is False and "카카오로 시작하기" in fb2["t"] and "차단" in fb2["m"], fb2)
    p6.screenshot(path=str(OUT / "my_finance_kakao_feedback.png"))
    print("  ↳ downloads/my_finance_kakao_feedback.png")
    # 에러 응답이면 즉시 복구 + 한국어 안내
    p6.evaluate("() => { sb.auth.signInWithOAuth = async () => ({data:null, error:{message:'provider is not enabled'}}); }")
    p6.click("#kakaoBtn"); p6.wait_for_timeout(1000)
    fb3 = p6.evaluate("({d:document.querySelector('#kakaoBtn').disabled, m:document.querySelector('#authMsg').textContent.trim()})")
    check("카카오 에러 시 버튼 복구·한국어 안내", fb3["d"] is False and "준비 중" in fb3["m"], fb3)
    c6.close()
    b.close()

check("콘솔 에러 0", not errs, errs[:4])
check("실패 요청 0", not failed, failed[:4])
print("\n=== %d/%d PASS ===" % (sum(1 for x in res if x[1]), len(res)))
sys.exit(0 if all(x[1] for x in res) else 1)
