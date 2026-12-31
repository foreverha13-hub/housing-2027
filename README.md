# 2027 전세대출·청약·DSR 진단 — 무료 웹앱

2027년 1월 1일부터 바뀌는 전세대출 규제(비거주 1주택자 3요건·보증비율 70/80%), 주택도시기금 순자산 기준(5.39억·3.74억), DSR 소득산정 20·30% 룰, 청약 가점 84점·부양가족 실거주 기준을 설치 없이 브라우저에서 무료로 진단하는 정적 웹앱입니다. 외부 API·CDN·폰트 요청 0건, 입력값은 서버로 전송되지 않고 `localStorage`(`housing2027_v1`)에만 저장됩니다.

- 공개 주소: `https://foreverha13-hub.github.io/housing-2027/` (2026-12-27 배포, HTTP 200)
- 저장소: `foreverha13-hub/housing-2027` (Public) · GitHub Pages `main / (root)` · `.nojekyll` 포함
- 기준일: **2026-12-27** · 만든 사람: 정윤수
- 정책 출처·확정 상태: [`POLICY_SOURCES.md`](POLICY_SOURCES.md)

## 파일 구성

| 파일 | 내용 |
| --- | --- |
| `index.html` | 4탭 마크업 · SEO 메타(OG·Twitter·canonical) · JSON-LD(WebApplication + FAQPage 10문) · 변경표(배지 4단계) · FAQ · 가이드 링크 · 9호 키트 카드 · 무료 웹앱 크로스링크 6종 · 면책 |
| `styles.css` | 딥 네이비 + 슬레이트 + 에메랄드/골드, 모바일 우선(390px) 반응형 |
| `app.js` | 계산 엔진 `window.Housing`(순수 함수) + 탭·폼·부양가족 행·FAQ·저장 |
| `guides/2027-jeonse-loan-changes.html` | 정적 가이드 1 — 전세대출 규제 3요건·예외 5·경과조치·보증비율 70/80%·순자산 5.39억/3.74억 |
| `guides/2027-dsr-cheongyak-guide.html` | 정적 가이드 2 — DSR 20·30% 룰·스트레스 DSR·청약 가점 84점·부양가족 실거주·청약저축 소득공제·청년주택드림 |
| `guides/guide.css` | 가이드 글 전용 스타일 |
| `robots.txt` · `sitemap.xml` · `.nojekyll` · `google275d23a89fcadc84.html` | SEO·GitHub Pages·Google Search Console 소유 확인 |
| `tests/verify_housing.py` | Python 독립 검산 121케이스 → `tests/verify_housing_result.json` |
| `tests/e2e_verify.py` | Playwright Chromium E2E(모바일 390×844 · 데스크톱 1280×800) → `tests/e2e_verify_result.json` |
| `tests/live_verify.py` | 라이브 배포 검증(HTTP 200·GSC·래피드 링크·모바일/데스크톱) → `live_mobile.png` · `live_mobile_kit.png` |
| `preview/` | `mobile_jeonse.png` · `mobile_dsr.png` · `mobile_cheongyak.png` · `desktop_home.png` |

## 4탭 구성

1. **전세대출 규제 진단** — 주택 보유(무주택/1주택/다주택)·주택 종류·지역·임대 상태·실거주 이력·예외 사유·12-31 경과조치·대출금 입력 → 3요건 해당 여부, 제한/예외/경과조치/보증비율 축소/제한 없음 판정, 보증비율 2026→2027, 보증기관 책임액 변화(대출 3억 기준 2.4억→2.1억 / 2.7억→2.4억), 필요 서류·은행 확인 체크리스트.
2. **기금대출·DSR 계산기** — ① 순자산(부동산·임차보증금·분양권·자동차·요구불예금·금융자산·기타 − 금융기관·공공기관 대출·상가보증금, 마이너스통장·사적 차입 주의 표시) → 2026(구입 5.11억·전월세 3.45억) vs 2027(5.39억·3.74억) 통과 여부. ② DSR 소득산정 20·30% 룰(감소·20% 이하 → 최근 1년, 20% 초과 → 2년 평균, 30% 초과 → 3년 평균, 금감원 12·11 사전예고안 값 2·3년 평균 중 작은 값 함께 표시)과 스트레스 DSR(수도권·규제 3.0%p, 지방 0.75%p) 반영 원리금균등 한도·월 상환액·실제 DSR.
3. **청약 가점·부양가족 점검** — 무주택 기간(30세 미만 미혼 0점)·청약통장 가입기간·배우자 통장(50%, 최대 3점, 17점 상한) → 84점 가점. 가족 행 추가(미혼 자녀 30세 미만/이상, 직계존속)로 등재·같이 거주·3년 이상·해외 90일 초과·국내 체류·주택 소유 필터. 청약저축 소득공제(연 300만 40%, 최대 120만) 절세 계산, 옛 청약통장 전환 D-day(2027-09-30, 2026-12-27 기준 D-277), 청년주택드림 청약통장 가입·전환 가능 여부.
4. **변경사항·FAQ + 자료실** — 시행일별 변경표 9항목(확정 7 · 예정·고시 전 2), FAQ 10문, 가이드 2편 링크, 9호 키트 카드(`#kit9-card`, **24,000원 · 판매 중 · 래피드 `R5A-t` + 크몽 `#1001218` 병행 링크**), 무료 웹앱 6종 크로스링크, 면책.

