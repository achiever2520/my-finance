# my finance — 내 돈의 흐름 한눈에

개인 재산관리·가계부 웹앱. **공개 GitHub Pages**에 올라가지만, 저장소에는 실제 금융 데이터가 **한 글자도** 없다.
계좌·잔액·거래·매출은 로그인한 본인의 Supabase 행에만 저장된다.

- **라이브**: https://achiever2520.github.io/my-finance/
- 저장소: `achiever2520/my-finance` (public, `main`·`gh-pages` 같은 내용. **GitHub Pages는 `gh-pages` 루트** 서빙, 2026-12-04 빌드 `built`)
- Supabase 프로젝트: `https://bdppkxapsetbbjjpqmah.supabase.co` (훅팟·메모 인박스와 같은 프로젝트)

## 화면

| 탭 | 내용 |
| --- | --- |
| **홈** | 이번 달(데이터가 있는 달 선택) 수입·지출·순현금흐름 히어로, **🎯 5억 목표·현금흐름 카드**(자산 목표/실제·남은 금액·개월, 목표 매출·지출·저축 vs 실제), **월별 수입·지출 비교 차트**(격월 이동 `‹ 2026.12 ›` + 수입·지출·순현금흐름 3막대 + 월별 요약 리스트→탭 시 해당 월 가계부 상세), **큰 지출·예정 지출** 카드, **자산·부채**(계좌·보증금·투자자산·카드값·부채 → 순자산 자동 계산, `+ 추가`·탭해서 금액 수정), 다가오는 결제(D-day) |
| **가계부** | **월별 수입·지출 카드**(월 이동 `전체 ‹ 2026.12 ›`, 막대 차트, 월별 요약 행 탭→그 달 거래만), 거래 검색 + 월·구분·계좌·카테고리 필터 + **⭐ 큰 지출만 보기**, 거래 행 탭→**지출 상세 모달**(금액·날짜·카테고리·계좌·짧은 메모·**상세 메모장**·**큰 지출 표시**·**지출 완료/지출 예정**), 날짜별 그룹·일별 합계(예정 지출은 합계에서 분리 표시), 1초 빠른 입력, 파일 업로드/JSON 내보내기 |
| **사업·매출** | **입금 예정·미수금 카드**(월 선택 `전체 ‹ 2026.12 ›`, 목표(예정) 매출·실제 입금·남은 미수금 자동 합계), 채널별 KPI, 경고 배너, **월별 매출·현금흐름 차트**, **거래처별 입금 현황**(목표 vs 실제, 상태 배지, 빠른 `✓ 전액 입금`·`실제 입금액 수정`, 행 탭→수정 모달), `+ 매출/입금예정 추가`(거래처·귀속 월·목표 금액·실제 입금액·입금 예정일·상태·채널·메모) |
| **고정비·구독** | 월 고정비·구독 리스트와 합계 자동 계산, 유지→점검→해지 상태 토글, 해지 필요·무료체험 종료 강조, 카드 청구 |

### 2026-12-17 추가 기능

- **월별 수입·지출 확인**: 홈·가계부·사업·매출 탭에 월별 3막대(수입·지출·순현금흐름) 비교 차트와 월별 요약 리스트. 월 이동(‹ ›)·전체 월 토글, 막대·행 탭으로 월 선택, 홈 요약 행은 해당 월 가계부 상세로 이동.
- **5억 목표·현금흐름 대시보드**: 자산 목표·목표 시점·시작 자산·실제 현 자산(수동 또는 자산·부채 순자산 자동 연동), 목표 월 매출/지출/저축, 실제 월 수치(자동 집계 또는 월별 수동 보정). `✏️ 목표·현황 수정` 모달에서 모두 수정, `5억 플랜 템플릿 채우기` 버튼 제공. **기존 `goals` 객체에 키를 추가하는 방식**이라 기존 저장 값(monthlyRevenue·monthlySaving)은 그대로 유지된다.
- **자산·부채 확장**: 계좌·증권·코인·투자자산·보증금(자산)과 카드값·부채를 모두 `accounts` 배열에 저장, 순자산 = 자산 − 부채·카드값 자동 계산.
- **거래처별 목표 vs 실제 입금**: 기존 `revenue` 레코드에 `client·month·target·received·dueDate·payStatus` 선택 필드를 더해 사용. 기존 레코드(`amount·status`)는 `target←amount`, `received←(status==='settled'?amount:0)`로 자동 환산해 그대로 읽고 표시한다.
- **큰 지출·예정 지출 메모**: 기존 `transactions` 레코드에 `detail`(상세 메모)·`big`(주요 지출 표시)·`status`('planned' 지출 예정) 선택 필드를 더해 사용. 10만 원 이상 또는 `big` 표시된 지출이 '큰 지출'. 기존 214건은 필드가 없어도 그대로 동작한다.
- **스키마 변경 없음**: `finance_state` 테이블·RLS·`user_metadata` 폴백·로컬 저장 키(`mf_state_v1`·`mf_sample_v1`·`mf_mode_v1`)·로그인/로그아웃 흐름은 그대로(모두 기존 jsonb 배열·객체 안의 하위 호환 필드).

