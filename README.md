# FavorTier — US Event Favor Tiered Pricing Calculator

`https://koreansumilim.github.io/event-favor-pricing-calc/` · GitHub 저장소 `koreansumilim/event-favor-pricing-calc` (Public · GitHub Pages `main` / `(root)`)

영문(English, USD) 무료 웹툴 · 브랜드 **FavorTier** · 배포 **KJI Studio** · 순수 클라이언트 계산기(localStorage, 서버 저장 없음) · 쿠팡 배너 없음.

## 구성

- `index.html` — 랜딩·계산기·비교표·요금 참고표·가이드·FAQ(10문항, JSON-LD FAQPage 일치)·출처·면책
- `styles.css` — 파스텔 lilac/blush/mint/butter, 라운드 "worksheet" 2컬럼 대시보드
- `app.js` — 요금 정책(`POLICY`), `calcTier`/`calcAll` 순수 계산, 렌더링, URL 쿼리 공유, localStorage
- `config.js` — 사이트 URL, 2팀 Gumroad Business Kit CTA($24), EverBee 에디터 팁 카드, ListingPull Pro 푸터 링크
- `tests/verify.py` → `tests/report.json` — Playwright 로컬 전수 검증
- `previews/` — og.png(1200×630), landing/result/compare/promo/affiliate/mobile 캡처

## 기능

- 수량 구간 4종(**25 / 50 / 100 / 250+**, 구간별 수량·단가 편집) — 구간별 자재·포장·인건비, 로스율(%), 리스트 가격
- 판매 채널: **Etsy** (6.5% 거래수수료 + $0.20 리스팅 + 3% + $0.25 결제수수료 = 9.5% + 주문당 $0.45) / **Stripe** (2.9% + $0.30)
- 편집 가능 **Sales Tax**(기본 7%) — 가격에 별도 가산(구매자 부담) 또는 가격 포함(판매자 납부) 선택
- 목표 마진(%), 개당 이익, 마진율, **손익분기 가격**, **목표 마진 가격**, 주문당 이익/가격/수수료/원가
- 신호등 **LOSS / CAUTION / HEALTHY** + 구간 비교표 4행
- 공유 링크(URL 쿼리), 결과 복사, 초기화, localStorage 유지

## 수익화 슬롯

1. 메인 CTA: **Wedding & Event Favor Business Kit** ($24.00) — https://standby76.gumroad.com/l/us-event-favor-business-kit (`rel="noopener sponsored"`)
2. 그 아래 **EverBee Editor's tip 카드** — https://www.everbee.io/?via=sumi (`rel="sponsored noopener"`), 11px 회색 제휴 고지
3. 푸터 작은 텍스트 링크: ListingPull Pro ($9.99) — https://standby76.gumroad.com/l/listingpull-pro + `Install free on Chrome Web Store →` 보조 링크(`#listing-cws-link`)

## 기준

- Etsy Fees & Payments policy / Etsy Help / Stripe US pricing 확인: **2026-12-23**
- 면책: 법률·세무 자문 아님, 운영 참고용 간이 계산기, 최신 요율·판매세 규정은 공식 기관·전문가 확인
