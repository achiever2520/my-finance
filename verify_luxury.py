#!/usr/bin/env python3
"""💎 5억 금고 럭셔리 리디자인 · 목표·일기 검증 (로컬)
   - 실제와 같은 모양의 큰 상태(계좌 18 · 거래 263 · 매출 40 · 기존 goals 필드)를 심고
     샘플 모드로 열어 ① 럭셔리 무드 ② 5억 마일스톤 ③ 목표·일기 CRUD·동기화 ④ 기존 데이터 100% 보존을 확인한다.
   실행: LD_LIBRARY_PATH=/workspace/libs/root/usr/lib/x86_64-linux-gnu:/workspace/libs/root/lib/x86_64-linux-gnu python3 verify_luxury.py
"""
import functools, http.server, json, pathlib, threading, time, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path("/workspace/projects/my-finance")
OUT = pathlib.Path("/workspace/downloads"); OUT.mkdir(exist_ok=True)

# ── 실제 데이터 모양의 더미 상태 (저장소에는 절대 넣지 않는다 — 이 스크립트는 로컬 검증용)
accounts = []
for i in range(18):
    if i % 6 == 5:
        accounts.append({"id": f"a{i}", "name": f"카드{i}", "inst": "카드사", "kind": "card",
                         "mask": f"••• {4000+i}", "dueAmount": 1200000 + i * 10000,
                         "dueDate": "2026-12-25", "status": "ok", "memo": ""})
    elif i == 4:
        accounts.append({"id": f"a{i}", "name": "증권", "inst": "증권사", "kind": "securities",
                         "mask": "••• 0004", "balance": None, "status": "unverified"})
    else:
        accounts.append({"id": f"a{i}", "name": f"계좌{i}", "inst": "은행", "kind": "bank",
                         "mask": f"••• {1000+i}", "balance": 8000000 + i * 350000,
                         "balanceDate": "2026-12-01", "status": "ok"})
transactions = []
cats = ["식비", "카페", "교통", "쇼핑", "주거", "통신", "구독", "여가", "기타"]
for i in range(263):
    mm = 12 - (i % 6)
    dd = (i % 27) + 1
    transactions.append({"id": f"t{i}", "date": f"2026-{mm:02d}-{dd:02d}",
                         "type": "income" if i % 11 == 0 else "expense",
                         "amount": 12000 + (i % 37) * 3100, "cat": "매출" if i % 11 == 0 else cats[i % 9],
                         "account": accounts[i % 12]["name"], "memo": f"내역{i}", "src": "manual"})
revenue = []
for i in range(40):
    revenue.append({"id": f"r{i}", "date": f"2026-{12-(i%4):02d}-{(i%27)+1:02d}", "month": f"2026-{12-(i%4):02d}",
                    "client": f"거래처{i}", "channel": "래피드 정산" if i % 2 else "B2B 세금계산서",
                    "amount": 300000 + i * 25000, "target": 300000 + i * 25000,
                    "received": (300000 + i * 25000) if i % 3 else 0,
                    "dueDate": "2026-12-28", "payStatus": "done" if i % 3 else "planned",
                    "status": "settled" if i % 3 else "invoiced", "memo": ""})
big_state = {
    "v": 1,
    "accounts": accounts, "transactions": transactions, "revenue": revenue,
    "fixedCosts": [{"id": f"f{i}", "item": f"고정비{i}", "amount": 50000 + i * 10000, "cycle": "월 1회",
                    "method": "자동이체", "day": 5 + i, "status": "active", "cat": "주거"} for i in range(12)],
    "subscriptions": [{"id": f"s{i}", "item": f"구독{i}", "amount": 9900 + i * 1000, "pay": "카드",
                       "day": 3 + i, "status": "active", "nextDate": "2026-12-20", "memo": ""} for i in range(11)],
    "goals": {"monthlyRevenue": 40000000, "monthlyExpense": 7000000, "monthlySaving": 30000000,
              "assetGoal": 500000000, "assetGoalDate": "2027-12", "assetStart": 90000000,
              "assetCurrent": 102000000, "assetUseAccounts": False, "monthOverrides": {},
              "weeklyInsight": "단가를 올린 게 제일 컸다", "weeklyInsightAt": "2026-12-14T00:00:00Z",
              "monthlyFocusGoal": "12월 매출 1,000만원", "monthlyFocusGoalAt": "2026-12-01T00:00:00Z",
              "monthlyFocusMonth": "2026-12"},
    "meta": {"updatedAt": "2026-12-17T12:00:00.000Z"}
}
BIG_JSON = json.dumps(big_state, ensure_ascii=False)