- 모바일: 하단 4탭 + 플로팅 `＋ 기록`. 데스크톱(≥1000px): 좌측 사이드바 + 2단 카드.
- Pretendard static 웹폰트, 화이트 카드 + 토스 블루 `#3182F6`.
- 비로그인: 잠금 화면(이메일 로그인/회원가입 + 카카오)과 **가상 샘플 모드**(더미 숫자, 저장 안 됨).

## 보안 모델

1. **정적 페이지에는 데이터가 없다.** 이 저장소의 HTML/JS/CSS/JSON에는 계좌번호·잔액·거래내역·사업자번호가 0건.
   검증 스크립트가 실제 금융 문자열 40여 종을 훑어 0건임을 확인한다(`verify_live.py`, 목록은 저장소 밖 `downloads/my_finance_forbidden.txt`에서 읽는다).
2. **앱은 잠금 화면에서 시작**한다. 세션(로그인)이 없으면 어떤 금액도 렌더링하지 않는다.
3. **저장은 Supabase Auth 사용자 행에만.**
   - 기본: `public.finance_state` (1인 1행) + **RLS**(`auth.uid() = user_id`, select/insert/update/delete 전체 정책, anon 권한 회수).
   - 테이블이 아직 없을 때의 대체 경로: `auth.users.user_metadata.finance_state` (로그인 토큰 없이는 읽을 수 없음).
     설정 화면의 **저장 위치**에 지금 어느 경로인지 표시된다.
   - 테이블을 만들려면 SQL Editor에서 `supabase_setup.sql`을 한 번 실행하면 된다. 실행 즉시 앱이 테이블 경로로 전환된다.
4. 로그인: 이메일+비밀번호(가입 즉시 로그인, `mailer_autoconfirm: true`) / 카카오 OAuth(`signInWithOAuth({provider:'kakao'})`).
   앱을 처음 보는 사람은 본인 계정을 새로 만들고, 남의 행에는 접근할 수 없다.

## 데이터 파일(로컬 전용)

- 시드: `downloads/my_finance_seed_20261204.json` — **Git 저장소 밖**.
  전체 계좌·자산 스캔(2026-12-03)의 계좌 16개(카드 5장 포함), 하나은행 거래 214건(2026-08-17~11-16),
  매출 36건, 고정비 12개, 구독 11개, 목표(월 수익 3,000만/저축 2,500만).
- 계좌번호는 **뒷자리만** 남겨 마스킹했다.
- 가져오기: 로그인 → ⚙️ → 파일을 끌어다 놓거나 선택 → 미리보기에서 **합치기/덮어쓰기** 선택.
  - `.json`(이 앱의 시드/내보내기 형식)과 은행 `.csv`(거래일시·구분·적요·출금·입금·잔액)를 브라우저에서 바로 파싱한다.
  - CSV 거래는 적요 키워드로 카테고리를 자동 추정하고, 같은 날짜·금액·메모 중복은 건수 기준으로 걸러 낸다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `index.html` | 앱 전체(HTML·CSS·JS 인라인). CDN은 Pretendard와 `@supabase/supabase-js@2` 뿐 |
| `supabase_setup.sql` | 테이블 + RLS 정책 + 트리거(스키마만, 데이터 없음) |
| `verify_local.py` | 로컬 검증(잠금 화면·샘플 모드·탭·필터·입력·토글·모바일/데스크톱, 31개) |
| `verify_live.py` | 라이브 검증(HTTP 200·데이터 0건·샘플 동작·로그인 응답·카카오 리다이렉트·콘솔 에러·스크린샷) |
| `verify_monthly.py` | 월별·목표·자산·입금·큰지출 기능 검증(74개, 모바일 390×844·데스크톱 1280×900, `--live`로 라이브 대상) |
| `README.md` | 이 문서 |

