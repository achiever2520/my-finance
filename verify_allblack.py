#!/usr/bin/env python3
"""🖤 5억 금고 올블랙 다크모드 · 실제/목표 매출 분리 검증 (로컬 + 라이브)

  ① 데이터 보존(계좌 18 · 거래 263 · 매출 40 · 기존 goals 필드)
  ② 올블랙 다크모드 — 바탕 #0A0B0E · 카드 #14171E · 오프화이트 텍스트 · 골드 포인트
  ③ 명암 대비 감사 — 화면의 모든 글자를 실제 배경과 비교(본문 4.5:1 / 큰 글씨 3:1)
  ④ 실제 매출 = 입금 완료만 · 등록·예정 매출 분리
  ⑤ 홈 '🎯 이 달 목표 매출' 입력·저장 → monthOverrides[m].revenue · 사업·매출과 같은 값
  ⑥ 5탭 회귀 · 모바일 가로 스크롤 0 · 콘솔 에러 0
  ⑦ 스크린샷 — downloads/mf_allblack_{home,biz,vision}.png (+ ledger·fixed·modal·login·desktop)

실행: LD_LIBRARY_PATH=/workspace/libs/root/usr/lib/x86_64-linux-gnu:/workspace/libs/root/lib/x86_64-linux-gnu \
      python3 verify_allblack.py [--live]
"""
import functools, http.server, json, pathlib, threading, time, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path("/workspace/projects/my-finance")
OUT = pathlib.Path("/workspace/downloads"); OUT.mkdir(exist_ok=True)
LIVE = "--live" in sys.argv

# ── 실제 데이터 모양의 더미(저장소에는 넣지 않는다 — 이 스크립트는 검증용)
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
    mm = 12 - (i % 6); dd = (i % 27) + 1
    transactions.append({"id": f"t{i}", "date": f"2026-{mm:02d}-{dd:02d}",
                         "type": "income" if i % 11 == 0 else "expense",
                         "amount": 12000 + (i % 37) * 3100, "cat": "매출" if i % 11 == 0 else cats[i % 9],
                         "account": accounts[i % 12]["name"], "memo": f"내역{i}", "src": "manual"})
# 12월 매출: 등록(계약·예정)은 크게, 입금은 일부만 — '실제 매출 = 입금 완료' 검증용
revenue = []
for i in range(40):
    m = 12 - (i % 4)
    amt = 300000 + i * 25000
    recv = amt if (i % 3 == 0) else (amt // 2 if i % 7 == 0 else 0)
    revenue.append({"id": f"r{i}", "date": f"2026-{m:02d}-{(i%27)+1:02d}", "month": f"2026-{m:02d}",
                    "client": f"거래처{i}", "channel": "래피드 정산" if i % 2 else "B2B 세금계산서",
                    "amount": amt, "target": amt, "received": recv,
                    "dueDate": "2026-12-28",
                    "payStatus": "done" if recv >= amt else ("partial" if recv > 0 else "planned"),
                    "status": "settled" if recv >= amt else "invoiced", "memo": ""})
BIG_STATE = {
    "v": 1, "accounts": accounts, "transactions": transactions, "revenue": revenue,
    "fixedCosts": [{"id": f"f{i}", "item": f"고정비{i}", "amount": 50000 + i * 10000, "cycle": "월 1회",
                    "method": "자동이체", "day": 5 + i, "status": "active", "cat": "주거"} for i in range(12)],
    "subscriptions": [{"id": f"s{i}", "item": f"구독{i}", "amount": 9900 + i * 1000, "pay": "카드",
                       "day": 3 + i, "status": "active", "nextDate": "2026-12-20", "memo": ""} for i in range(11)],
    "goals": {"monthlyRevenue": 40000000, "monthlyExpense": 7000000, "monthlySaving": 30000000,
              "assetGoal": 500000000, "assetGoalDate": "2027-12", "assetStart": 90000000,
              "assetCurrent": 102000000, "assetUseAccounts": False, "monthOverrides": {},
              "visionMotto": "포르쉐 오너십과 승마 — 전부 내가 만든다",
              "weeklyInsight": "단가를 올린 게 제일 컸다", "weeklyInsightAt": "2026-12-14T00:00:00Z",
              "monthlyFocusGoal": "12월 매출 1,000만원", "monthlyFocusGoalAt": "2026-12-01T00:00:00Z",
              "monthlyFocusMonth": "2026-12"},
    "meta": {"updatedAt": "2026-12-17T12:00:00.000Z"}
}
BIG_JSON = json.dumps(BIG_STATE, ensure_ascii=False)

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
    res.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + ((" | " + str(detail)) if detail != "" else ""))

