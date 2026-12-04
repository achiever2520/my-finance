# my finance — 내 돈의 흐름 한눈에

개인 재산관리·가계부 웹앱. **공개 GitHub Pages**에 올라가지만, 저장소에는 실제 금융 데이터가 **한 글자도** 없다.
계좌·잔액·거래·매출은 로그인한 본인의 Supabase 행에만 저장된다.

- **라이브**: https://achiever2520.github.io/my-finance/
- 저장소: `achiever2520/my-finance` (public, `main`·`gh-pages` 같은 내용. **GitHub Pages는 `gh-pages` 루트** 서빙, 2026-12-04 빌드 `built`)
- Supabase 프로젝트: `https://bdppkxapsetbbjjpqmah.supabase.co` (훅팟·메모 인박스와 같은 프로젝트)

## 화면

| 탭 | 내용 |
| --- | --- |
| **홈** | 이번 달(데이터가 있는 달 선택) 수입·지출·순현금흐름 히어로, 월 수익/저축 목표 달성 바, 계좌·카드 현황(미확인 계좌는 잔액 입력 유도), 다가오는 결제 타임라인(D-day) |
| **가계부** | 전체 거래 검색 + 월·구분·계좌·카테고리 필터, 1초 빠른 입력(금액→카테고리→저장), 날짜별 그룹과 일별 합계, 파일 업로드/JSON 내보내기 |
| **사업·매출** | 채널별(래피드·클래스101·B2B 세금계산서·계좌 직접입금) KPI, 증빙 공백·정산 대기 경고, 상태 배지 탭으로 변경 |
| **고정비·구독** | 월 고정비·구독 리스트와 합계 자동 계산, 유지→점검→해지 상태 토글, 해지 필요(쿠팡 와우 12/26)·무료체험 종료(유튜브 12/10) 강조, 카드 청구 |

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

## 검증 결과 (2026-12-04)

| 항목 | 결과 |
| --- | --- |
| 로컬 `verify_local.py` (390×844 / 1280×900) | **31/31 PASS** — 잠금 화면·샘플 모드·4탭·필터·빠른 입력·상태 토글·콘솔 에러 0 |
| 시드/CSV 가져오기 (`verify_import.py`) | **15/15 PASS** — 시드 16계좌·214거래·36매출·12고정비·11구독 반영, CSV 합치기 중복 0 |
| 라이브 `verify_live.py` | **23/23 PASS** — HTTP 200, 배포 HTML·비로그인 DOM 금융 문자열 0건, 샘플 모드 동작, 로그인 실패 한국어 안내, 카카오 OAuth 리다이렉트, 콘솔 에러 0·실패 요청 0 |
| 라이브 HTML = 로컬 HTML | md5 `dddcd6d842608348cb2f418d91af2f30` 일치 |
| 저장소 추적 파일 | 6개(`index.html`·`supabase_setup.sql`·`README.md`·`verify_*.py`·`.gitignore`) — 데이터 파일 0개 |

스크린샷: `downloads/my_finance_login.png`(모바일 잠금), `downloads/my_finance_sample_dashboard.png`(가상 샘플 홈), `downloads/my_finance_desktop.png`(데스크톱).

## 알려진 한계

- 하나은행 11/17 이후, 카카오뱅크(거래내역 엑셀이 비밀번호로 잠김), 카드 상세 명세서, 증권·코인 잔액은 시드에 반영되지 않았다(미확인 상태로 표시).
- 클래스101 10월분 정산금은 금액 미확인 → `정산 대기` 0원으로 기록해 두었다.
- 카카오 로그인은 실제 카카오 계정 로그인까지 마쳐야 세션이 생기므로, 자동 검증은 이메일 세션 없는 범위까지만 확인한다.
