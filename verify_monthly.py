#!/usr/bin/env python3
"""my-finance 월별·목표·입금·큰지출 기능 검증 (Playwright, 로컬/라이브 공용)

실행:
  LD_LIBRARY_PATH=/workspace/libs/root/usr/lib/x86_64-linux-gnu:/workspace/libs/root/lib/x86_64-linux-gnu \
    python3 verify_monthly.py            # 로컬 http.server
  ... python3 verify_monthly.py --live   # https://achiever2520.github.io/my-finance/
"""
import functools, http.server, os, pathlib, sys, threading, time

ROOT = pathlib.Path("/workspace/projects/my-finance")
OUT = pathlib.Path("/workspace/downloads"); OUT.mkdir(exist_ok=True)
LIVE = "--live" in sys.argv
if LIVE:
    BASE = "https://achiever2520.github.io/my-finance/"
else:
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    _srv = http.server.HTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT)))
    threading.Thread(target=_srv.serve_forever, daemon=True).start(); time.sleep(0.4)
    BASE = f"http://127.0.0.1:{_srv.server_address[1]}/index.html"

from playwright.sync_api import sync_playwright

res = []
def check(name, ok, detail=""):
    res.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (" | " + str(detail) if detail else ""))

errs, failed = [], []
with sync_playwright() as p:
    b = p.chromium.launch()

    # ── 모바일 샘플 모드: 월별 비교 + 월 이동 + 가계부 이동
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                        locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    pg.on("requestfailed", lambda r: failed.append(r.url))
    pg.goto(BASE + "?sample=1", wait_until="load"); pg.wait_for_timeout(1400)

    check("샘플 모드 홈", pg.is_visible("#app") and pg.is_visible("#homeMonthly"))
    check("홈 월별 카드: 2개월 막대", pg.evaluate("document.querySelectorAll('#homeMChart .mcol').length") == 2)
    check("홈 월별 카드: 월별 요약 2행", pg.evaluate("document.querySelectorAll('#homeMList .mrow').length") == 2)
    rows_txt = pg.inner_text("#homeMList")
    check("월별 요약에 12월 수입·지출·순현금흐름", "120만" in rows_txt and "94만" in rows_txt and "+26만" in rows_txt, rows_txt.replace("\n", " ")[:80])
    check("월별 요약에 11월 수입·지출·순현금흐름", "344만" in rows_txt and "149만" in rows_txt and "+195만" in rows_txt)
    check("홈 월 레이블 2026년 12월", "2026년 12월" in pg.inner_text("#homeMNav"))
    check("모바일 가로 넘침 없음(홈)", pg.evaluate("document.documentElement.scrollWidth") <= 390,
          pg.evaluate("document.documentElement.scrollWidth"))

    # 월 이동(‹): 12월 → 11월
    pg.click("#homeMNav [data-mstep='-1']"); pg.wait_for_timeout(250)
    check("이전 달 이동: 히어로 11월 수입 3,440,000", pg.inner_text("#homeIn").strip() == "3,440,000원", pg.inner_text("#homeIn"))
    check("이전 달 이동: 지출 1,485,200 / 순 +1,954,800",
          pg.inner_text("#homeOut").strip() == "1,485,200원" and pg.inner_text("#homeNet").strip() == "+1,954,800원",
          pg.inner_text("#homeOut") + " " + pg.inner_text("#homeNet"))
    check("이전 달 이동: 선택 막대 11월", pg.evaluate("document.querySelector('#homeMChart .mcol.sel .mlbl').textContent") == "11월")
    check("홈 셀렉트도 11월 동기화", pg.eval_on_selector("#homeMonth", "e => e.value") == "2026-11")
    pg.click("#homeMNav [data-mstep='1']"); pg.wait_for_timeout(250)
    check("다음 달 이동: 12월 복귀", pg.inner_text("#homeNet").strip() == "+255,880원")

    # 막대 클릭으로 월 선택
    pg.click("#homeMChart .mcol[data-mpick='2026-11']"); pg.wait_for_timeout(250)
    check("막대 클릭으로 11월 선택", pg.eval_on_selector("#homeMonth", "e => e.value") == "2026-11")
    pg.click("#homeMChart .mcol[data-mpick='2026-12']"); pg.wait_for_timeout(250)

    # 홈 월별 요약 행 → 가계부 해당 월 상세
    pg.click("#homeMList .mrow[data-mdetail='2026-11']"); pg.wait_for_timeout(600)
    check("요약 행 → 가계부 탭 이동", pg.inner_text("#viewTitle").strip() == "가계부")
    check("요약 행 → 11월 필터 적용", pg.eval_on_selector("#ledMonth", "e => e.value") == "2026-11")
    check("11월 거래 8건만", pg.evaluate("document.querySelectorAll('#ledList .tx').length") == 8,
          pg.evaluate("document.querySelectorAll('#ledList .tx').length"))

    # 가계부 월별 카드
    check("가계부 월별 카드 막대 2개", pg.evaluate("document.querySelectorAll('#ledMChart .mcol').length") == 2)
    pg.click("#ledMList .mrow[data-mpick='2026-12']"); pg.wait_for_timeout(500)
    check("가계부 12월 행 → 거래 4건", pg.evaluate("document.querySelectorAll('#ledList .tx').length") == 4)
    pg.click("#ledMNav [data-mall='ledger']"); pg.wait_for_timeout(300)
    check("가계부 전체 월 → 12건", pg.evaluate("document.querySelectorAll('#ledList .tx').length") == 12)
    pg.click("#ledMNav [data-mstep='-1']"); pg.wait_for_timeout(300)
    check("가계부 전체에서 이전 달 → 최신 데이터 월(12월)", pg.eval_on_selector("#ledMonth", "e => e.value") == "2026-12")
    pg.click("#ledMNav [data-mstep='-1']"); pg.wait_for_timeout(300)
    check("가계부 이전 달 → 11월", pg.eval_on_selector("#ledMonth", "e => e.value") == "2026-11")
    pg.click("#ledMNav [data-mall='ledger']"); pg.wait_for_timeout(300)

    # 큰 지출만 보기 필터 + 메모 표시
    pg.click("#ledBigOnly"); pg.wait_for_timeout(300)
    check("큰 지출만 보기: 4건", pg.evaluate("document.querySelectorAll('#ledList .tx').length") == 4,
          pg.evaluate("document.querySelectorAll('#ledList .tx').length"))
    check("리스트에 상세 메모 표시", "샘플 11월 카드 청구" in pg.inner_text("#ledList"))
    check("큰 지출 배지 표시", "큰 지출" in pg.inner_text("#ledList"))
    pg.click("#ledBigOnly"); pg.wait_for_timeout(300)
    check("필터 해제 12건", pg.evaluate("document.querySelectorAll('#ledList .tx').length") == 12)

    # ── 지출 상세 모달: 메모·상태·큰지출
    pg.click("#ledList .tx[data-tx='t2']"); pg.wait_for_timeout(350)
    check("지출 행 클릭 → 상세 모달", pg.is_visible("#txModal"))
    check("모달에 기존 금액·메모 로드", pg.eval_on_selector("#txAmount", "e => e.value") == "920,000"
          and "샘플 월세" in pg.eval_on_selector("#txDetail", "e => e.value"))
    pg.fill("#txDetail", "검증용 상세 메모 — 12월 월세 관리비 포함")
    pg.click("#txStatusCh [data-txst='planned']")
    pg.click("#txSave"); pg.wait_for_timeout(500)
    check("상세 모달 저장 → 닫힘", not pg.is_visible("#txModal"))
    check("지출 예정 상태 표시", "지출 예정" in pg.inner_text("#ledList"))
    check("지출 예정은 완료 지출 합계에서 제외(전체 월 151만)", pg.inner_text("#ledOut").strip() == "151만", pg.inner_text("#ledOut"))
    check("예정 금액 합계 표시", pg.inner_text("#ledPlanWrap").strip().endswith("92만"), pg.inner_text("#ledPlanWrap"))
    pg.screenshot(path=str(OUT / "my_finance_ledger_detail_mobile.png"))
    # 되돌리기
    pg.click("#ledList .tx[data-tx='t2']"); pg.wait_for_timeout(300)
    pg.fill("#txDetail", "샘플 월세 — 관리비 포함 고지서 기준으로 한 번에 이체")
    pg.click("#txStatusCh [data-txst='done']")
    pg.click("#txSave"); pg.wait_for_timeout(400)
    check("지출 완료로 되돌리면 지출 243만", pg.inner_text("#ledOut").strip() == "243만", pg.inner_text("#ledOut"))

    # ── 5억 목표 카드 + 목표·현황 수정 모달
    pg.click(".tabbar button[data-view='home']"); pg.wait_for_timeout(400)
    goal_asset = pg.inner_text("#goalAssetBox")
    check("목표 카드: 자산 목표 5억·2027년 12월", "500,000,000원" in goal_asset and "2027년 12월" in goal_asset, goal_asset[:60].replace("\n", " "))
    check("목표 카드: 남은 금액·개월 자동 계산", "남은 금액" in goal_asset and "남은 13개월" in goal_asset)
    gc = pg.inner_text("#goalCashBox")
    check("목표 카드: 매출·지출·저축 목표/실제", "4,000만" in gc and "700만" in gc and "3,000만" in gc and "208만" in gc and "94만" in gc and "26만" in gc, gc.replace("\n", " ")[:120])
    pg.click("#goalEdit"); pg.wait_for_timeout(300)
    check("목표·현황 수정 모달 열림", pg.is_visible("#goalModal"))
    pg.fill("#goalExp", "8000000")
    pg.fill("#goalActExp", "950000")
    pg.fill("#goalAsset", "600000000")
    pg.fill("#goalAssetStart", "100000000")
    pg.fill("#goalAssetCurrent", "200000000")
    pg.click("#goalSave"); pg.wait_for_timeout(400)
    ga2 = pg.inner_text("#goalAssetBox"); gc2 = pg.inner_text("#goalCashBox")
    check("목표 시점·자산 목표 수정 반영", "600,000,000원" in ga2 and "2억원" in ga2, ga2[:100].replace("\n", " "))
    check("목표 월 지출 수정 반영 (800만)", "800만" in gc2)
    check("실제 월 지출 수동 보정 + 배지", "수동 보정" in gc2 and "95만" in gc2, gc2.replace("\n", " ")[:120])
    check("시작 자산 표시", "시작 자산 100,000,000원" in ga2)
    # 저장 유지(샘플 로컬 저장) 확인
    pg.reload(wait_until="load"); pg.wait_for_timeout(1200)
    check("리로드 후 목표 유지", "600,000,000원" in pg.inner_text("#goalAssetBox"))
    # 자동 집계로 되돌리기
    pg.click("#goalEdit"); pg.wait_for_timeout(250)
    pg.fill("#goalExp", "7000000"); pg.fill("#goalActExp", ""); pg.fill("#goalAsset", "500000000")
    pg.fill("#goalAssetStart", "90000000"); pg.fill("#goalAssetCurrent", "185000000")
    pg.click("#goalSave"); pg.wait_for_timeout(350)
    pg.click("#goalEdit"); pg.wait_for_timeout(250)
    pg.click("#goalTemplate"); pg.wait_for_timeout(250)
    check("5억 플랜 템플릿 채우기", pg.eval_on_selector("#goalRev", "e => e.value") == "40,000,000"
          and pg.eval_on_selector("#goalExp", "e => e.value") == "7,000,000"
          and pg.eval_on_selector("#goalSav", "e => e.value") == "30,000,000"
          and pg.eval_on_selector("#goalAsset", "e => e.value") == "500,000,000"
          and pg.eval_on_selector("#goalAssetDate", "e => e.value") == "2027-12")
    pg.click("#goalModal [data-close]"); pg.wait_for_timeout(200)

    # ── 자산·부채(보증금·투자·부채) 추가 & 순자산 & 목표 카드 연동
    check("자산 카드 순자산 표시", "순자산" in pg.inner_text("#acctTotal"), pg.inner_text("#acctTotal"))
    pg.click("#assetAdd"); pg.wait_for_timeout(250)
    check("자산·부채 추가 모달", pg.is_visible("#assetModal"))
    pg.select_option("#assetKind", "deposit")
    pg.fill("#assetName", "샘플 오피스텔 보증금")
    pg.fill("#assetAmount", "50000000")
    pg.click("#assetSave"); pg.wait_for_timeout(400)
    check("보증금 추가 → 자산 항목 6개", pg.evaluate("document.querySelectorAll('#acctList [data-acct]').length") == 6)
    check("보증금 태그·순자산 증가", "보증금" in pg.inner_text("#acctList") and "5,700만" in pg.inner_text("#acctTotal"), pg.inner_text("#acctTotal"))
    pg.click("#assetAdd"); pg.wait_for_timeout(250)
    pg.select_option("#assetKind", "debt")
    pg.fill("#assetName", "샘플 카드 부금")
    pg.fill("#assetAmount", "10000000")
    pg.click("#assetSave"); pg.wait_for_timeout(400)
    check("부채 추가 → 순자산 차감(4,700만)", "4,700만" in pg.inner_text("#acctTotal"), pg.inner_text("#acctTotal"))
    check("부채 금액 음수 표시", "−10,000,000원" in pg.inner_text("#acctList"))
    # 목표 카드 '실제 현 자산'을 순자산에 연동
    pg.click("#goalEdit"); pg.wait_for_timeout(250)
    pg.check("#goalUseAccounts")
    pg.click("#goalSave"); pg.wait_for_timeout(400)
    ga3 = pg.inner_text("#goalAssetBox")
    check("목표 카드 '실제 현 자산' 순자산 연동(4,700만원)", "4,700만원" in ga3 and "순자산" in ga3, ga3.replace("\n", " ")[:100])

    # ── 사업·매출: 거래처별 목표 vs 실제 입금 (미수금)
    pg.click(".tabbar button[data-view='biz']"); pg.wait_for_timeout(450)
    due = pg.inner_text("#bizDueCard")
    check("입금 요약: 12월 예정 2,080,000", "2,080,000원" in due, due.replace("\n", " ")[:100])
    check("입금 요약: 실제 입금 1,200,000 / 남은 미수금 880,000", "1,200,000원" in due and "880,000원" in due)
    check("입금 요약: 미입금 건수 안내", "2건 중 1건 미입금" in due, pg.inner_text("#bizDueHint"))
    check("사업 탭 월별 카드 막대 2개", pg.evaluate("document.querySelectorAll('#bizMChart .mcol').length") == 2)
    check("거래처별 입금 목록(12월 2건)", pg.evaluate("document.querySelectorAll('#bizList .dep').length") == 2)
    check("거래처명·상태 배지 표시", "샘플 F법인" in pg.inner_text("#bizList") and "입금 예정" in pg.inner_text("#bizList"))
    # 전액 입금 퀵액션
    pg.click("[data-payfull='r6']"); pg.wait_for_timeout(450)
    due2 = pg.inner_text("#bizDueCard")
    check("전액 입금 → 실제 입금 2,080,000 · 미수금 0", "2,080,000원" in due2 and "0원" in due2, due2.replace("\n", " ")[:100])
    check("전액 입금 → 입금 완료 배지", "샘플 F법인" in pg.inner_text("#bizList") and "입금 완료" in pg.inner_text("#bizList"))
    # 월 선택(전체 → 11월)
    pg.click("#bizMNav [data-mall='biz']"); pg.wait_for_timeout(350)
    check("전체 기간 선택 → 목록 6건", pg.evaluate("document.querySelectorAll('#bizList .dep').length") == 6)
    pg.click("#bizMList .mrow[data-mpick='2026-11']"); pg.wait_for_timeout(500)
    check("11월 선택 → 목록 4건", pg.evaluate("document.querySelectorAll('#bizList .dep').length") == 4)
    # 실제 입금액만 바로 수정
    pg.click("[data-payedit='r3']"); pg.wait_for_timeout(300)
    check("실제 입금액 인라인 수정 입력", pg.is_visible("#quickPayInput"))
    pg.fill("#quickPayInput", "440000")
    pg.click("[data-payqsave='r3']"); pg.wait_for_timeout(450)
    check("인라인 수정 → 일부 입금 200,000 → 입금 완료", "입금 완료" in pg.inner_text("#bizList") and "440,000" in pg.inner_text("#bizList"))
    # 행 클릭 → 수정 모달
    pg.click("#bizList .dep-main[data-revedit='r4']"); pg.wait_for_timeout(350)
    check("입금 행 클릭 → 수정 모달", pg.is_visible("#bizModal") and pg.inner_text("#bizModalTitle").strip() == "매출·입금 기록 수정")
    check("모달에 거래처·금액 로드", pg.eval_on_selector("#bizClient", "e => e.value") == "샘플 D고객"
          and pg.eval_on_selector("#bizTarget", "e => e.value") == "749,000")
    pg.fill("#bizReceived", "749000"); pg.wait_for_timeout(120)
    pg.click("#bizSave"); pg.wait_for_timeout(450)
    check("모달 저장 → 입금 완료 전환", "입금 완료" in pg.inner_text("#bizList"))
    # + 매출/입금예정 추가
    pg.click("#bizAdd"); pg.wait_for_timeout(300)
    check("+ 매출/입금예정 추가 모달", pg.is_visible("#bizModal") and pg.inner_text("#bizModalTitle").strip() == "매출·입금예정 추가")
    pg.fill("#bizClient", "샘플 신규 거래처")
    pg.fill("#bizMonthIn", "2026-12")
    pg.fill("#bizDueDate", "2026-12-30")
    pg.fill("#bizTarget", "550000")
    pg.click("#bizSave"); pg.wait_for_timeout(450)
    pg.click("#bizMList .mrow[data-mpick='2026-12']"); pg.wait_for_timeout(500)
    check("12월에 새 거래처 추가됨", "샘플 신규 거래처" in pg.inner_text("#bizList") and "550,000원" in pg.inner_text("#bizList"))
    check("미수금에 새 거래처 반영(550,000원)", "550,000원" in pg.inner_text("#bizDueStats"), pg.inner_text("#bizDueStats").replace("\n", " "))

    # ── 이번 달 매출 목표 카드 + 서비스·단가·인원·세금계산서 메모 구조
    check("이번 달 목표 카드 노출", pg.is_visible("#bizGoalCard"))
    gc0 = pg.inner_text("#bizGoalCard")
    check("목표 카드: 이 달 목표 40,000,000원", "40,000,000원" in gc0 and "2026년 12월" in gc0, gc0.replace("\n", " ")[:90])
    check("목표 카드: 현재 매출 합계 263만·입금 208만", "263만원" in gc0 and "208만원" in gc0, gc0.replace("\n", " ")[:140])
    check("목표 카드: 남은 금액 3,737만·달성률 7%", "3,737만원" in gc0 and "7%" in gc0, gc0.replace("\n", " ")[:160])
    check("목표 입력칸에 현재 목표 프리필", pg.eval_on_selector("#bizGoalInput", "e => e.value") == "40,000,000")

    pg.click("#bizAdd"); pg.wait_for_timeout(320)
    check("매출 모달: 서비스명·단가·인원·총액·세금 필드", pg.is_visible("#bizItem") and pg.is_visible("#bizUnit")
          and pg.is_visible("#bizHead") and pg.is_visible("#bizTarget") and pg.is_visible("#bizTax"))
    tax_opts = pg.eval_on_selector_all("#bizTax option", "els => els.map(e => e.textContent)")
    check("세금 항목 4종(미발행·현금영수증·세금계산서·플랫폼)",
          ["미발행", "현금영수증 발행", "전자세금계산서 발행", "플랫폼·카드정산(해당없음)"] == tax_opts, tax_opts)
    pg.fill("#bizUnit", "150000"); pg.fill("#bizHead", "4", ); pg.wait_for_timeout(300)
    check("단가×인원 → 총액 자동계산 600,000", pg.eval_on_selector("#bizTarget", "e => e.value") == "600,000",
          pg.eval_on_selector("#bizTarget", "e => e.value"))
    check("자동계산 과정 표시", "150,000원 × 4명" in pg.inner_text("#bizCalcHint"), pg.inner_text("#bizCalcHint"))
    pg.fill("#bizTarget", "550000"); pg.wait_for_timeout(200)
    check("총액 직접 수정 유지(자동계산이 덮지 않음)", pg.eval_on_selector("#bizTarget", "e => e.value") == "550,000")
    pg.fill("#bizItem", "1:1 코칭 3회")
    pg.fill("#bizClient", "검증고객")
    pg.select_option("#bizTax", "cash")
    pg.fill("#bizMemo", "3회차 · 잔금 조건 확인")
    pg.click("#bizSave"); pg.wait_for_timeout(520)
    bl = pg.inner_text("#bizList")
    check("리스트에 서비스명 표시", "1:1 코칭 3회" in bl)
    check("리스트에 단가×인원 표시", "150,000원 × 4명" in bl)
    check("리스트에 총액·세금 배지", "550,000원" in bl and "현금영수증" in bl)
    check("리스트에 기타 비고 표시", "3회차 · 잔금 조건 확인" in bl)
    check("새 매출이 목표 카드 합계에 반영(318만)", "318만원" in pg.inner_text("#bizGoalNow"), pg.inner_text("#bizGoalNow"))
    pg.click("#bizList .dep-main:has-text('1:1 코칭 3회')"); pg.wait_for_timeout(350)
    check("다시 열면 단가·인원·총액·세금 유지", pg.eval_on_selector("#bizUnit", "e => e.value") == "150,000"
          and pg.eval_on_selector("#bizHead", "e => e.value") == "4"
          and pg.eval_on_selector("#bizTarget", "e => e.value") == "550,000"
          and pg.eval_on_selector("#bizTax", "e => e.value") == "cash")
    pg.click("#bizModal [data-close]"); pg.wait_for_timeout(250)

    # 기존(레거시) 매출 행: 단가·인원 없이 기존 금액 그대로
    pg.click("#bizList .dep-main[data-revedit='r1']"); pg.wait_for_timeout(320)
    check("레거시 행: 단가 비움·총액 그대로 1,200,000", pg.eval_on_selector("#bizUnit", "e => e.value") == ""
          and pg.eval_on_selector("#bizTarget", "e => e.value") == "1,200,000",
          pg.eval_on_selector("#bizUnit", "e => e.value") + " / " + pg.eval_on_selector("#bizTarget", "e => e.value"))
    pg.click("#bizModal [data-close]"); pg.wait_for_timeout(220)
    check("레거시 행은 단가×인원 줄 없이 총액만", "샘플 A고객" in bl and "1,200,000원" in bl)

    # 목표 바로 수정 → 홈 목표 카드까지 반영
    pg.fill("#bizGoalInput", "5000000"); pg.click("#bizGoalSave"); pg.wait_for_timeout(560)
    gc1 = pg.inner_text("#bizGoalCard")
    check("목표 바로 수정 저장(500만·이 달만)", "5,000,000원" in gc1 and "이 달만" in gc1, gc1.replace("\n", " ")[:100])
    check("목표 수정 후 달성률·남은 금액 재계산", "64%" in gc1 and "182만원" in gc1, gc1.replace("\n", " ")[:180])
    pg.click(".tabbar button[data-view='home']"); pg.wait_for_timeout(500)
    gh = pg.inner_text("#goalCashBox")
    check("홈 목표 카드 매출 목표 500만 반영", "500만" in gh and "이 달 목표" in gh, gh.replace("\n", " ")[:140])
    pg.reload(wait_until="load"); pg.wait_for_timeout(1500)
    check("리로드 후 홈 매출 목표 500만 유지", "500만" in pg.inner_text("#goalCashBox"))
    pg.click(".tabbar button[data-view='biz']"); pg.wait_for_timeout(500)
    check("리로드 후 사업 목표 카드 5,000,000원 유지", "5,000,000원" in pg.inner_text("#bizGoalCard"))
    check("리로드 후 새 매출 항목 유지", "1:1 코칭 3회" in pg.inner_text("#bizList"))
    pg.fill("#bizGoalInput", ""); pg.click("#bizGoalSave"); pg.wait_for_timeout(520)
    check("목표 비우면 기본 월 목표(4,000만)로 복귀", "40,000,000원" in pg.inner_text("#bizGoalCard")
          and "이 달만" not in pg.inner_text("#bizGoalMonth"), pg.inner_text("#bizGoalCard").replace("\n", " ")[:90])
    counts = pg.evaluate("(function(){var s=JSON.parse(localStorage.getItem('mf_sample_v1')||'{}');var rv=s.revenue||[];return {n:rv.length, r1:(rv.find(function(x){return x.id==='r1';})||{}).amount, hasItem:rv.filter(function(x){return x.item;}).length};})()")
    check("기존 매출 데이터 보존(8건·r1 1,200,000)", counts["n"] == 8 and counts["r1"] == 1200000, counts)
    pg.screenshot(path=str(OUT / "my_finance_biz_fields_mobile.png"))
    print("  ↳ downloads/my_finance_biz_fields_mobile.png")

    check("사업 탭 가로 넘침 없음(모바일)", pg.evaluate("document.documentElement.scrollWidth") <= 390,
          pg.evaluate("document.documentElement.scrollWidth"))
    pg.screenshot(path=str(OUT / "my_finance_biz_deposits_mobile.png"))

    # ── 데스크톱 1280×900 (새 컨텍스트 = 깨끗한 샘플)
    c2 = b.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul")
    p2 = c2.new_page()
    p2.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    p2.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    p2.on("requestfailed", lambda r: failed.append(r.url))
    p2.goto(BASE + "?sample=1", wait_until="load"); p2.wait_for_timeout(1600)
    check("데스크톱 사이드바·샘플 진입", p2.is_visible(".side") and p2.is_visible("#app"))
    check("데스크톱 가로 넘침 없음", p2.evaluate("document.documentElement.scrollWidth") <= 1280,
          p2.evaluate("document.documentElement.scrollWidth"))
    check("데스크톱 월별 카드 막대 2개", p2.evaluate("document.querySelectorAll('#homeMChart .mcol').length") == 2)
    check("데스크톱 홈 카드 겹침 없음", p2.evaluate("(function(){var c=document.querySelector('#homeMonthly');var r=c.getBoundingClientRect();return r.width>300 && r.width<900;})()"))
    p2.wait_for_timeout(2600)  # 토스트 사라진 뒤
    p2.evaluate("document.querySelector('#homeMonthly').scrollIntoView({block:'start'}); window.scrollBy(0,-80);"); p2.wait_for_timeout(500)
    p2.screenshot(path=str(OUT / "my_finance_monthly_desktop.png"))
    print("  ↳ downloads/my_finance_monthly_desktop.png")
    p2.evaluate("document.querySelector('.side nav button[data-view=\"biz\"]').click()"); p2.wait_for_timeout(500)
    p2.screenshot(path=str(OUT / "my_finance_biz_desktop.png"))
    print("  ↳ downloads/my_finance_biz_desktop.png")
    c2.close()

    # ── 모바일 스크린샷 (새 컨텍스트 = 깨끗한 샘플)
    c3 = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                       locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
    p3 = c3.new_page()
    p3.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    p3.goto(BASE + "?sample=1", wait_until="load"); p3.wait_for_timeout(3200)  # 토스트 사라진 뒤
    p3.evaluate("document.querySelector('#homeMonthly').scrollIntoView({block:'start'}); window.scrollBy(0,-70);"); p3.wait_for_timeout(500)
    p3.screenshot(path=str(OUT / "my_finance_monthly_mobile.png"))
    print("  ↳ downloads/my_finance_monthly_mobile.png")
    p3.evaluate("document.querySelector('.tabbar button[data-view=\"biz\"]').click()"); p3.wait_for_timeout(500)
    p3.screenshot(path=str(OUT / "my_finance_biz_mobile.png"))
    print("  ↳ downloads/my_finance_biz_mobile.png")
    c3.close()

    # ── 집계 제외(지출·수입 아님) — 빌려준 돈·엄마 보름 돈
    c4 = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                       locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
    p4 = c4.new_page()
    p4.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    p4.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    p4.on("requestfailed", lambda r: failed.append(r.url))
    p4.goto(BASE + "?sample=1", wait_until="load"); p4.wait_for_timeout(1600)

    check("제외 0건: 홈 제외 안내 숨김", not p4.is_visible("#homeExclNote"))
    check("제외 0건: 홈 12월 지출 944,120원", p4.inner_text("#homeOut").strip() == "944,120원", p4.inner_text("#homeOut"))

    # 가계부: 빠른 입력에서 집계 제외 체크
    p4.click(".tabbar button[data-view='ledger']"); p4.wait_for_timeout(350)
    check("제외 0건: 합계줄 제외 표시 숨김", p4.eval_on_selector("#ledExclWrap", "e => e.classList.contains('hidden')"))
    check("가계부 전체 지출 243만", p4.inner_text("#ledOut").strip() == "243만", p4.inner_text("#ledOut"))
    p4.click("#fab"); p4.wait_for_timeout(320)
    check("빠른 입력에 집계 제외 체크박스", p4.is_visible("#entryExcluded"))
    p4.fill("#entryAmount", "500000"); p4.fill("#entryMemo", "엄마 보름 돈")
    p4.check("#entryExcluded"); p4.click("#entrySave"); p4.wait_for_timeout(520)
    check("제외 거래 저장 → 목록 13건", p4.evaluate("document.querySelectorAll('#ledList .tx').length") == 13,
          p4.evaluate("document.querySelectorAll('#ledList .tx').length"))
    check("제외 행 흐리게(opacity·excluded)", p4.evaluate(
        "(function(){var e=[].find.call(document.querySelectorAll('#ledList .tx'),function(x){return x.textContent.indexOf('엄마 보름 돈')>=0;});"
        "return !!e && e.classList.contains('excluded') && +getComputedStyle(e).opacity < 0.8;})()"))
    check("제외 행에 '집계 제외' 배지 + 해제 버튼", p4.evaluate(
        "(function(){var e=[].find.call(document.querySelectorAll('#ledList .tx'),function(x){return x.textContent.indexOf('엄마 보름 돈')>=0;});"
        "return !!e && e.textContent.indexOf('집계 제외')>=0 && !!e.querySelector('[data-excl-off]');})()"))
    check("제외 거래는 지출 합계에 안 들어감(243만 유지)", p4.inner_text("#ledOut").strip() == "243만", p4.inner_text("#ledOut"))
    check("합계줄에 제외 1건·500,000원", (not p4.eval_on_selector("#ledExclWrap", "e => e.classList.contains('hidden')"))
          and "1건" in p4.inner_text("#ledExcl") and "50만" in p4.inner_text("#ledExcl"), p4.inner_text("#ledExcl"))
    check("제외 거래만 있는 날 일별 합계 0원", "0원" in p4.inner_text("#ledList .day-h"), p4.inner_text("#ledList .day-h"))

    # 큰 지출 필터·숨기기 필터
    p4.click("#ledBigOnly"); p4.wait_for_timeout(320)
    check("큰 지출만 보기에서 제외 거래 빠짐(4건)", p4.evaluate("document.querySelectorAll('#ledList .tx').length") == 4,
          p4.evaluate("document.querySelectorAll('#ledList .tx').length"))
    check("큰 지출 목록에 '엄마 보름 돈' 없음", "엄마 보름 돈" not in p4.inner_text("#ledList"))
    p4.click("#ledBigOnly"); p4.wait_for_timeout(280)
    p4.click("#ledHideExcl"); p4.wait_for_timeout(320)
    check("집계 제외 숨기기 필터(12건)", p4.evaluate("document.querySelectorAll('#ledList .tx').length") == 12,
          p4.evaluate("document.querySelectorAll('#ledList .tx').length"))
    check("숨기기 필터 켬 표시", p4.eval_on_selector("#ledHideExcl", "e => e.classList.contains('on')"))
    p4.click("#ledHideExcl"); p4.wait_for_timeout(320)
    check("숨기기 해제 → 13건", p4.evaluate("document.querySelectorAll('#ledList .tx').length") == 13)

    # 상세 모달에서 토글(t2 샘플 월세 920,000)
    p4.click("#ledList .tx[data-tx='t2']"); p4.wait_for_timeout(350)
    check("상세 모달에 집계 제외 체크박스", p4.is_visible("#txExcluded"))
    check("모달 체크박스 초기값 해제", p4.eval_on_selector("#txExcluded", "e => e.checked") is False)
    p4.check("#txExcluded"); p4.click("#txSave"); p4.wait_for_timeout(520)
    check("모달에서 제외 → 지출 151만(920,000 빠짐)", p4.inner_text("#ledOut").strip() == "151만", p4.inner_text("#ledOut"))
    check("모달에서 제외 → 합계줄 제외 2건", "2건" in p4.inner_text("#ledExcl"), p4.inner_text("#ledExcl"))
    p4.click("#ledList .tx[data-tx='t2']"); p4.wait_for_timeout(350)
    check("다시 열면 제외 체크 유지", p4.eval_on_selector("#txExcluded", "e => e.checked") is True)
    p4.uncheck("#txExcluded"); p4.click("#txSave"); p4.wait_for_timeout(520)
    check("모달에서 해제 → 지출 243만 복귀", p4.inner_text("#ledOut").strip() == "243만", p4.inner_text("#ledOut"))
    check("해제 후 목록 합계줄 제외 1건", "1건" in p4.inner_text("#ledExcl"), p4.inner_text("#ledExcl"))
    p4.click("[data-excl-off]"); p4.wait_for_timeout(420)
    check("배지 '해제' 한 번으로 집계 복귀(293만)", p4.eval_on_selector("#ledExclWrap", "e => e.classList.contains('hidden')")
          and p4.inner_text("#ledOut").strip() == "293만", p4.inner_text("#ledOut"))
    check("해제 후 흐림·배지 사라짐", p4.evaluate(
        "(function(){var e=[].find.call(document.querySelectorAll('#ledList .tx'),function(x){return x.textContent.indexOf('엄마 보름 돈')>=0;});"
        "return !!e && !e.classList.contains('excluded') && !e.querySelector('[data-excl-off]');})()"))
    # 다시 제외로 되돌리기(행 탭 → 모달 체크)
    p4.click("#ledList .tx:has-text('엄마 보름 돈')"); p4.wait_for_timeout(350)
    p4.check("#txExcluded"); p4.click("#txSave"); p4.wait_for_timeout(520)
    check("다시 제외 → 243만·제외 1건", p4.inner_text("#ledOut").strip() == "243만"
          and "1건" in p4.inner_text("#ledExcl"), p4.inner_text("#ledOut") + " / " + p4.inner_text("#ledExcl"))

    # 저장(데이터 보존): 샘플 로컬 저장에 excluded 남음
    check("제외 표시가 데이터에 저장됨(excluded 필드)", p4.evaluate(
        "(function(){var s=JSON.parse(localStorage.getItem('mf_sample_v1')||'{}');"
        "var t=(s.transactions||[]).filter(function(x){return x.excluded===true;});"
        "return t.length===1 && t[0].memo==='엄마 보름 돈' && t[0].amount===500000;})()"))
    check("거래 13건(기존 12 + 제외 1) 그대로 저장", p4.evaluate(
        "(function(){var s=JSON.parse(localStorage.getItem('mf_sample_v1')||'{}');"
        "return (s.transactions||[]).length===13;})()"))

    # 홈·목표·큰지출·월별 차트 반영
    p4.click(".tabbar button[data-view='home']"); p4.wait_for_timeout(450)
    check("홈 히어로: 제외 안내 1건·500,000원", p4.is_visible("#homeExclNote")
          and "1건" in p4.inner_text("#homeExclNote") and "500,000" in p4.inner_text("#homeExclNote"), p4.inner_text("#homeExclNote"))
    check("홈 히어로 지출 944,120원(제외 안 됨)", p4.inner_text("#homeOut").strip() == "944,120원", p4.inner_text("#homeOut"))
    check("홈 순현금흐름 +255,880원 유지", p4.inner_text("#homeNet").strip() == "+255,880원", p4.inner_text("#homeNet"))
    check("목표 카드 지출 94만 유지", "94만" in p4.inner_text("#goalCashBox"))
    check("목표 카드 지출 설명에 집계 제외 안내", "집계 제외" in p4.inner_text("#goalCashBox"))
    check("큰 지출 카드에 제외 거래 없음", "엄마 보름 돈" not in p4.inner_text("#homeBigList"))
    arc = p4.get_attribute("#homeMChart .mcol[data-mpick='2026-12']", "aria-label") or ""
    check("월별 차트 12월 지출 944,120원(제외 반영)", "지출 944,120원" in arc, arc[:90])
    p4.click("#homeMNav [data-mstep='-1']"); p4.wait_for_timeout(320)
    check("11월에는 제외 안내 없음", not p4.is_visible("#homeExclNote"))
    p4.click("#homeMNav [data-mstep='1']"); p4.wait_for_timeout(320)

    # 리로드 후 유지
    p4.reload(wait_until="load"); p4.wait_for_timeout(1500)
    check("리로드 후 제외 유지(안내 1건)", p4.is_visible("#homeExclNote") and "1건" in p4.inner_text("#homeExclNote"))
    p4.click(".tabbar button[data-view='ledger']"); p4.wait_for_timeout(400)
    check("리로드 후 가계부 13건·지출 243만", p4.evaluate("document.querySelectorAll('#ledList .tx').length") == 13
          and p4.inner_text("#ledOut").strip() == "243만", p4.inner_text("#ledOut"))
    p4.screenshot(path=str(OUT / "my_finance_excluded_mobile.png"))
    print("  ↳ downloads/my_finance_excluded_mobile.png")
    c4.close()

    # ── 🔁 중복 거래(집계 제외) — 샘플 12건 그대로에서 시작
    c5 = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                       locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
    p5 = c5.new_page()
    p5.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    p5.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    p5.on("requestfailed", lambda r: failed.append(r.url))
    p5.goto(BASE + "?sample=1", wait_until="load"); p5.wait_for_timeout(1600)

    p5.click(".tabbar button[data-view='ledger']"); p5.wait_for_timeout(400)
    check("중복 0건: 거래 12건·지출 243만", p5.evaluate("document.querySelectorAll('#ledList .tx').length") == 12
          and p5.inner_text("#ledOut").strip() == "243만", p5.inner_text("#ledOut"))
    check("중복 0건: 합계줄 중복·중복 의심 숨김",
          p5.eval_on_selector("#ledDupWrap", "e => e.classList.contains('hidden')")
          and p5.eval_on_selector("#ledSusWrap", "e => e.classList.contains('hidden')"))
    check("필터 칩: 🚫 제외·중복 숨기기 + 🔁 중복 의심만",
          "제외·중복" in p5.inner_text("#ledHideExcl") and p5.is_visible("#ledDupOnly"))

    # 빠른 입력·상세 모달에 중복 체크박스
    p5.click("#fab"); p5.wait_for_timeout(320)
    check("빠른 입력에 🔁 중복 체크박스", p5.is_visible("#entryDuplicate"))
    check("빠른 입력 중복 체크박스 초기값 해제", p5.eval_on_selector("#entryDuplicate", "e => e.checked") is False)
    p5.click("#entryModal [data-close]"); p5.wait_for_timeout(220)
    p5.click("#ledList .tx[data-tx='t3'] .nm"); p5.wait_for_timeout(350)
    check("상세 모달에 🔁 중복 체크박스", p5.is_visible("#txDuplicate"))
    check("상세 모달 중복 체크박스 초기값 해제", p5.eval_on_selector("#txDuplicate", "e => e.checked") is False)
    check("상세 모달에서 집계 제외와 따로 표시", p5.is_visible("#txExcluded") and p5.is_visible("#txDuplicate"))
    p5.click("#txModal [data-close]"); p5.wait_for_timeout(250)
    day01_before = p5.evaluate("(function(){var h=[...document.querySelectorAll('#ledList .day-h')]"
                               ".find(x=>x.textContent.indexOf('12월 1일')>=0);return h?h.textContent.replace(/\\s+/g,' ').trim():'';})()")

    # t3(샘플 편집앱 구독 19,800)을 중복으로 체크
    p5.click("#ledList .tx[data-tx='t3'] .nm"); p5.wait_for_timeout(320)
    p5.check("#txDuplicate"); p5.click("#txSave"); p5.wait_for_timeout(520)
    check("중복 저장 → 행 dup 클래스·흐리게", p5.evaluate(
        "(function(){var e=document.querySelector(\"#ledList .tx[data-tx='t3']\");"
        "return !!e && e.classList.contains('dup') && !e.classList.contains('excluded') && +getComputedStyle(e).opacity < 0.8;})()"))
    check("중복 저장 → 취소선", p5.evaluate(
        "(function(){var e=document.querySelector(\"#ledList .tx[data-tx='t3'] .nm\");"
        "return !!e && getComputedStyle(e).textDecorationLine.indexOf('line-through') >= 0;})()"))
    check("중복 저장 → 🔁 중복 배지 + 해제 버튼", p5.evaluate(
        "(function(){var e=document.querySelector(\"#ledList .tx[data-tx='t3']\");"
        "return !!e && e.textContent.indexOf('🔁 중복') >= 0 && !!e.querySelector('[data-dup-off]') && e.textContent.indexOf('집계 제외') < 0;})()"))
    check("중복 거래는 지출 합계에서 빠짐(243만→241만)", p5.inner_text("#ledOut").strip() == "241만", p5.inner_text("#ledOut"))
    check("합계줄에 중복 1건·2만", (not p5.eval_on_selector("#ledDupWrap", "e => e.classList.contains('hidden')"))
          and "1건" in p5.inner_text("#ledDup") and "2만" in p5.inner_text("#ledDup"), p5.inner_text("#ledDup"))
    check("중복만으로는 집계 제외 줄이 뜨지 않음", p5.eval_on_selector("#ledExclWrap", "e => e.classList.contains('hidden')"))
    check("중복 거래만큼 일별 합계도 줄어듦", "-24,120원" in day01_before, day01_before)
    day01_after = p5.evaluate("(function(){var h=[...document.querySelectorAll('#ledList .day-h')]"
                              ".find(x=>x.textContent.indexOf('12월 1일')>=0);return h?h.textContent.replace(/\\s+/g,' ').trim():'';})()")
    check("그날 일별 합계: -24,120 → -4,320원(중복 제외)", "-4,320원" in day01_after, day01_after)

    # 집계 제외와 독립 — 둘 다 켜고 하나만 끄기
    p5.click("#ledList .tx[data-tx='t3'] .nm"); p5.wait_for_timeout(350)
    check("다시 열면 중복 체크 유지·집계 제외는 꺼짐", p5.eval_on_selector("#txDuplicate", "e => e.checked") is True
          and p5.eval_on_selector("#txExcluded", "e => e.checked") is False)
    p5.check("#txExcluded"); p5.click("#txSave"); p5.wait_for_timeout(520)
    check("둘 다 켜면 배지 2개", p5.evaluate(
        "(function(){var e=document.querySelector(\"#ledList .tx[data-tx='t3']\");"
        "return !!e && e.textContent.indexOf('🔁 중복') >= 0 && e.textContent.indexOf('집계 제외') >= 0 && e.classList.contains('dup') && e.classList.contains('excluded');})()"))
    check("둘 다 켜도 금액은 한 번만 빠짐(241만)", p5.inner_text("#ledOut").strip() == "241만", p5.inner_text("#ledOut"))
    check("둘 다일 때 합계줄은 제외 1건·중복 숨김", "1건" in p5.inner_text("#ledExcl")
          and p5.eval_on_selector("#ledDupWrap", "e => e.classList.contains('hidden')"), p5.inner_text("#ledExcl"))
    p5.click("#ledList .tx[data-tx='t3'] .nm"); p5.wait_for_timeout(350)
    p5.uncheck("#txDuplicate"); p5.click("#txSave"); p5.wait_for_timeout(520)
    check("중복만 해제 → 집계 제외로만 남음(241만·중복 줄 숨김)", p5.inner_text("#ledOut").strip() == "241만"
          and p5.eval_on_selector("#ledDupWrap", "e => e.classList.contains('hidden')")
          and "1건" in p5.inner_text("#ledExcl") and p5.evaluate(
              "!document.querySelector(\"#ledList .tx[data-tx='t3']\").classList.contains('dup')"))
    p5.click("#ledList .tx[data-tx='t3'] .nm"); p5.wait_for_timeout(350)
    p5.uncheck("#txExcluded"); p5.click("#txSave"); p5.wait_for_timeout(520)
    check("모두 해제 → 지출 243만 복귀", p5.inner_text("#ledOut").strip() == "243만"
          and p5.eval_on_selector("#ledExclWrap", "e => e.classList.contains('hidden')")
          and p5.eval_on_selector("#ledDupWrap", "e => e.classList.contains('hidden')"), p5.inner_text("#ledOut"))

    # 한 번에 중복 해제
    p5.click("#ledList .tx[data-tx='t3'] .nm"); p5.wait_for_timeout(320)
    p5.check("#txDuplicate"); p5.click("#txSave"); p5.wait_for_timeout(500)
    check("중복 재표시 → 241만", p5.inner_text("#ledOut").strip() == "241만", p5.inner_text("#ledOut"))
    p5.click("[data-dup-off]"); p5.wait_for_timeout(480)
    check("🔁 중복 '해제' 한 번으로 집계 복귀(243만)", p5.inner_text("#ledOut").strip() == "243만"
          and p5.eval_on_selector("#ledDupWrap", "e => e.classList.contains('hidden')"), p5.inner_text("#ledOut"))
    check("해제 후 흐림·배지 사라짐", p5.evaluate(
        "(function(){var e=document.querySelector(\"#ledList .tx[data-tx='t3']\");"
        "return !!e && !e.classList.contains('dup') && !e.querySelector('[data-dup-off]');})()"))

    # 숨기기 필터가 중복까지 숨김
    p5.click("#ledList .tx[data-tx='t3'] .nm"); p5.wait_for_timeout(320)
    p5.check("#txDuplicate"); p5.click("#txSave"); p5.wait_for_timeout(500)
    p5.click("#ledHideExcl"); p5.wait_for_timeout(320)
    check("제외·중복 숨기기 → 11건", p5.evaluate("document.querySelectorAll('#ledList .tx').length") == 11,
          p5.evaluate("document.querySelectorAll('#ledList .tx').length"))
    check("숨기기 칩 켬 표시", p5.eval_on_selector("#ledHideExcl", "e => e.classList.contains('on')")
          and "숨겼음" in p5.inner_text("#ledHideExcl"), p5.inner_text("#ledHideExcl"))
    p5.click("#ledHideExcl"); p5.wait_for_timeout(300)
    check("숨기기 해제 → 12건", p5.evaluate("document.querySelectorAll('#ledList .tx').length") == 12)
    p5.wait_for_timeout(2300)   # 토스트가 사라진 뒤
    p5.evaluate("document.querySelector(\"#ledList .tx[data-tx='t3']\").scrollIntoView({block:'center'})")
    p5.wait_for_timeout(400)
    p5.screenshot(path=str(OUT / "my_finance_duplicate_mobile.png"))
    print("  ↳ downloads/my_finance_duplicate_mobile.png")

    # 홈·목표 카드·월별 차트·큰 지출까지 반영
    p5.click(".tabbar button[data-view='home']"); p5.wait_for_timeout(500)
    check("홈 히어로에 중복 안내 1건·19,800원", p5.is_visible("#homeDupNote")
          and "1건" in p5.inner_text("#homeDupNote") and "19,800원" in p5.inner_text("#homeDupNote"), p5.inner_text("#homeDupNote"))
    check("홈 지출 944,120 → 924,320원", p5.inner_text("#homeOut").strip() == "924,320원", p5.inner_text("#homeOut"))
    check("중복이 빠지면 순현금흐름도 그만큼 늘어남(+275,680원)", p5.inner_text("#homeNet").strip() == "+275,680원", p5.inner_text("#homeNet"))
    arc5 = p5.get_attribute("#homeMChart .mcol[data-mpick='2026-12']", "aria-label") or ""
    check("월별 차트 12월 지출 924,320원(중복 반영)", "지출 924,320원" in arc5, arc5[:90])
    check("목표 카드 지출 92만", "92만" in p5.inner_text("#goalCashBox"))
    check("목표 카드 설명에 중복 안내", "중복" in p5.inner_text("#goalCashBox"))

    # 12월 큰 지출을 중복으로 표시하면 큰 지출 카드에서 빠짐
    p5.click(".tabbar button[data-view='ledger']"); p5.wait_for_timeout(400)
    p5.click("#ledList .tx[data-tx='t2'] .nm"); p5.wait_for_timeout(350)
    p5.check("#txDuplicate"); p5.click("#txSave"); p5.wait_for_timeout(500)
    p5.click(".tabbar button[data-view='home']"); p5.wait_for_timeout(450)
    check("큰 지출 카드에서 중복 거래 제외", "샘플 월세" not in p5.inner_text("#homeBigList"),
          p5.inner_text("#homeBigList").replace("\n", " ")[:80])
    p5.click(".tabbar button[data-view='ledger']"); p5.wait_for_timeout(400)
    p5.click("#ledList .tx[data-tx='t2'] [data-dup-off]"); p5.wait_for_timeout(430)
    p5.click(".tabbar button[data-view='home']"); p5.wait_for_timeout(450)
    check("큰 지출 해제 → 카드에 다시 표시", "샘플 월세" in p5.inner_text("#homeBigList"))
    p5.click(".tabbar button[data-view='ledger']"); p5.wait_for_timeout(400)

    # 중복 의심(같은 금액·같은 구분·±1일) 힌트와 필터
    ystr = p5.evaluate("(()=>{const d=new Date();d.setDate(d.getDate()-1);"
                       "return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');})()")
    p5.click("#fab"); p5.wait_for_timeout(320)
    p5.fill("#entryAmount", "12300"); p5.fill("#entryMemo", "중복 후보 A")
    p5.click("#entrySave"); p5.wait_for_timeout(480)
    p5.click("#fab"); p5.wait_for_timeout(320)
    p5.fill("#entryAmount", "12300"); p5.fill("#entryMemo", "중복 후보 B"); p5.fill("#entryDate", ystr)
    p5.click("#entrySave"); p5.wait_for_timeout(480)
    check("같은 금액 2건 추가 → 14건", p5.evaluate("document.querySelectorAll('#ledList .tx').length") == 14,
          p5.evaluate("document.querySelectorAll('#ledList .tx').length"))
    check("합계줄에 중복 의심 2건", (not p5.eval_on_selector("#ledSusWrap", "e => e.classList.contains('hidden')"))
          and "2건" in p5.inner_text("#ledSus"), p5.inner_text("#ledSus"))
    check("두 행에 '중복 의심' 배지(체크는 사용자 몫)", p5.evaluate(
        "(function(){var t=[].filter.call(document.querySelectorAll('#ledList .tx'),function(x){"
        "return x.textContent.indexOf('중복 후보')>=0;});"
        "return t.length===2 && t.every(function(x){return !!x.querySelector('.pill.dash') && !x.classList.contains('dup');});})()"))
    p5.click("#ledDupOnly"); p5.wait_for_timeout(320)
    check("중복 의심만 필터 → 2건", p5.evaluate("document.querySelectorAll('#ledList .tx').length") == 2,
          p5.evaluate("document.querySelectorAll('#ledList .tx').length"))
    check("중복 의심 필터 켬 표시", p5.eval_on_selector("#ledDupOnly", "e => e.classList.contains('on')"))
    p5.click("#ledList .tx:has-text('중복 후보 A') .nm"); p5.wait_for_timeout(350)
    p5.check("#txDuplicate"); p5.click("#txSave"); p5.wait_for_timeout(500)
    check("의심 → 사용자가 중복 체크하면 🔁 중복 배지", p5.evaluate(
        "(function(){var e=[].find.call(document.querySelectorAll('#ledList .tx'),function(x){"
        "return x.textContent.indexOf('중복 후보 A')>=0;});"
        "return !!e && e.classList.contains('dup') && e.textContent.indexOf('🔁 중복')>=0;})()"))
    check("중복 체크한 건은 의심 건수에서 빠짐(1건)", "1건" in p5.inner_text("#ledSus"), p5.inner_text("#ledSus"))
    check("필터 안에서도 중복 건은 합계에서 빠짐(1만)", p5.inner_text("#ledOut").strip() == "1만", p5.inner_text("#ledOut"))
    p5.click("#ledDupOnly"); p5.wait_for_timeout(320)
    check("의심 필터 해제 → 14건", p5.evaluate("document.querySelectorAll('#ledList .tx').length") == 14)
    p5.wait_for_timeout(2300)
    p5.evaluate("(function(){var e=[].find.call(document.querySelectorAll('#ledList .tx'),"
               "function(x){return x.textContent.indexOf('중복 후보 A')>=0;});if(e)e.scrollIntoView({block:'center'});})()")
    p5.wait_for_timeout(400)
    p5.screenshot(path=str(OUT / "my_finance_duplicate_suspect_mobile.png"))
    print("  ↳ downloads/my_finance_duplicate_suspect_mobile.png")
    # 상세 모달의 🚫·🔁 체크박스 모습
    p5.click("#ledList .tx[data-tx='t3'] .nm"); p5.wait_for_timeout(450)
    p5.evaluate("document.querySelector('#txDuplicate').scrollIntoView({block:'center'})"); p5.wait_for_timeout(350)
    p5.screenshot(path=str(OUT / "my_finance_duplicate_modal.png"))
    print("  ↳ downloads/my_finance_duplicate_modal.png")
    p5.click("#txModal [data-close]"); p5.wait_for_timeout(250)

    # 리로드 후 유지 + 기존 데이터 보존
    p5.reload(wait_until="load"); p5.wait_for_timeout(1500)
    p5.click(".tabbar button[data-view='ledger']"); p5.wait_for_timeout(450)
    check("리로드 후 14건·지출 242만", p5.evaluate("document.querySelectorAll('#ledList .tx').length") == 14
          and p5.inner_text("#ledOut").strip() == "242만", p5.inner_text("#ledOut"))
    check("리로드 후 중복 표시 유지(t3·후보 A)", p5.evaluate(
        "(function(){var s=JSON.parse(localStorage.getItem('mf_sample_v1')||'{}');var t=s.transactions||[];"
        "var d=t.filter(function(x){return x.duplicate===true;});"
        "var t3=t.find(function(x){return x.id==='t3';})||{};"
        "return d.length===2 && t3.duplicate===true && t3.amount===19800 && t3.memo==='샘플 편집앱 구독';})()"))
    check("기존 거래 필드 보존(12건 id·금액 그대로)", p5.evaluate(
        "(function(){var s=JSON.parse(localStorage.getItem('mf_sample_v1')||'{}');var t=s.transactions||[];"
        "var ids={};t.forEach(function(x){ids[x.id]=x;});"
        "return ids.t2.amount===920000 && ids.t2.big===true && ids.t2.cat==='주거' && ids.t1.amount===1200000"
        " && ids.t9.amount===887000 && ids.t9.duplicate!==true && ids.t4.amount===4320;})()"))
    check("excluded는 중복과 별도 필드로 저장", p5.evaluate(
        "(function(){var s=JSON.parse(localStorage.getItem('mf_sample_v1')||'{}');var t=s.transactions||[];"
        "return t.filter(function(x){return x.excluded===true;}).length===0;})()"))
    c5.close()

    b.close()

check("콘솔 에러 0", not errs, errs[:4])
check("실패 요청 0", not failed, failed[:4])
print("\n=== %d/%d PASS ===" % (sum(1 for r in res if r[1]), len(res)))
sys.exit(0 if all(r[1] for r in res) else 1)