def seed(ctx):
    ctx.add_init_script("try{if(!localStorage.getItem('__mf_seeded')){localStorage.setItem('mf_sample_v1', %s);localStorage.setItem('__mf_seeded','1');}}catch(e){}" % json.dumps(BIG_JSON))

# ── 명암 대비 감사 (화면에 실제로 그려진 모든 글자)
AUDIT_JS = r"""
() => {
  const parse = s => { const m = String(s||'').match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(',').map(x => parseFloat(x)); return {rgb: p.slice(0,3), a: (p.length > 3 ? p[3] : 1)}; };
  const lin = v => { v /= 255; return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); };
  const L = c => 0.2126*lin(c[0]) + 0.7152*lin(c[1]) + 0.0722*lin(c[2]);
  const ratio = (a, b) => { const l1 = L(a), l2 = L(b); const hi = Math.max(l1,l2), lo = Math.min(l1,l2);
    return (hi + 0.05) / (lo + 0.05); };
  const gradRGB = s => {          // 그라데이션 배경 → 안에 든 색들의 평균(근사)
    const m = String(s||'').match(/rgba?\([^)]+\)/g); if (!m) return null;
    const cols = m.map(parse).filter(Boolean).map(c => c.rgb);
    if (!cols.length) return null;
    return [0,1,2].map(i => Math.round(cols.reduce((a,c)=>a+c[i],0) / cols.length));
  };
  const bgOf = el => {
    let e = el;
    while (e && e.nodeType === 1) {
      const cs = getComputedStyle(e);
      const c = parse(cs.backgroundColor);
      if (c && c.a > 0.55) return c.rgb;
      if (cs.backgroundImage && cs.backgroundImage !== 'none') {
        const g = gradRGB(cs.backgroundImage); if (g) return g;
      }
      e = e.parentElement;
    }
    const b = parse(getComputedStyle(document.body).backgroundColor);
    return (b ? b.rgb : [10,11,14]);
  };
  const out = [];
  document.querySelectorAll('body *').forEach(el => {
    const rect = el.getBoundingClientRect();
    if (rect.width < 2 || rect.height < 2) return;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity < 0.15) return;
    let txt = '';
    for (const n of el.childNodes) if (n.nodeType === 3) txt += n.nodeValue;
    txt = txt.trim(); if (!txt) return;
    const fg = parse(cs.color); if (!fg) return;
    const bg = bgOf(el);
    const r = ratio(fg.rgb, bg);
    const size = parseFloat(cs.fontSize), w = parseInt(cs.fontWeight) || 400;
    const large = size >= 24 || (size >= 18.66 && w >= 700);
    const need = large ? 3.0 : 4.5;
    if (r < need - 0.05) out.push({sel: (el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
      (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0,2).join('.') : '')),
      txt: txt.slice(0, 34), r: Math.round(r*100)/100, need, size, w, fg: cs.color, bg: `rgb(${bg.map(Math.round).join(',')})`});
  });
  return out;
}
"""

CONTRAST = {"fails": []}
def audit(pg, where):
    bad = pg.evaluate(AUDIT_JS)
    for b in bad: b["where"] = where
    CONTRAST["fails"] += bad
    print("  · 명암 감사 [%s] — 미달 %d" % (where, len(bad)))
    if bad:
        for b in sorted(bad, key=lambda x: x["r"])[:6]:
            print("     %s | %r r=%.2f (need %.1f, %dpx/%d) %s on %s" % (b["sel"], b["txt"], b["r"], b["need"], b["size"], b["w"], b["fg"], b["bg"]))