## 배포

```bash
cd projects/my-finance
git init && git add -A && git commit -m "my finance v1"
gh repo create achiever2520/my-finance --public --source=. --remote=origin --push
git push origin main:gh-pages
gh api -X POST repos/achiever2520/my-finance/pages -f 'source[branch]=main' -f 'source[path]=/'
```

Supabase 대시보드 → Authentication → URL Configuration → Redirect URLs에
`https://achiever2520.github.io/my-finance/` 가 있어야 카카오 로그인 후 이 페이지로 돌아온다.

## 검증 결과

**2026-12-04 (v1)**

| 항목 | 결과 |
| --- | --- |
| 로컬 `verify_local.py` (390×844 / 1280×900) | **31/31 PASS** — 잠금 화면·샘플 모드·4탭·필터·빠른 입력·상태 토글·콘솔 에러 0 |
| 시드/CSV 가져오기 (`verify_import.py`) | **15/15 PASS** — 시드 16계좌·214거래·36매출·12고정비·11구독 반영, CSV 합치기 중복 0 |
| 라이브 `verify_live.py` | **23/23 PASS** — HTTP 200, 배포 HTML·비로그인 DOM 금융 문자열 0건, 샘플 모드 동작, 로그인 실패 한국어 안내, 카카오 OAuth 리다이렉트, 콘솔 에러 0·실패 요청 0 |

**2026-12-17 (월별·목표·입금·큰지출)**

| 항목 | 결과 |
| --- | --- |
| 로컬 `verify_local.py` | **31/31 PASS** (위 v1 검증 그대로 통과) |
| 로컬 `verify_monthly.py` | **74/74 PASS** — 월 이동·차트·요약 행→가계부 이동, 목표·현황 수정 저장/리로드 유지, 템플릿 채우기, 보증금·부채 추가→순자산→목표 카드 연동, 입금 전액 처리·인라인 입금액 수정·추가/수정 모달, 지출 상세 메모·지출 예정 분리 집계, 큰 지출 필터, 모바일/데스크톱 넘침 없음, 콘솔 에러 0 |
| 시드 호환성(로컬 임시 점검) | 시드 JSON 덮어쓰기 후 거래 214건·매출 36건·계좌 16개 유지, 4개월(8~11월) 차트, 큰 지출 47건 필터 일치, 기존 `goals` 값 보존 |
| 라이브 `verify_live.py` | **23/23 PASS** — HTTP 200, 금융 문자열 0건, 샘플 동작, 로그인 응답, 카카오 OAuth 이동, 콘솔 에러 0·실패 요청 0 |
| 라이브 `verify_monthly.py --live` | **74/74 PASS** — 배포된 라이브 URL에서 월별·목표·자산·입금·큰지출 전체 흐름 확인, 콘솔 에러 0 |
| 라이브 HTML = 로컬 HTML | md5 `b6faf9719fe1a311ea95c1dcc1279ca7` 일치 (기능 커밋 `91ec4ec`, main·gh-pages 동일) |
| 저장소 추적 파일 | `index.html`·`supabase_setup.sql`·`README.md`·`verify_*.py`·`.gitignore` — 데이터 파일 0개 |

스크린샷: `downloads/my_finance_login.png`(모바일 잠금), `downloads/my_finance_sample_dashboard.png`(가상 샘플 홈), `downloads/my_finance_desktop.png`(데스크톱),
`downloads/my_finance_monthly_mobile.png`(모바일 월별 비교), `downloads/my_finance_monthly_desktop.png`(데스크톱 월별 비교),
`downloads/my_finance_biz_mobile.png`·`downloads/my_finance_biz_desktop.png`(입금 예정·미수금), `downloads/my_finance_ledger_detail_mobile.png`(지출 상세·큰 지출).

## 알려진 한계

- 하나은행 11/17 이후, 카카오뱅크(거래내역 엑셀이 비밀번호로 잠김), 카드 상세 명세서, 증권·코인 잔액은 시드에 반영되지 않았다(미확인 상태로 표시).
- 클래스101 10월분 정산금은 금액 미확인 → `정산 대기` 0원으로 기록해 두었다.
- 카카오 로그인은 실제 카카오 계정 로그인까지 마쳐야 세션이 생기므로, 자동 검증은 이메일 세션 없는 범위까지만 확인한다.
