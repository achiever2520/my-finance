#!/usr/bin/env python3
"""my-finance — 기본 월(이번 달) + 동기화 안전장치 검증 (Playwright, 로컬/라이브 공용)

검증 항목
  1) 기본 월 = 오늘 날짜의 월
     · 이번 달에 거래·매출이 0건이어도 홈·사업·매출 탭이 이번 달로 열린다
     · monthOptions()에 이번 달이 항상 포함된다
     · 사업 탭 '전체' 상태에서도 목표 카드는 이번 달 기준
  2) pullState(): 로컬이 사실상 빈 상태면 서버 데이터를 시간 비교 없이 우선
  3) pushState(): 정상 경로에서는 user_metadata를 건드리지 않고 finance_state upsert만,
     테이블이 없을 때(missing)만 메타데이터 폴백

실행:
  LD_LIBRARY_PATH=/workspace/libs/root/usr/lib/x86_64-linux-gnu:/workspace/libs/root/lib/x86_64-linux-gnu \
    python3 verify_sync_month.py            # 로컬 http.server
  ... python3 verify_sync_month.py --live   # https://achiever2520.github.io/my-finance/
"""
import functools, http.server, pathlib, sys, threading, time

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

errs = []
with sync_playwright() as p:
    b = p.chromium.launch()

    # ── 1) 기본 월 = 이번 달 (이번 달 데이터 0건 상황)
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                        locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    pg.goto(BASE + "?sample=1", wait_until="load"); pg.wait_for_timeout(1500)
    cur = pg.evaluate("ym(todayStr())")
    cur_label = pg.evaluate("monthLabel(ym(todayStr()))")
    print(f"  ↳ 오늘 기준 이번 달: {cur} ({cur_label})")

    # 이번 달 거래·매출을 전부 걷어낸 상태로 바꿔 새로 열기 (실제 데이터가 지난 달까지만 있는 상황)
    pg.evaluate("""() => {
      const s = JSON.parse(JSON.stringify(state));
      const cur = ym(todayStr());
      s.transactions = s.transactions.filter(t => ym(t.date) !== cur);
      s.revenue = s.revenue.filter(r => revMonth(r) !== cur);
      localStorage.setItem('mf_sample_v1', JSON.stringify(s));
    }""")
    pg.reload(wait_until="load"); pg.wait_for_timeout(1500)

    tx_months = pg.evaluate("Array.from(new Set(state.transactions.map(t=>ym(t.date)))).sort().reverse()")
    check("준비: 데이터가 있는 달에 이번 달이 없음", cur not in tx_months, tx_months)
    check("monthOptions()에 이번 달 포함", pg.evaluate("monthOptions()")[0] == cur, pg.evaluate("monthOptions()"))
    check("홈 셀렉트 기본값 = 이번 달", pg.eval_on_selector("#homeMonth", "e => e.value") == cur,
          pg.eval_on_selector("#homeMonth", "e => e.value"))
    check("홈 히어로가 이번 달(수입 0원)로 열림", pg.inner_text("#homeIn").strip() == "0원", pg.inner_text("#homeIn"))
    check("홈 월 레이블 이번 달", cur_label in pg.inner_text("#homeMNav"), pg.inner_text("#homeMNav"))
    check("홈 차트에 이번 달 막대 존재", pg.evaluate(f"!!document.querySelector(\"#homeMChart .mcol[data-mpick='{cur}']\")"))
    check("홈 월별 요약에 이번 달 행 존재", pg.evaluate(f"!!document.querySelector(\"#homeMList .mrow[data-mdetail='{cur}']\")"))
    pg.screenshot(path=str(OUT / "my_finance_default_month_home.png"))
    print("  ↳ downloads/my_finance_default_month_home.png")

    # 사업·매출 탭: 이번 달 매출 0건이어도 이번 달로 열림
    pg.click(".tabbar button[data-view='biz']"); pg.wait_for_timeout(450)
    check("사업 탭 기본 월 = 이번 달", pg.evaluate("bizMonth") == cur, pg.evaluate("bizMonth"))
    short_label = f"{int(cur[5:7])}월"
    check("사업 탭 월 레이블 이번 달(짧은 표기)", pg.inner_text("#bizMNav .mlab").strip() == short_label, pg.inner_text("#bizMNav .mlab"))
    check("사업 탭 목록: 이 달 기록 없음 안내", "이 달의 매출·입금 기록이 없어요" in pg.inner_text("#bizList"),
          pg.inner_text("#bizList")[:60].replace("\n", " "))
    check("이번 달 목표 카드 = 이번 달 목표값",
          pg.evaluate(f"bizGoalOf(ym(todayStr())).v") == 40000000 and "이 달만" not in pg.inner_text("#bizGoalMonth"),
          pg.inner_text("#bizGoalMonth"))
    check("이번 달 목표 카드 금액(기본 40,000,000원)", "40,000,000원" in pg.inner_text("#bizGoalCard"),
          pg.inner_text("#bizGoalCard")[:80].replace("\n", " "))
    pg.screenshot(path=str(OUT / "my_finance_default_month_biz.png"))
    print("  ↳ downloads/my_finance_default_month_biz.png")

    # '전체' 상태에서도 목표 카드는 이번 달
    pg.click("#bizMNav [data-mall='biz']"); pg.wait_for_timeout(400)
    check("전체 기간 상태: 목표 카드는 이번 달 기준", pg.evaluate("bizMonth") == "all"
          and "이번 달" in pg.inner_text("#bizGoalMonth"),
          pg.inner_text("#bizGoalMonth"))
    # 목표 저장도 같은 달(이번 달)에 저장되는지
    pg.fill("#bizGoalInput", "12340000"); pg.click("#bizGoalSave"); pg.wait_for_timeout(500)
    check("전체 상태에서 목표 저장 → 이번 달 목표로 저장",
          pg.evaluate(f"(state.goals.monthOverrides||{{}})['{cur}'] && state.goals.monthOverrides['{cur}'].revenue") == 12340000,
          pg.evaluate("JSON.stringify(state.goals.monthOverrides||{})"))
    pg.fill("#bizGoalInput", ""); pg.click("#bizGoalSave"); pg.wait_for_timeout(450)

    # 데이터가 아예 없는 상태에서도 이번 달로 열림
    fresh = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
    fp = fresh.new_page()
    fp.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    fp.goto(BASE + "?sample=1", wait_until="load"); fp.wait_for_timeout(1200)
    fp.evaluate("""() => {
      const s = JSON.parse(JSON.stringify(state));
      s.transactions = []; s.revenue = []; s.accounts = [];
      localStorage.setItem('mf_sample_v1', JSON.stringify(s));
    }""")
    fp.reload(wait_until="load"); fp.wait_for_timeout(1300)
    check("데이터 0건이어도 홈 기본 월 = 이번 달", fp.eval_on_selector("#homeMonth", "e => e.value") == cur,
          fp.eval_on_selector("#homeMonth", "e => e.value"))
    fp.click(".tabbar button[data-view='biz']"); fp.wait_for_timeout(400)
    check("데이터 0건이어도 사업 탭 기본 월 = 이번 달", fp.evaluate("bizMonth") == cur, fp.evaluate("bizMonth"))
    fresh.close()
    ctx.close()

    # ── 2)+3) 동기화 안전장치 (locked 화면에서 함수만 직접 호출)
    c2 = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
    p2 = c2.new_page()
    p2.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    p2.goto(BASE, wait_until="load"); p2.wait_for_timeout(1200)

    stub = """() => {
      window.__meta = []; window.__upsert = []; window.__upsertError = null; window.__remoteRow = null;
      sb = {
        from: (t) => ({
          select: () => ({ eq: () => ({ maybeSingle: async () => ({ data: window.__remoteRow, error: null }) }) }),
          upsert: async (row, opt) => { window.__upsert.push({t, row, opt}); return { error: window.__upsertError }; }
        }),
        auth: {
          updateUser: async (payload) => { window.__meta.push(payload); return { data: null, error: null }; }
        }
      };
      user = { id: 'u-verify', user_metadata: {} };
      mode = 'live';
    }"""
    p2.evaluate(stub)

    remote_row = """{
      accounts: [{id:'a_srv', name:'서버계좌', kind:'bank', balance:1000000}],
      transactions: [{id:'t_srv', date:'2026-11-10', type:'expense', amount:5000, memo:'서버거래'}],
      revenue: [], goals: {}, updated_at: '2026-11-20T00:00:00.000Z'
    }"""
    # (a) 로컬이 비어 있고(updatedAt만 최신) 서버에 데이터가 있음 → 서버 우선
    p2.evaluate(f"""() => {{
      window.__remoteRow = {remote_row};
      tableState = 'ok';
      localStorage.setItem('mf_state_v1', JSON.stringify({{
        v:1, accounts:[], transactions:[], fixedCosts:[], subscriptions:[], revenue:[], goals:{{}},
        meta:{{updatedAt:'2026-12-17T05:00:00.000Z'}}
      }}));
    }}""")
    p2.evaluate("async () => { await pullState(user); }"); p2.wait_for_timeout(300)
    check("빈 로컬 + 서버 데이터 → 서버 데이터 적용(계좌 1건)",
          p2.evaluate("state.accounts.length") == 1 and p2.evaluate("state.accounts[0].name") == "서버계좌",
          p2.evaluate("JSON.stringify(state.accounts)"))
    check("빈 로컬 + 서버 데이터 → 거래 1건 적용", p2.evaluate("state.transactions.length") == 1,
          p2.evaluate("JSON.stringify(state.transactions)"))
    check("적용된 서버 데이터가 로컬에도 저장", p2.evaluate(
        "(JSON.parse(localStorage.getItem('mf_state_v1')||'{}').transactions||[]).length") == 1)

    # (b) 로컬에 실제 데이터가 있고 더 최신이면 로컬 우선(과잉 수정 방지)
    p2.evaluate(f"""() => {{
      window.__remoteRow = {remote_row};
      tableState = 'ok';
      localStorage.setItem('mf_state_v1', JSON.stringify({{
        v:1, accounts:[], transactions:[{{id:'t_loc', date:'2026-12-16', type:'expense', amount:7000, memo:'로컬거래'}}],
        fixedCosts:[], subscriptions:[], revenue:[], goals:{{}}, meta:{{updatedAt:'2026-12-17T09:00:00.000Z'}}
      }}));
    }}""")
    p2.evaluate("async () => { await pullState(user); }"); p2.wait_for_timeout(300)
    check("로컬에 데이터가 있으면 기존 규칙대로 최신 로컬 유지",
          p2.evaluate("state.transactions.length") == 1 and p2.evaluate("state.transactions[0].memo") == "로컬거래",
          p2.evaluate("JSON.stringify(state.transactions)"))

    # (c) 정상 테이블 경로: user_metadata를 건드리지 않고 upsert만
    p2.evaluate("() => { window.__meta = []; window.__upsert = []; window.__upsertError = null; tableState = 'ok'; }")
    p2.evaluate("async () => { await pushState(); }"); p2.wait_for_timeout(400)
    check("정상 경로: finance_state upsert 1회", p2.evaluate("window.__upsert.length") == 1
          and p2.evaluate("window.__upsert[0].t") == "finance_state", p2.evaluate("window.__upsert.length"))
    check("정상 경로: user_metadata(updateUser) 호출 0회", p2.evaluate("window.__meta.length") == 0,
          p2.evaluate("window.__meta.length"))
    check("정상 경로: upsert에 거래·계좌 전체가 실림",
          p2.evaluate("window.__upsert[0].row.transactions.length") == 1
          and p2.evaluate("window.__upsert[0].opt && window.__upsert[0].opt.onConflict") == "user_id")
    check("정상 경로: 테이블 상태 ok 유지", p2.evaluate("tableState") == "ok", p2.evaluate("tableState"))

    # (d) 테이블 없음(missing) 폴백: 메타데이터 저장만
    p2.evaluate("() => { window.__meta = []; window.__upsert = []; tableState = 'missing'; }")
    p2.evaluate("async () => { await pushState(); }"); p2.wait_for_timeout(400)
    check("missing 폴백: updateUser 1회·upsert 0회",
          p2.evaluate("window.__meta.length") == 1 and p2.evaluate("window.__upsert.length") == 0,
          f'{p2.evaluate("window.__meta.length")}/{p2.evaluate("window.__upsert.length")}')
    check("missing 폴백: finance_state 스냅샷 전달",
          p2.evaluate("!!(window.__meta[0] && window.__meta[0].data && window.__meta[0].data.finance_state)"))

    # (e) upsert 오류 → missing 전환 + 그때만 메타데이터로 한 번 저장
    p2.evaluate("() => { window.__meta = []; window.__upsert = []; window.__upsertError = {message:'relation does not exist'}; tableState = 'ok'; }")
    p2.evaluate("async () => { await pushState(); }"); p2.wait_for_timeout(400)
    check("upsert 오류 시 메타데이터 폴백 1회·상태 missing",
          p2.evaluate("window.__meta.length") == 1 and p2.evaluate("tableState") == "missing",
          f'{p2.evaluate("window.__meta.length")}/{p2.evaluate("tableState")}')

    # (f) select 오류 → 조용히 삼키지 않고 상단 배너로 이유를 알린다(폴백 동작은 그대로)
    p2.evaluate("""() => {
      sb = {
        from: () => ({
          select: () => ({ eq: () => ({ maybeSingle: async () => ({ data: null, error: {message:'permission denied for table finance_state'} }) }) }),
          upsert: async () => ({ error: null })
        }),
        auth: { updateUser: async () => ({data:null, error:null}) }
      };
      tableState = 'ok';
      user = { id:'u-err', email:'err@example.com', user_metadata: { finance_state: {
        transactions: [{id:'t_meta', date:'2026-12-01', type:'expense', amount:3300, memo:'메타폴백'}],
        accounts: [], revenue: [], fixedCosts: [], subscriptions: [], goals: {}, updatedAt: '2026-12-16T00:00:00.000Z' } } };
      localStorage.setItem('mf_state_v1', '');
      document.querySelector('#syncErrBanner').classList.add('hidden');
    }""")
    p2.evaluate("async () => { await pullState(user); }"); p2.wait_for_timeout(400)
    check("select 오류 → 상단 배너 표시", p2.evaluate("!document.querySelector('#syncErrBanner').classList.contains('hidden')"))
    check("배너에 '동기화 오류' + 에러 메시지",
          "동기화 오류" in p2.evaluate("document.querySelector('#syncErrBanner').textContent") and
          "permission denied for table finance_state" in p2.evaluate("document.querySelector('#syncErrBanner').textContent"),
          p2.evaluate("document.querySelector('#syncErrBanner').textContent").strip()[:90])
    check("오류 시 tableState는 기존처럼 missing", p2.evaluate("tableState") == "missing", p2.evaluate("tableState"))
    check("오류 후에도 메타데이터 폴백은 동작(거래 1건)",
          p2.evaluate("state.transactions.length") == 1 and p2.evaluate("state.transactions[0].memo") == "메타폴백",
          p2.evaluate("JSON.stringify(state.transactions)"))
    p2.evaluate("document.querySelector('[data-syncerr-close]').click()"); p2.wait_for_timeout(200)
    check("배너 ✕ 닫기", p2.evaluate("document.querySelector('#syncErrBanner').classList.contains('hidden')"))

    # (g) OAuth 복귀 해시(#access_token=…)는 enterLive에서 정리된다
    p2.evaluate("""() => {
      sb = { from: () => ({ select: () => ({ eq: () => ({ maybeSingle: async () => ({data:null, error:null}) }) }), upsert: async () => ({error:null}) }),
             auth: { updateUser: async () => ({data:null,error:null}) } };
      tableState = 'ok';
      localStorage.setItem('mf_state_v1', '');
      location.hash = '#access_token=stub-token&refresh_token=stub-refresh&type=recovery';
    }""")
    p2.wait_for_timeout(200)
    check("준비: 해시에 access_token 존재", "access_token=" in p2.evaluate("location.hash"), p2.evaluate("location.hash")[:60])
    p2.evaluate("async () => { await enterLive({id:'u-hash', email:'hash@example.com', user_metadata:{}}); }"); p2.wait_for_timeout(500)
    check("enterLive 후 access_token 해시 정리", p2.evaluate("location.hash") == "", p2.evaluate("location.href")[:90])
    check("해시 정리 후에도 앱 화면 유지", p2.evaluate("!document.querySelector('#app').classList.contains('hidden')")
          and p2.evaluate("!document.querySelector('#lock').offsetParent && true"))
    p2.evaluate("location.hash = '#keep=1'"); p2.wait_for_timeout(150)
    p2.evaluate("async () => { await enterLive({id:'u-hash2', email:'hash2@example.com', user_metadata:{}}); }"); p2.wait_for_timeout(400)
    check("토큰 없는 해시는 건드리지 않음", p2.evaluate("location.hash") == "#keep=1", p2.evaluate("location.hash"))
    c2.close()

    b.close()

check("콘솔 에러·페이지 에러 0", not errs, errs[:4])
print("\n=== %d/%d PASS ===" % (sum(1 for r in res if r[1]), len(res)))
sys.exit(0 if all(r[1] for r in res) else 1)