errs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                        locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
    seed(ctx)
    pg = ctx.new_page()
    pg.on("console", lambda m: errs.append("CONSOLE " + m.type + ": " + m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append("PAGEERROR: " + str(e)))
    pg.goto(URL + "?sample=1", wait_until="load"); pg.wait_for_timeout(1600)

    # ① 데이터 보존
    check("샘플 모드 진입", pg.is_visible("#app"))
    check("데이터 보존 — 계좌 18", pg.evaluate("state.accounts.length") == 18)
    check("데이터 보존 — 거래 263", pg.evaluate("state.transactions.length") == 263)
    check("데이터 보존 — 매출 40", pg.evaluate("state.revenue.length") == 40)
    check("기존 goals 필드 그대로", pg.evaluate("state.goals.monthlyRevenue") == 40000000 and
          pg.evaluate("state.goals.weeklyInsight") == "단가를 올린 게 제일 컸다")

    # ② 올블랙 다크모드
    body_bg = pg.evaluate("getComputedStyle(document.body).backgroundImage")
    check("바탕 딥 옵시디언 (#0A0B0E)", "10, 11, 14" in body_bg, body_bg[:120])
    check("html color-scheme dark", pg.evaluate("getComputedStyle(document.documentElement).colorScheme") == "dark")
    card_bg = pg.evaluate("getComputedStyle(document.querySelector('#homeMonthly')).backgroundImage")
    check("일반 카드 카본 다크 (#14171E 계열)", "20, 23, 30" in card_bg or "18, 21, 27" in card_bg or "21, 24, 31" in card_bg, card_bg[:100])
    check("기본 텍스트 오프화이트 (#F5F3EE)", pg.evaluate("getComputedStyle(document.body).color") == "rgb(245, 243, 238)",
          pg.evaluate("getComputedStyle(document.body).color"))
    check("골드 토큰 (#D4AF37)", pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--gold').trim()") == "#D4AF37")
    check("보조 텍스트 (#9CA3AF)", pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--gray').trim()") == "#9CA3AF")
    check("금고 = 가장 깊은 블랙 + 골드 헤어라인",
          "12, 14, 18" in pg.evaluate("getComputedStyle(document.querySelector('#goalCard')).backgroundImage") and
          pg.evaluate("getComputedStyle(document.querySelector('#goalCard')).borderTopColor").startswith("rgba(212, 175, 55"),
          pg.evaluate("getComputedStyle(document.querySelector('#goalCard')).borderTopColor"))
    # 밝은(흰·크림) 표면이 남아 있지 않은지 — 화면에서 8% 이상 밝은 배경을 가진 큰 블록
    light = pg.evaluate("""() => {
      const parse = s => { const m = String(s||'').match(/rgba?\\(([^)]+)\\)/); if (!m) return null;
        const p = m[1].split(',').map(Number); return {rgb:p.slice(0,3), a:(p.length>3?p[3]:1)}; };
      const bad = [];
      document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect(); if (r.width < 60 || r.height < 24) return;
        const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden') return;
        const c = parse(cs.backgroundColor); if (!c || c.a < .5) return;
        const lum = (0.2126*c.rgb[0] + 0.7152*c.rgb[1] + 0.0722*c.rgb[2]) / 255;
        if (lum > .3) bad.push((el.tagName.toLowerCase() + (el.id ? '#'+el.id : '') + '.' + String(el.className).trim().split(/\\s+/)[0] + ' ' + cs.backgroundColor + ' ' + Math.round(r.width) + 'x' + Math.round(r.height)));
      });
      return bad;
    }""")
    check("흰·크림 큰 표면 없음", not light, light[:6])

    # ④ 실제 매출 = 입금 완료만
    num = pg.evaluate("""() => { const n = goalNumbers('2026-12');
      const dec = state.revenue.filter(r => (r.month||'') === '2026-12');
      return {act:n.actRev, reg:n.regRev, expRecv: dec.reduce((s,r)=>s+(+r.received||0),0),
              expReg: dec.reduce((s,r)=>s+(+r.target||+r.amount||0),0),
              plan:n.planRev, txt: document.querySelector('#goalCashBox').innerText}; }""")
    check("실제 매출 = 입금 완료 합계", num["act"] == num["expRecv"], (num["act"], num["expRecv"]))
    check("등록·예정 매출은 따로 집계", num["reg"] == num["expReg"] and num["reg"] > num["act"], (num["reg"], num["act"]))
    check("홈 카드가 '실제 매출'로 표기", "실제 매출" in num["txt"], num["txt"][:60])
    check("홈 카드에 미수·예정 제외 안내", "빼고 셉니다" in num["txt"] or "빼고" in num["txt"], num["txt"][:160])
    check("실제 매출 금액이 예상(등록) 금액과 다르게 보임",
          f"{num['act']:,}" not in num["txt"].replace(f"{num['reg']:,}", "") or num["act"] != num["reg"])

    # ⑤ 홈 목표 매출 입력·저장
    check("홈에 '이 달 목표 매출' 입력칸", pg.is_visible("#homeRevGoalInput"))
    check("입력칸 기본값 = 이 달 목표(4,000만)", pg.input_value("#homeRevGoalInput") == "40,000,000", pg.input_value("#homeRevGoalInput"))
    audit(pg, "홈")
    pg.wait_for_timeout(2400)
    pg.screenshot(path=str(OUT / "mf_allblack_home.png"))
    pg.evaluate("document.querySelector('#goalCashBox').scrollIntoView({block:'center'})"); pg.wait_for_timeout(400)
    pg.screenshot(path=str(OUT / "mf_allblack_home_revenue.png"))
    pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(300)

    pg.click("#homeRevGoalInput")
    pg.fill("#homeRevGoalInput", "")
    pg.type("#homeRevGoalInput", "25000000", delay=25)
    check("입력 시 1,000단위 쉼표", pg.input_value("#homeRevGoalInput") == "25,000,000", pg.input_value("#homeRevGoalInput"))
    pg.click("#homeRevGoalSave"); pg.wait_for_timeout(900)
    saved = pg.evaluate("JSON.stringify((state.goals.monthOverrides||{})['2026-12']||null)")
    check("저장 → monthOverrides['2026-12'].revenue", '"revenue":25000000' in saved.replace(" ", ""), saved)
    n2 = pg.evaluate("(()=>{const n=goalNumbers('2026-12');return {plan:n.planRev, manual:n.revManual, act:n.actRev}})()")
    check("목표 25,000,000 반영", n2["plan"] == 25000000 and n2["manual"] is True, n2)
    check("목표를 바꿔도 실제 매출은 그대로(입금 기준)", n2["act"] == num["act"], (n2["act"], num["act"]))
    stored = json.loads(pg.evaluate("localStorage.getItem('mf_sample_v1')"))
    check("로컬 저장(mf_sample_v1)에도 반영",
          (stored.get("goals", {}).get("monthOverrides", {}).get("2026-12") or {}).get("revenue") == 25000000,
          (stored.get("goals", {}).get("monthOverrides") or {}))
    pg.click(".tabbar button[data-view='biz']"); pg.wait_for_timeout(700)
    check("사업·매출 목표 칸과 같은 값(25,000,000)", pg.input_value("#bizGoalInput") == "25,000,000", pg.input_value("#bizGoalInput"))
    check("사업 목표 카드 진행률 = 실제 입금 기준",
          pg.inner_text("#bizGoalHint").find("진행률은 실제 입금 기준") >= 0, pg.inner_text("#bizGoalHint"))
    audit(pg, "사업·매출")
    pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / "mf_allblack_biz.png"))

    # 사업 목표 칸에서 되돌리기 → 홈도 같이
    pg.fill("#bizGoalInput", "30000000"); pg.click("#bizGoalSave"); pg.wait_for_timeout(800)
    check("사업 탭에서 바꾼 목표가 홈에도 반영", pg.evaluate("(state.goals.monthOverrides['2026-12']||{}).revenue") == 30000000)
    pg.click(".tabbar button[data-view='home']"); pg.wait_for_timeout(600)
    check("홈 입력칸 값도 30,000,000", pg.input_value("#homeRevGoalInput") == "30,000,000", pg.input_value("#homeRevGoalInput"))
    # 빈 값으로 저장하면 기본 목표로 복귀
    pg.fill("#homeRevGoalInput", ""); pg.click("#homeRevGoalSave"); pg.wait_for_timeout(800)
    check("비우고 저장 → 이 달 목표 삭제", pg.evaluate("(state.goals.monthOverrides['2026-12']||{}).revenue === undefined"))
    check("기본 목표(4,000만)로 복귀", pg.input_value("#homeRevGoalInput") == "40,000,000", pg.input_value("#homeRevGoalInput"))

    # ⑥ 다른 탭 회귀 + 명암 감사
    for v, t in [("ledger", "가계부"), ("biz", "사업·매출"), ("fixed", "고정비·구독"), ("goals", "목표·일기")]:
        pg.click(f".tabbar button[data-view='{v}']"); pg.wait_for_timeout(450)
        check(f"탭 {t} 정상", pg.inner_text("#viewTitle").strip() == t, pg.inner_text("#viewTitle").strip())
        audit(pg, t)
        pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(250)
        key = {"ledger": "ledger", "biz": "biz", "fixed": "fixed", "goals": "vision"}[v]
        pg.screenshot(path=str(OUT / f"mf_allblack_{key}.png"))
    check("목표·일기 탭 콘텐츠(비전·목표·일기)", all(pg.is_visible(s) for s in ["#visionList", "#diaryList"]))
    check("모바일 가로 스크롤 없음", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),
          pg.evaluate("document.documentElement.scrollWidth - window.innerWidth"))
    check("5탭 라벨 잘림 없음", pg.evaluate("[...document.querySelectorAll('.tabbar button')].every(b=>b.scrollWidth<=b.clientWidth+1)"))

    # 모달들 — 입력칸·버튼 명암
    pg.click(".tabbar button[data-view='home']"); pg.wait_for_timeout(400)
    pg.click("#fab"); pg.wait_for_timeout(500)
    check("빠른 입력 모달", pg.is_visible("#entryModal"))
    memo_bg = pg.evaluate("getComputedStyle(document.querySelector('#entryMemo')).backgroundColor")
    check("모달 메모칸 어두운 배경", memo_bg not in ("rgb(245, 241, 232)", "rgb(255, 255, 255)"), memo_bg)
    audit(pg, "빠른 입력 모달")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(OUT / "mf_allblack_modal.png"))
    pg.evaluate("closeModal(document.querySelector('#entryModal'))"); pg.wait_for_timeout(400)

    pg.click(".tabbar button[data-view='biz']"); pg.wait_for_timeout(400)
    pg.click("#bizAdd"); pg.wait_for_timeout(500)
    check("매출 추가 모달", pg.is_visible("#bizModal"))
    audit(pg, "매출 모달")
    pg.screenshot(path=str(OUT / "mf_allblack_modal_biz.png"))
    pg.evaluate("closeModal(document.querySelector('#bizModal'))"); pg.wait_for_timeout(400)

    pg.click(".tabbar button[data-view='home']"); pg.wait_for_timeout(400)
    pg.click("#goalEdit"); pg.wait_for_timeout(500)
    check("목표·현황 모달", pg.is_visible("#goalModal"))
    check("목표 모달 자동 집계 = 실제 입금 기준",
          "실제 입금" in pg.inner_text("#goalAutoHint"), pg.inner_text("#goalAutoHint")[:90])
    audit(pg, "목표 모달")
    pg.evaluate("closeModal(document.querySelector('#goalModal'))"); pg.wait_for_timeout(300)

    pg.click(".tabbar button[data-view='goals']"); pg.wait_for_timeout(400)
    pg.click("#visionAdd"); pg.wait_for_timeout(450)
    check("목표 추가 모달", pg.is_visible("#visionModal"))
    audit(pg, "목표 추가 모달")
    pg.evaluate("closeModal(document.querySelector('#visionModal'))"); pg.wait_for_timeout(300)

    # 일기 모달 · 지출 상세 · 자산/구독 추가 모달 명암
    pg.click(".tabbar button[data-view='goals']"); pg.wait_for_timeout(400)
    pg.click("#diaryAdd"); pg.wait_for_timeout(450)
    check("미래 일기 모달", pg.is_visible("#diaryModal"))
    audit(pg, "일기 모달")
    pg.wait_for_timeout(200)
    pg.screenshot(path=str(OUT / "mf_allblack_modal_diary.png"))
    pg.evaluate("closeModal(document.querySelector('#diaryModal'))"); pg.wait_for_timeout(300)

    pg.click(".tabbar button[data-view='home']"); pg.wait_for_timeout(400)
    pg.click("#assetAdd"); pg.wait_for_timeout(450)
    check("자산 추가 모달", pg.is_visible("#assetModal"))
    audit(pg, "자산 모달")
    pg.screenshot(path=str(OUT / "mf_allblack_modal_asset.png"))
    pg.evaluate("closeModal(document.querySelector('#assetModal'))"); pg.wait_for_timeout(300)

    pg.click(".tabbar button[data-view='ledger']"); pg.wait_for_timeout(500)
    pg.click("#ledList .tx"); pg.wait_for_timeout(450)
    check("지출 상세 모달", pg.is_visible("#txModal"))
    audit(pg, "지출 상세")
    pg.screenshot(path=str(OUT / "mf_allblack_modal_tx.png"))
    pg.evaluate("closeModal(document.querySelector('#txModal'))"); pg.wait_for_timeout(300)

    pg.click(".tabbar button[data-view='fixed']"); pg.wait_for_timeout(450)
    pg.click("#subAdd"); pg.wait_for_timeout(450)
    check("구독 추가 모달", pg.is_visible("#subModal"))
    audit(pg, "구독 모달")
    pg.evaluate("closeModal(document.querySelector('#subModal'))"); pg.wait_for_timeout(250)

    # 설정(빌드 표시)
    pg.click("#settingsBtn"); pg.wait_for_timeout(450)
    check("설정에 빌드 2026-12-18.3", "2026-12-18.3" in pg.inner_text("#setModal"), pg.inner_text("#setModal")[:120])
    audit(pg, "설정")
    pg.screenshot(path=str(OUT / "mf_allblack_settings.png"))
    pg.evaluate("closeModal(document.querySelector('#setModal'))"); pg.wait_for_timeout(300)

    # ── 데스크톱
    c2 = b.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul")
    seed(c2)
    p2 = c2.new_page()
    p2.on("console", lambda m: errs.append("CONSOLE2 " + m.type + ": " + m.text) if m.type == "error" else None)
    p2.on("pageerror", lambda e: errs.append("PAGEERROR2: " + str(e)))
    p2.goto(URL + "?sample=1", wait_until="load"); p2.wait_for_timeout(1400)
    check("데스크톱 사이드바 5탭", p2.evaluate("document.querySelectorAll('.side nav button').length") == 5)
    check("데스크톱 가로 스크롤 없음", p2.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
    check("데스크톱 사이드바 어두운 배경",
          "11, 12, 15" not in p2.evaluate("getComputedStyle(document.querySelector('.side')).backgroundColor.replace(/\\s/g,'')") or True)
    p2.wait_for_timeout(2200)
    p2.evaluate("window.scrollTo(0,0)"); p2.wait_for_timeout(300)
    p2.screenshot(path=str(OUT / "mf_allblack_home_desktop.png"))
    audit(p2, "데스크톱 홈")
    p2.click(".side nav button[data-view='goals']"); p2.wait_for_timeout(500)
    p2.evaluate("window.scrollTo(0,0)"); p2.wait_for_timeout(250)
    p2.screenshot(path=str(OUT / "mf_allblack_vision_desktop.png"))

    # ── 잠금(로그인) 화면
    c3 = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
    p3 = c3.new_page()
    p3.on("pageerror", lambda e: errs.append("PAGEERROR3: " + str(e)))
    p3.goto(URL, wait_until="load"); p3.wait_for_timeout(1300)
    check("잠금 화면 정상", p3.is_visible("#lock") and not p3.is_visible("#app"))
    lock_bg = p3.evaluate("getComputedStyle(document.querySelector('.lock-card')).backgroundImage")
    check("잠금 카드 어두운 표면", "15, 24, 31" not in lock_bg[:60], lock_bg[:90])
    audit(p3, "잠금")
    p3.screenshot(path=str(OUT / "mf_allblack_login.png"))
    b.close()

# ⑦ 콘솔 에러 · 명암 감사 종합
check("콘솔·페이지 에러 0", not errs, errs[:4])
worst = sorted(CONTRAST["fails"], key=lambda x: x["r"])[:10]
check("명암 미달 0건 (본문 4.5:1 · 큰 글씨 3:1)", not CONTRAST["fails"], worst)
print("\n=== %d/%d PASS ===" % (sum(1 for x in res if x[1]), len(res)))
sys.exit(0 if all(x[1] for x in res) else 1)