LIVE = "--live" in sys.argv
if LIVE:
    URL = "https://achiever2520.github.io/my-finance/index.html"
else:
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start(); time.sleep(0.3)
    URL = f"http://127.0.0.1:{srv.server_address[1]}/index.html"

res = []
def check(name, ok, detail=""):
    res.append((name, bool(ok), detail)); print(("PASS " if ok else "FAIL ") + name + ((" | " + str(detail)) if detail else ""))

def seed(ctx):
    # 새로고침마다 다시 심으면 앱이 저장한 값을 덮어쓴다 → 컨텍스트당 한 번만
    ctx.add_init_script("try{if(!localStorage.getItem('__mf_seeded')){localStorage.setItem('mf_sample_v1', %s);localStorage.setItem('__mf_seeded','1');}}catch(e){}" % json.dumps(BIG_JSON))

errs = []
with sync_playwright() as p:
    b = p.chromium.launch()

    # ── 모바일 390×844
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                        locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
    seed(ctx)
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append("CONSOLE " + m.type + ": " + m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("PAGEERROR: " + str(e)))
    pg.goto(URL + "?sample=1", wait_until="load"); pg.wait_for_timeout(1400)

    check("샘플 모드 진입", pg.is_visible("#app"))
    check("기존 데이터 보존 — 계좌 18", pg.evaluate("state.accounts.length") == 18, pg.evaluate("state.accounts.length"))
    check("기존 데이터 보존 — 거래 263", pg.evaluate("state.transactions.length") == 263, pg.evaluate("state.transactions.length"))
    check("기존 데이터 보존 — 매출 40", pg.evaluate("state.revenue.length") == 40, pg.evaluate("state.revenue.length"))
    check("기존 goals 필드 그대로", pg.evaluate("state.goals.monthlyRevenue") == 40000000
          and pg.evaluate("state.goals.weeklyInsight") == "단가를 올린 게 제일 컸다")
    check("구 스키마 호환 — visionGoals 새 필드 자동 생성", pg.evaluate("Array.isArray(state.goals.visionGoals) && state.goals.visionGoals.length") == 4,
          pg.evaluate("(state.goals.visionGoals||[]).length"))

    # ① 럭셔리 무드
    bg = pg.evaluate("getComputedStyle(document.body).backgroundImage")
    check("크림 스톤 바탕(#F5F2EB 계열)", "245, 242, 235" in bg or "246, 243, 236" in bg or "241, 237, 227" in bg, bg[:90])
    vault_bg = pg.evaluate("getComputedStyle(document.querySelector('#goalCard')).backgroundImage")
    check("금고 = 매트 블랙카드 그라데이션", "17, 19, 24" in vault_bg and "28, 31, 38" in vault_bg, vault_bg[:90])
    check("골드 포인트(#D4AF37) 쓰임", pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--gold').trim()") == "#D4AF37")
    check("홈 맨 위가 블랙 금고", pg.evaluate("[...document.querySelector('#view-home').children].find(e=>e.classList.contains('card')).id") == "goalCard",
          pg.evaluate("[...document.querySelector('#view-home').children].find(e=>e.classList.contains('card')).id"))
    check("비전 한 줄 표시", "포르쉐 오너십" in pg.inner_text("#vaultMotto"), pg.inner_text("#vaultMotto")[:40])
    check("순자산 표시", "102,000,000" in pg.inner_text(".vault-big"), pg.inner_text(".vault-big"))
    check("5억 마일스톤 핀 4개", pg.evaluate("document.querySelectorAll('#goalAssetBox .mspin').length") == 4)
    check("1억 달성 핀 빛남(102,000,000)", pg.evaluate("document.querySelectorAll('#goalAssetBox .mspin.reached').length") == 1)
    check("다음 목표 2억 표시", "2억" in pg.inner_text("#goalAssetBox .mscell.next"), pg.inner_text("#goalAssetBox .mscell.next"))
    check("마일스톤 라벨 1억·2억·3.5억·5억",
          pg.evaluate("[...document.querySelectorAll('#goalAssetBox .mscell b')].map(x=>x.innerText).join(' ')") in
          ["💎 1억 🐎 2억 🏎️ 3.5억 👑 5억"],
          pg.evaluate("[...document.querySelectorAll('#goalAssetBox .mscell b')].map(x=>x.innerText).join(' ')"))
    check("하단 탭 5개", pg.evaluate("document.querySelectorAll('.tabbar button').length") == 5)
    check("모바일 가로 스크롤 없음", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),
          pg.evaluate("document.documentElement.scrollWidth - window.innerWidth"))
    check("5탭 라벨 잘림 없음", pg.evaluate("[...document.querySelectorAll('.tabbar button')].every(b=>b.scrollWidth<=b.clientWidth+1)"))
    pg.wait_for_timeout(2400)   # 토스트 사라진 뒤
    pg.screenshot(path=str(OUT / "mf_luxury_home.png"))
    print("  ↳ downloads/mf_luxury_home.png")

    # ② 목표·일기 탭
    pg.click(".tabbar button[data-view='goals']"); pg.wait_for_timeout(500)
    check("탭 이름 '목표·일기'", pg.inner_text("#viewTitle").strip() == "목표·일기")
    check("기본 예시 목표 4개", pg.evaluate("document.querySelectorAll('#visionList .vitem').length") == 4,
          pg.evaluate("document.querySelectorAll('#visionList .vitem').length"))
    check("예시: 2027.12 순자산 5억", "2027.12 순자산 5억 달성" in pg.inner_text("#visionList"))
    check("예시: 포르쉐 / 승마 / 여행", all(s in pg.inner_text("#visionList") for s in ["포르쉐 오너십", "주 2회 승마", "원하는 나라·호텔"]))
    check("돈 목표 진행률(102,000,000/500,000,000=20%)", "20%" in pg.inner_text("#visionList"), pg.inner_text("#visionList")[:80])
    check("미래 일기 빈 상태 + 첫 일기 버튼", pg.is_visible("#diaryEmptyAdd"))
    pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / "mf_luxury_vision.png"))
    print("  ↳ downloads/mf_luxury_vision.png")

    # 미래 일기 추가 (힌트 → 본문 → 저장)
    pg.click("#diaryEmptyAdd"); pg.wait_for_timeout(350)
    check("일기 모달 열림", pg.is_visible("#diaryModal"))
    check("일기 기본 날짜 = 5억 목표 시점(2027-12-31)", pg.input_value("#diaryDate") == "2027-12-31", pg.input_value("#diaryDate"))
    pg.fill("#diaryTitle", "5억이 찍힌 아침")
    pg.click("#diaryHints button[data-hint='bank']"); pg.wait_for_timeout(150)
    check("힌트가 본문에 들어감", "500,000,000원" in pg.input_value("#diaryBody"))
    pg.click("#diarySave"); pg.wait_for_timeout(600)
    check("일기 카드 1개", pg.evaluate("document.querySelectorAll('#diaryList .ditem').length") == 1)
    check("일기 날짜 표기 2027.12.31", "2027.12.31" in pg.inner_text("#diaryList"))
    pg.click("#diaryList .ditem"); pg.wait_for_timeout(250)
    check("일기 펼치기(open)", pg.evaluate("document.querySelector('#diaryList .ditem').classList.contains('open')"))
    pg.wait_for_timeout(2400)   # 토스트가 사라진 뒤
    pg.evaluate("document.querySelector('#diaryCard').scrollIntoView({block:'start'})"); pg.wait_for_timeout(450)
    pg.screenshot(path=str(OUT / "mf_luxury_diary.png"))
    print("  ↳ downloads/mf_luxury_diary.png")

    # 목표 추가
    pg.click("#visionAdd"); pg.wait_for_timeout(300)
    pg.fill("#visionTitle", "제주 한 달 살기")
    pg.click("#visionKind button[data-k='life']"); pg.wait_for_timeout(120)
    check("경험·라이프 목표는 금액칸 숨김", pg.evaluate("document.querySelector('#visionAmtWrap').classList.contains('hidden')"))
    pg.fill("#visionWhy", "바다 보이는 집에서 아침마다 달리기")
    pg.click("#visionSave"); pg.wait_for_timeout(500)
    check("목표 5개로 늘어남", pg.evaluate("document.querySelectorAll('#visionList .vitem').length") == 5)
    check("추가한 목표 보임", "제주 한 달 살기" in pg.inner_text("#visionList"))

    # 달성 체크
    pg.evaluate("() => { const b=[...document.querySelectorAll('#visionList [data-goal-toggle]')].find(x=>x.closest('.vitem').innerText.includes('제주 한 달 살기')); b.click(); }")
    pg.wait_for_timeout(500)
    check("달성 체크 → 금빛(done)", pg.evaluate("[...document.querySelectorAll('#visionList .vitem')].some(v=>v.classList.contains('done')&&v.innerText.includes('제주 한 달 살기'))"))
    check("이룬 것 1개 표시", "이룬 것 1" in pg.inner_text("#visionStat") or "이룬 것 <b>1</b>" in pg.inner_html("#visionStat"), pg.inner_text("#visionStat"))

    # 수정
    pg.evaluate("() => { const b=[...document.querySelectorAll('#visionList [data-goal-edit]')].find(x=>x.closest('.vitem').innerText.includes('제주 한 달 살기')); b.click(); }")
    pg.wait_for_timeout(350)
    check("수정 모달에 기존 값", pg.input_value("#visionTitle") == "제주 한 달 살기", pg.input_value("#visionTitle"))
    pg.fill("#visionTitle", "제주 한 달 살기 (2027 봄)")
    pg.click("#visionSave"); pg.wait_for_timeout(450)
    check("수정 반영", "2027 봄" in pg.inner_text("#visionList"))

    # 삭제 + 되돌리기
    before = pg.evaluate("document.querySelectorAll('#visionList .vitem').length")
    pg.evaluate("() => { const b=[...document.querySelectorAll('#visionList [data-goal-del]')].find(x=>x.closest('.vitem').innerText.includes('제주 한 달 살기')); b.click(); }")
    pg.wait_for_timeout(400)
    check("삭제되면 4개", pg.evaluate("document.querySelectorAll('#visionList .vitem').length") == before - 1)
    check("되돌리기 토스트", pg.is_visible("#toastUndoBtn"))
    pg.click("#toastUndoBtn"); pg.wait_for_timeout(500)
    check("되돌리기로 복구", pg.evaluate("document.querySelectorAll('#visionList .vitem').length") == before)

    # 비전 한 줄 수정 (탭 상단)
    pg.click("#visionMottoEdit"); pg.wait_for_timeout(300)
    check("비전 모달 기본값", "포르쉐 오너십" in pg.input_value("#mottoInput"))
    pg.fill("#mottoInput", "911과 승마, 그리고 조용한 호텔 라운지 — 전부 내가 만든다")
    pg.click("#mottoSave"); pg.wait_for_timeout(450)
    check("비전 한 줄 반영", "911과 승마" in pg.inner_text("#visionMottoText"), pg.inner_text("#visionMottoText"))

    # 저장 형태 — goals 안에만, 기존 필드 유지
    snap = pg.evaluate("JSON.stringify(snapshot().goals)")
    gj = json.loads(snap)
    check("goals.visionGoals 저장", isinstance(gj.get("visionGoals"), list) and len(gj["visionGoals"]) == 5, len(gj.get("visionGoals") or []))
    check("goals.futureDiaries 저장", isinstance(gj.get("futureDiaries"), list) and len(gj["futureDiaries"]) == 1)
    check("goals.visionMotto 저장", "911과 승마" in (gj.get("visionMotto") or ""))
    check("기존 goals 필드 보존(매출 4,000만·인사이트)", gj.get("monthlyRevenue") == 40000000 and gj.get("weeklyInsight") == "단가를 올린 게 제일 컸다")
    check("거래 263 그대로", pg.evaluate("state.transactions.length") == 263)
    check("계좌 18 그대로", pg.evaluate("state.accounts.length") == 18)
    stored = json.loads(pg.evaluate("localStorage.getItem('mf_sample_v1')"))
    check("로컬 저장(mf_sample_v1)에 목표·일기 들어감", len(stored["goals"]["visionGoals"]) == 5 and len(stored["goals"]["futureDiaries"]) == 1)
    check("로컬 저장에 거래 263 그대로", len(stored["transactions"]) == 263)

    # 새로고침 후 유지 + 예시 재생성 안 됨
    pg.reload(wait_until="load"); pg.wait_for_timeout(1200)
    pg.click(".tabbar button[data-view='goals']"); pg.wait_for_timeout(500)
    check("새로고침 후 목표 5개 유지", pg.evaluate("document.querySelectorAll('#visionList .vitem').length") == 5,
          pg.evaluate("document.querySelectorAll('#visionList .vitem').length"))
    check("새로고침 후 일기 1개 유지", pg.evaluate("document.querySelectorAll('#diaryList .ditem').length") == 1)
    check("예시가 중복 생성되지 않음", pg.evaluate("state.goals.visionGoals.filter(g=>g.id&&g.id.indexOf('vg_seed_')===0).length") == 4)

    # 홈 금고 비전 연동
    pg.click(".tabbar button[data-view='home']"); pg.wait_for_timeout(500)
    check("홈 금고에 수정한 비전", "911과 승마" in pg.inner_text("#vaultMotto"))

    # 일기 삭제
    pg.click(".tabbar button[data-view='goals']"); pg.wait_for_timeout(300)
    pg.click("#diaryList .ditem"); pg.wait_for_timeout(200)
    pg.click("#diaryList [data-diary-del]"); pg.wait_for_timeout(400)
    check("일기 삭제", pg.evaluate("document.querySelectorAll('#diaryList .ditem').length") == 0)
    pg.click("#toastUndoBtn"); pg.wait_for_timeout(450)
    check("일기 되돌리기", pg.evaluate("document.querySelectorAll('#diaryList .ditem').length") == 1)

    # 다른 탭 회귀(기존 기능)
    for v, t in [("ledger", "가계부"), ("biz", "사업·매출"), ("fixed", "고정비·구독")]:
        pg.click(f".tabbar button[data-view='{v}']"); pg.wait_for_timeout(320)
        check(f"탭 {t} 정상", pg.inner_text("#viewTitle").strip() == t)
    check("사업 매출 목표 금고(블랙) 유지", "17, 19, 24" in pg.evaluate("getComputedStyle(document.querySelector('#bizGoalCard')).backgroundImage"))

    # ── 데스크톱 1280×900
    c2 = b.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul")
    seed(c2)
    p2 = c2.new_page()
    p2.on("console", lambda m: errs.append("CONSOLE2 " + m.type + ": " + m.text) if m.type == "error" else None)
    p2.on("pageerror", lambda e: errs.append("PAGEERROR2: " + str(e)))
    p2.goto(URL + "?sample=1", wait_until="load"); p2.wait_for_timeout(1200)
    check("데스크톱 사이드바 5탭", p2.evaluate("document.querySelectorAll('.side nav button').length") == 5)
    check("데스크톱 가로 스크롤 없음", p2.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
    p2.screenshot(path=str(OUT / "mf_luxury_home_desktop.png"))
    print("  ↳ downloads/mf_luxury_home_desktop.png")
    p2.click(".side nav button[data-view='goals']"); p2.wait_for_timeout(500)
    p2.screenshot(path=str(OUT / "mf_luxury_vision_desktop.png"))
    print("  ↳ downloads/mf_luxury_vision_desktop.png")

    # 잠금 화면(비로그인) 무드
    c3 = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
    p3 = c3.new_page()
    p3.goto(URL, wait_until="load"); p3.wait_for_timeout(1200)
    check("잠금 화면 정상", p3.is_visible("#lock") and not p3.is_visible("#app"))
    p3.screenshot(path=str(OUT / "mf_luxury_login.png"))
    b.close()

check("콘솔·페이지 에러 0", not errs, errs[:5])
print("\n=== %d/%d PASS ===" % (sum(1 for x in res if x[1]), len(res)))
sys.exit(0 if all(x[1] for x in res) else 1)