## 검증 결과 (2026-12-27)

- `tests/verify_housing.py` — **121케이스 PASS** (전세대출 42 · 순자산 10 · DSR 15 · 청약 가점 34 · 소득공제 9 · 청년주택드림 7 · D-day 4). 핵심 고정값: 1주택 수도권 3억 대출 2.4억→2.1억(−3,000만), 전세대출 3요건 24조합 전수, 순자산 경계 53,900/37,400만 원(같은 금액 충족·1만 원 초과 초과), DSR 예시(4,000·4,500·6,500만 → 인정 5,000만, 3억 2,567만→2억 5,051만, −7,516만), 정확히 20%·30% 경계, 가점 84점 만점, 부양가족 필터.
- `tests/e2e_verify.py` — **121/121 통과** (키트 카드 래피드·크몽 병행 링크·GSC 소유확인 메타·파일 검사 포함).
  - JS 엔진이 Python 기준 121케이스와 100% 일치 (jeonse 42/42 · net 10/10 · dsr 15/15 · cheongyak 34/34 · tax 9/9 · youth 7/7 · days 4/4).
  - 모바일 390×844: 4탭 전환, 전세대출 입력 조합(무주택/1주택/다주택, 그 외 지역, 실거주 이력, 직계존비속 임대, 비아파트, 예외, 경과조치), 순자산 구입/전월세·마이너스통장 주의, DSR 20·30% 경계·지방 0.75%p·예고안 안내, 가점 84점·부양가족 필터 8종, 소득공제, 청년주택드림, localStorage 새로고침 유지, 변경표 배지·FAQ 아코디언·가이드 2편·키트 카드·크로스링크 6종·면책.
  - 데스크톱 1280×800 · 콘솔 오류 0 · pageerror 0 · 외부 네트워크 요청 0 · 가로 넘침 0 · 과장·보장 금지 문구 0.
  - SEO: title·description·canonical·OG·Twitter·robots·JSON-LD(@graph WebApplication + FAQPage 10문)·robots.txt·sitemap.xml(3 URL)·.nojekyll·가이드 2편 Article/FAQPage 확인.
- 스크린샷: `preview/mobile_jeonse.png` · `mobile_dsr.png` · `mobile_cheongyak.png` · `desktop_home.png` (직접 열어 확인).

### 실행 명령

```bash
python3 tests/verify_housing.py
LD_LIBRARY_PATH=/workspace/.syslibs/usr/lib/x86_64-linux-gnu:/workspace/.syslibs/lib/x86_64-linux-gnu \
PYTHONPATH=/workspace/.pylib python3 tests/e2e_verify.py
```

## 수익화 자리

- `#kit9-card` — **9호 디지털 상품** 「2027 전세대출 청약 DSR 실전 엑셀 키트」(24,000원). 래피드 **`https://www.latpeed.com/products/R5A-t`** 로 연결(2026-12-27 공개 판매) + 크몽 병행 버튼 **`https://kmong.com/gig/1001218`**(24,000원 · 2026-12-31 승인, "같은 키트 크몽에서도 받기").
- `#excel-custom` — **크몽 맞춤 제작 1호** 「엑셀·구글시트 자동화 대시보드 수식 매크로 제작」(`https://kmong.com/gig/984032`, 첫 주문 29,000원~ · 2026-12-29 승인). 9호 키트 카드 아래 공통 추천 1줄.
- `<!-- ADSENSE-SLOT -->` · `<!-- COUPANG-SLOT (AF6274004) -->` 주석 자리만 있음 — 가짜 링크·가짜 광고 없음. 쿠팡 링크는 추후 브라우저 작업에서 대가성 문구와 함께 추가.
- 무료 웹앱 6종 크로스링크: `salary-tax-calc`, `baby-benefit-2027`, `business-plan-psst`, `seasonal-table`, `fortune-2027`, `pokemon-card-price-Public-`.
- 면책 문구(`#disclaimer`) 항상 표시: 참고용 시뮬레이터이며 최종 대출 가능 여부·한도·금리·청약 자격은 은행·보증기관(HF·HUG·SGI서울보증)·청약홈 공식 심사로 확인.

## 배포 메모

1. ~~사용자가 `housing-2027` 저장소 생성 → Pickle GitHub 앱 추가 → push → Pages `main / (root)` 활성화~~ → 2026-12-27 완료 (Pages run `52079728758` success, 라이브 HTTP 200).
2. ~~Google Search Console(URL 접두어) 등록·소유 확인·`/sitemap.xml` 제출·색인 요청~~ → 2026-12-27 완료(소유 확인 메타·파일 반영 후 재배포).
3. ~~9호 키트 래피드(`R5A-t`)·크몽(`#1001218`) 등록 → `#kit9-card` 래피드 링크 연결~~ → 2026-12-27 완료. ~~크몽 승인 시 병행 링크 추가~~ → 2026-12-31 크몽 `#1001218` 승인·병행 버튼 추가 완료.
4. 2027-01-01 시행 후 확정된 스트레스 금리(은행연합회 고시)·DSR 시행세칙(금감원 사전예고) 확정 내용을 `POLICY_SOURCES.md`와 앱에 반영.
