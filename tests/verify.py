#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FavorTier — US Event Favor Tiered Pricing Calculator (event-favor-pricing-calc)
로컬 Playwright 전수 검증

실행 (프로젝트 루트 기준):
    python3 tests/verify.py
"""
import json
import os
import re
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PREVIEWS = os.path.join(ROOT, "previews")
REPORT_PATH = os.path.join(HERE, "report.json")
TODAY = "2026-12-23"
DEPLOY_URL = "https://koreansumilim.github.io/event-favor-pricing-calc/"
PROMO_URL = "https://standby76.gumroad.com/l/us-event-favor-business-kit"
AFF_URL = "https://www.everbee.io/?via=sumi"
AFF_NOTE = "Affiliate link — we may earn a commission at no extra cost to you."
LISTING_URL = "https://standby76.gumroad.com/l/listingpull-pro?utm_source=event-favor-pricing-calc"
LISTING_CWS_URL = "https://chromewebstore.google.com/detail/jgbldlbfefhgninaphkdkghalpfinbem?utm_source=event-favor-pricing-calc"

BUNDLED_LIBS = "/workspace/.local/chromium-deps/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(BUNDLED_LIBS):
    cur = os.environ.get("LD_LIBRARY_PATH", "")
    if BUNDLED_LIBS not in cur:
        os.environ["LD_LIBRARY_PATH"] = BUNDLED_LIBS + (":" + cur if cur else "")

from playwright.sync_api import sync_playwright  # noqa: E402

results = []


def check(cid, name, cond, detail=""):
    ok = bool(cond)
    results.append({"id": cid, "name": name, "ok": ok, "detail": str(detail)[:500]})
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} — {name}" + (f" :: {detail}" if detail else ""))
    return ok


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close(); return port


def start_server():
    port = free_port()
    proc = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.time() + 10
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return proc, f"http://127.0.0.1:{port}"
        time.sleep(0.1)
    raise RuntimeError("server did not start")


class ConsoleTracker:
    def __init__(self, base_origin):
        self.base_origin = base_origin
        self.console_errors = []; self.page_errors = []; self.external_requests = []; self.failed_requests = []

    def attach(self, page, label=""):
        def on_console(msg):
            if msg.type == "error":
                self.console_errors.append(f"{label}: {msg.text}")

        def on_pageerror(err):
            self.page_errors.append(f"{label}: {err}")

        def on_request(req):
            url = req.url
            if url.startswith("data:") or url.startswith("blob:"):
                return
            if not url.startswith(self.base_origin):
                (self.external_requests.append(f"{label}: {url}") if ("goatcounter" not in url and "gc.zgo.at" not in url) else None)

        def on_failed(req):
            if req.url.startswith("data:"):
                return
            self.failed_requests.append(f"{label}: {req.url}")

        page.on("console", on_console); page.on("pageerror", on_pageerror)
        page.on("request", on_request); page.on("requestfailed", on_failed)


def overflow_info(page):
    return page.evaluate("""() => {
        const de = document.documentElement; const win = window.innerWidth; const offenders = [];
        document.querySelectorAll('body *').forEach(el => {
            if (el.closest('.skip-link')) return;
            const cs = getComputedStyle(el);
            if (cs.display === 'none' || cs.visibility === 'hidden') return;
            let anc = el.parentElement, inScroll = false;
            while (anc && anc !== document.body) {
                const acs = getComputedStyle(anc);
                if (/(auto|scroll|hidden)/.test(acs.overflowX)) { inScroll = true; break; }
                anc = anc.parentElement;
            }
            if (inScroll) return;
            const r = el.getBoundingClientRect();
            if (r.width > 0 && (r.right > win + 1 || r.left < -1)) {
                offenders.push({tag: el.tagName, cls: el.className && String(el.className).slice(0, 60), left: Math.round(r.left), right: Math.round(r.right)});
            }
        });
        return {docScrollWidth: de.scrollWidth, innerWidth: win, offenders: offenders.slice(0, 8)};
    }""")


def no_overflow(page, label):
    o = overflow_info(page)
    check("overflow." + label, f"가로 스크롤 없음 ({label})",
          o["docScrollWidth"] <= o["innerWidth"] + 1 and not o["offenders"], o)


# ---------------- Independent Python reference model ----------------
def ref_calc(units, material, packaging, labor, loss, price, channel="etsy", tax=7.0, tax_included=False, target=30.0):
    pct = (0.065 + 0.03) if channel == "etsy" else 0.029
    fixed = 0.45 if channel == "etsy" else 0.30
    units = max(1, round(units))
    mult = 1 + loss / 100.0
    cogs = (material + packaging + labor) * mult
    subtotal = price * units
    fee_order = subtotal * pct + fixed
    fee_unit = fee_order / units
    if tax_included:
        net = price / (1 + tax / 100.0)
        tax_unit = price - net
    else:
        net = price
        tax_unit = 0.0
    profit = net - fee_unit - cogs
    margin = profit / net if net > 0 else 0.0
    if profit < 0:
        status = "LOSS"
    elif margin + 1e-9 < target / 100.0:
        status = "CAUTION"
    else:
        status = "HEALTHY"
    fu = fixed / units
    tr = tax / 100.0
    be_den = (1 / (1 + tr) - pct) if tax_included else (1 - pct)
    be = (cogs + fu) / be_den if be_den > 0 else None
    tm = target / 100.0
    tg_den = ((1 - tm) / (1 + tr) - pct) if tax_included else (1 - pct - tm)
    tgt = (cogs + fu) / tg_den if tg_den > 0 else None
    return {"cogs": cogs, "feeUnit": fee_unit, "profitUnit": profit, "margin": margin,
            "status": status, "breakeven": be, "targetPrice": tgt, "taxUnit": tax_unit,
            "orderProfit": profit * units, "orderSubtotal": subtotal, "orderFees": fee_order}


def close(a, b, tol=0.011):
    return abs(a - b) <= tol


def make_og_image(browser, path):
    html_tpl = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><style>
      *{box-sizing:border-box;margin:0;padding:0}
      body{width:1200px;height:630px;overflow:hidden;font-family:"Trebuchet MS",Arial,sans-serif;background:#FBF7F4}
      .wrap{width:100%;height:100%;padding:46px 64px;display:flex;flex-direction:column;justify-content:space-between;
        background:radial-gradient(620px 420px at 100% 0%,#FDECF1,transparent 66%),radial-gradient(620px 420px at 0% 100%,#EFE9FB,transparent 66%),#FBF7F4}
      .brand{display:flex;align-items:center;gap:14px;font-weight:800;font-size:30px;color:#2A2440}
      .mark{width:54px;height:54px;border-radius:16px;background:#EFE9FB;display:flex;align-items:center;justify-content:center}
      .eyebrow{display:inline-block;margin-top:14px;padding:7px 15px;background:#fff;border:1px solid #EADFE9;border-radius:999px;color:#8E75D8;font-weight:800;font-size:15px;letter-spacing:1.5px;text-transform:uppercase}
      h1{font-weight:800;font-size:72px;line-height:1.02;letter-spacing:-2px;color:#2A2440;margin-top:14px}
      h1 em{font-style:normal;color:#E58CA6}
      p.sub{margin-top:12px;font-size:21px;color:#4E4767;font-weight:600}
      .chips{display:flex;gap:10px;margin-top:14px;flex-wrap:wrap}
      .chips span{font-size:16px;font-weight:800;padding:7px 14px;border-radius:999px}
      .chips span:nth-child(1){background:#EFE9FB;color:#5B45A8}
      .chips span:nth-child(2){background:#FDECF1;color:#A24467}
      .chips span:nth-child(3){background:#E4F6EF;color:#246B56}
      .chips span:nth-child(4){background:#FFF5DA;color:#8A6A16}
      .card{position:absolute;right:64px;top:210px;width:320px;background:#fff;border:1.5px solid #EADFE9;border-radius:20px;padding:18px 20px;box-shadow:10px 12px 0 #EFE9FB}
      .card small{display:block;font-size:11px;font-weight:800;color:#77708D;letter-spacing:1.5px}
      .row{display:flex;justify-content:space-between;font-size:14px;font-weight:700;color:#4E4767;padding:8px 0;border-top:1px dotted #EADFE9}
      .row b{color:#2A2440}
      .row .ok{color:#3E9C7E}.row .warn{color:#C79A2E}
    </style></head><body><div class="wrap">
      <div>
        <div class="brand"><span class="mark"><svg width="32" height="32" viewBox="0 0 40 40" fill="none"><rect x="11" y="13" width="18" height="19" rx="5" fill="#FBF7F4"/><rect x="9" y="9" width="22" height="6" rx="3" fill="#F6B7C8"/><circle cx="20" cy="23" r="4" fill="#F5D584"/></svg></span>FavorTier <span style="font-weight:600;font-size:18px;color:#77708D">· by KJI Studio</span></div>
        <div class="eyebrow">Event favor pricing calculator · 2026 US fees</div>
        <h1 style="max-width:730px">Price every favor tier<br><em>with your eyes open.</em></h1>
        <p class="sub">25 / 50 / 100 / 250+ units · Etsy &amp; Stripe fees · breakeven &amp; target price</p>
        <div style="display:flex;gap:10px;margin-top:16px"><span style="font-size:15px;font-weight:800;padding:6px 13px;border-radius:999px;background:#EFE9FB;color:#5B45A8">LOSS</span><span style="font-size:15px;font-weight:800;padding:6px 13px;border-radius:999px;background:#FFF5DA;color:#8A6A16">CAUTION</span><span style="font-size:15px;font-weight:800;padding:6px 13px;border-radius:999px;background:#E4F6EF;color:#246B56">HEALTHY</span></div>
      </div>
      <div class="card"><small>TIER SNAPSHOT · MARGIN</small>
        <div class="row"><span>25 units</span><span class="warn">29.0%</span></div>
        <div class="row"><span>50 units</span><span class="ok">41.5%</span></div>
        <div class="row"><span>100 units</span><span class="ok">43.0%</span></div>
        <div class="row"><span>250+ units</span><span class="ok">44.6%</span></div>
      </div>
    </div></body></html>"""
    page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
    page.set_content(html_tpl, wait_until="load")
    page.wait_for_timeout(200)
    page.screenshot(path=path)
    page.close()


def main():
    os.makedirs(PREVIEWS, exist_ok=True)
    proc, base = start_server()
    origin = base
    try:
        html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        cfg_src = open(os.path.join(ROOT, "config.js"), encoding="utf-8").read()
        app_src = open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()
        css_src = open(os.path.join(ROOT, "styles.css"), encoding="utf-8").read()
        robots = open(os.path.join(ROOT, "robots.txt"), encoding="utf-8").read()
        sitemap = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()

        check("static.files", "핵심 파일 존재", all(os.path.exists(os.path.join(ROOT, f)) for f in
              ["index.html", "styles.css", "app.js", "config.js", "robots.txt", "sitemap.xml", ".nojekyll"]))
        check("seo.lang", "html lang=en", '<html lang="en">' in html)
        check("seo.title", "title에 주제·브랜드 포함", "Event Favor Pricing Calculator" in html and "FavorTier" in html and "Tiered Profit" in html)
        check("seo.description", "meta description 포함", 'name="description"' in html and "Etsy" in html and "Stripe" in html and "sales tax" in html)
        check("seo.keywords", "meta keywords 포함", 'name="keywords"' in html)
        check("seo.canonical", "canonical = 배포 URL", f'rel="canonical" href="{DEPLOY_URL}"' in html)
        check("seo.og", "OG title/description/url/image/type/locale en_US", all(x in html for x in [
            'property="og:title"', 'property="og:description"', f'property="og:url" content="{DEPLOY_URL}"',
            f'property="og:image" content="{DEPLOY_URL}previews/og.png"', 'property="og:type" content="website"', 'property="og:locale" content="en_US"']))
        check("seo.twitter", "twitter summary_large_image", 'name="twitter:card" content="summary_large_image"' in html and f'name="twitter:image" content="{DEPLOY_URL}previews/og.png"' in html)
        check("seo.verify_meta", "google-site-verification meta tag", '<meta name="google-site-verification" content="mgAqCzNkf-Hafx-MFRhesnmiX5JUXHTx2pTtI01GIb0" />' in html)
        check("seo.robots_txt", "robots.txt Allow + Sitemap", "Allow: /" in robots and "event-favor-pricing-calc/sitemap.xml" in robots)
        check("seo.sitemap", "sitemap.xml loc + lastmod 2026-12-23", f"<loc>{DEPLOY_URL}</loc>" in sitemap and f"<lastmod>{TODAY}</lastmod>" in sitemap)
        check("rules.no_coupang", "쿠팡 문자열 0건 (HTML·config·app·CSS)", "coupang" not in (html + cfg_src + app_src + css_src).lower())
        check("rules.brand", "브랜드 KJI Studio + 개인 실명·공방명 0건",
              "KJI Studio" in html and "KJI Studio" in cfg_src and all(x not in html for x in ["임총괄", "경자이", "atelierbloom", "sooml"]))
        bad = ["100% accurate", "legally binding", "GoBD", "guarantee", "penalty-free", "100% correct"]
        check("rules.no_forbidden", "금지 표현 0건", not any(w.lower() in (html + cfg_src + app_src).lower() for w in bad))
        check("rules.official_links", "공식 출처 링크(Etsy·Stripe) 포함", "etsy.com/legal/fees" in html and "stripe.com/pricing" in html and "help.etsy.com" in html)
        check("rules.disclaimer", "면책·비제휴 문구 포함", "not affiliated with, endorsed by or sponsored by" in html and "Estimate, not advice" in html and "not tax, legal or accounting advice" in html)
        check("rules.checked_date", "2026-12-23 확인 기준 문구", "December 23, 2026" in html)

        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        ld = [json.loads(b) for b in blocks]
        faq = next((x for x in ld if x.get("@type") == "FAQPage"), None)
        appld = next((x for x in ld if x.get("@type") == "WebApplication"), None)
        check("jsonld.faq_count", "JSON-LD FAQPage 10문항", faq is not None and len(faq["mainEntity"]) == 10, len(faq["mainEntity"]) if faq else 0)
        check("jsonld.webapp", "JSON-LD WebApplication", appld is not None and appld.get("url") == DEPLOY_URL and appld.get("inLanguage") == "en" and appld.get("publisher", {}).get("name") == "KJI Studio")
        summaries = re.findall(r"<summary>(.*?)</summary>", html, re.S)
        answers = re.findall(r"<details>\s*<summary>.*?</summary>\s*<p>(.*?)</p>\s*</details>", html, re.S)
        norm = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()
        match = len(summaries) == 10 and len(answers) == 10
        for i, q in enumerate(faq["mainEntity"] if faq else []):
            if i >= len(summaries):
                match = False; break
            if norm(q["name"]) != norm(summaries[i]) or norm(q["acceptedAnswer"]["text"]) != norm(answers[i]):
                match = False
                check("jsonld.faq_match_" + str(i + 1), f"FAQ {i + 1} JSON-LD ↔ 화면 일치", False,
                      f"Q:{norm(q['name'])} vs {norm(summaries[i])} / A {len(norm(q['acceptedAnswer']['text']))} vs {len(norm(answers[i]))}")
        check("jsonld.faq_match", "JSON-LD FAQ 10문항이 화면 summary/답변과 완전 일치", match)
        check("config.promo", "config: 2팀 Business Kit URL·$24·6-tab Excel·14-page US Letter",
              PROMO_URL in cfg_src and "$24" in cfg_src and "6-tab Excel" in cfg_src and "14-page US Letter" in cfg_src)
        check("config.affiliate", "config: EverBee 링크·rel·고지 문구", AFF_URL in cfg_src and "sponsored noopener" in cfg_src and AFF_NOTE in cfg_src)
        check("config.listing", "config: ListingPull Pro 작은 텍스트 링크 + Chrome Web Store 무료 설치 보조 링크",
              LISTING_URL in cfg_src and LISTING_CWS_URL in cfg_src and "Install free on Chrome Web Store" in cfg_src)
        check("html.slot_order", "슬롯 순서: promo(키트) → affiliate(EverBee)",
              html.index('id="promo-slot"') < html.index('id="affiliate-slot"'))

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            tracker = ConsoleTracker(origin); tracker.attach(page, "desktop")
            page.goto(base + "/", wait_until="load")
            page.wait_for_timeout(350)

            # ---- default state: tier 1 (25 units), Etsy ----
            check("ui.default_signal", "기본: Tier 1 CAUTION", page.inner_text("#signal-label") == "CAUTION", page.inner_text("#signal-label"))
            check("ui.default_profit", "기본: 이익/개 $3.05", page.inner_text("#profit-main") == "$3.05", page.inner_text("#profit-main"))
            check("ui.default_sub", "기본: 29.02% · target 30.0% · 25 units", "29.02%" in page.inner_text("#profit-sub") and "target 30.0%" in page.inner_text("#profit-sub"), page.inner_text("#profit-sub"))
            check("ui.default_fees", "기본: Etsy 수수료/개 −$1.02", page.inner_text("#bd-fees") == "−$1.02", page.inner_text("#bd-fees"))
            check("ui.default_fee_detail", "기본: Etsy fee detail (6.5% · $0.20 · 3% · $0.25)",
                  "6.5% transaction $0.998" in page.inner_text("#bd-fees-detail") or "6.5% transaction" in page.inner_text("#bd-fees-detail"),
                  page.inner_text("#bd-fees-detail"))
            check("ui.default_cogs", "기본: 자재 −$4.33 · 포장 −$0.88 · 인건비 −$1.24 (로스 3% 반영)", page.inner_text("#bd-mat") == "−$4.33" and page.inner_text("#bd-pack") == "−$0.88" and page.inner_text("#bd-labor") == "−$1.24", page.inner_text("#bd-mat") + " / " + page.inner_text("#bd-pack") + " / " + page.inner_text("#bd-labor"))
            check("ui.default_breakeven", "기본: 손익분기 $7.13", page.inner_text("#m-breakeven") == "$7.13", page.inner_text("#m-breakeven"))
            check("ui.default_target", "기본: 목표마진 가격 $10.67", page.inner_text("#m-target") == "$10.67", page.inner_text("#m-target"))
            check("ui.default_order", "기본: 주문 이익 $76.18 · 주문가 $262.50", page.inner_text("#m-order-profit") == "$76.18" and page.inner_text("#m-order-rev") == "$262.50", page.inner_text("#m-order-profit") + " / " + page.inner_text("#m-order-rev"))
            check("ui.default_tax_row_hidden", "기본: Sales tax remitted 행 숨김", not page.is_visible("#bd-tax-row"))
            check("ui.default_loss_text", "기본: 로스 안내 'incl. 3.0% loss allowance' (배수 오류 없음)", "incl. 3.0% loss allowance" in page.inner_text("#bd-mat-detail"), page.inner_text("#bd-mat-detail"))
            check("ui.default_tax_text", "기본: 'Sales tax of 7.0%' (배수 오류 없음)", "Sales tax of 7.0%" in page.inner_text("#result-note"), page.inner_text("#result-note"))
            check("ui.default_note", "기본: 판매세는 checkout 가산 안내", "added on top at checkout" in page.inner_text("#result-note"), page.inner_text("#result-note"))

            rows = page.eval_on_selector_all("#compare-body tr", "els => els.map(e => e.innerText.replace(/\\s+/g,' ').trim())")
            check("ui.compare_rows", "비교표 4행", len(rows) == 4, len(rows))
            check("ui.compare_row1", "비교표 Tier1: CAUTION · $3.05 · 29.02%", all(x in rows[0] for x in ["CAUTION", "$3.05", "29.02%", "$10.50"]), rows[0])
            check("ui.compare_row2", "비교표 Tier2: HEALTHY · $4.98 · 41.50%", all(x in rows[1] for x in ["HEALTHY", "$4.98", "41.50%"]), rows[1])
            check("ui.compare_row4", "비교표 Tier4: HEALTHY · $4.46 · 44.65% · 250", all(x in rows[3] for x in ["HEALTHY", "$4.46", "44.65%", "250"]), rows[3])

            # ---- tier tab -> Tier 3 (100 units) ----
            page.click('.tier-tab[data-tier="2"]')
            page.wait_for_timeout(150)
            check("ui.tab_visible", "탭 전환: Tier 3 패널 표시 · Tier 1 숨김", page.is_visible("#tier-panel-2") and not page.is_visible("#tier-panel-0"))
            check("ui.tab_values", "탭 전환: q-2=100 · price-2=11", page.input_value("#q-2") == "100" and page.input_value("#price-2") == "11", page.input_value("#q-2") + " / " + page.input_value("#price-2"))
            check("ui.tier3_healthy", "Tier 3: HEALTHY · $4.73 · 42.99%", page.inner_text("#signal-label") == "HEALTHY" and page.inner_text("#profit-main") == "$4.73" and "42.99%" in page.inner_text("#profit-sub"), page.inner_text("#profit-main") + " " + page.inner_text("#profit-sub"))
            check("ui.tier3_breakeven", "Tier 3: 손익분기 $5.78 · 목표 $8.64", page.inner_text("#m-breakeven") == "$5.78" and page.inner_text("#m-target") == "$8.64", page.inner_text("#m-breakeven") + " / " + page.inner_text("#m-target"))
            check("ui.active_row", "비교표 활성 행 = 3번째", page.get_attribute("#compare-body tr:nth-child(3)", "class") == "is-active")

            # ---- channel -> Stripe ----
            page.check("#ch-stripe")
            page.wait_for_timeout(150)
            check("ui.stripe_fee", "Stripe 전환: 수수료/개 −$0.32", page.inner_text("#bd-fees") == "−$0.32", page.inner_text("#bd-fees"))
            check("ui.stripe_profit", "Stripe 전환: 이익 $5.46 · 49.60%", page.inner_text("#profit-main") == "$5.46" and "49.60%" in page.inner_text("#profit-sub"), page.inner_text("#profit-main") + " " + page.inner_text("#profit-sub"))
            check("ui.stripe_label", "Stripe 전환: 라벨 Stripe fees per unit", page.inner_text("#bd-fee-label") == "Stripe fees per unit", page.inner_text("#bd-fee-label"))
            check("ui.stripe_breakeven", "Stripe 전환: 손익분기 $5.38", page.inner_text("#m-breakeven") == "$5.38", page.inner_text("#m-breakeven"))
            check("ui.stripe_row_currency", "Stripe 전환: 비교표 수수료 $0.32", "$0.32" in page.eval_on_selector("#compare-body tr:nth-child(3)", "e => e.innerText"))

            # ---- tax included ----
            page.check("#tax-included")
            page.wait_for_timeout(150)
            check("ui.tax_row_visible", "판매세 포함: Sales tax remitted 행 표시", page.is_visible("#bd-tax-row") and page.inner_text("#bd-tax") == "−$0.72", page.inner_text("#bd-tax"))
            check("ui.tax_included_profit", "판매세 포함: 이익 $4.74 · 46.07%", page.inner_text("#profit-main") == "$4.74" and "46.07%" in page.inner_text("#profit-sub"), page.inner_text("#profit-main") + " " + page.inner_text("#profit-sub"))
            check("ui.tax_included_note", "판매세 포함 안내 문구", "tax-inclusive" in page.inner_text("#result-note"), page.inner_text("#result-note"))
            page.uncheck("#tax-included")
            page.check("#ch-etsy")

            # ---- LOSS scenario: price $5 on tier 3 ----
            page.fill("#price-2", "5")
            page.wait_for_timeout(150)
            check("ui.loss_status", "LOSS 시나리오: 가격 $5 → LOSS", page.inner_text("#signal-label") == "LOSS", page.inner_text("#signal-label"))
            check("ui.loss_negative", "LOSS 시나리오: 이익 음수", page.inner_text("#profit-main").startswith("−$"), page.inner_text("#profit-main"))
            check("ui.loss_lamp", "LOSS 시나리오: 램프 data-status=loss", page.get_attribute("#signal-lamp", "data-status") == "loss")

            # ---- CAUTION via target margin ----
            page.fill("#price-2", "11")
            page.fill("#target-margin", "50")
            page.wait_for_timeout(150)
            check("ui.caution_target", "목표마진 50%: 42.99% → CAUTION", page.inner_text("#signal-label") == "CAUTION", page.inner_text("#signal-label"))

            # ---- Reset ----
            page.click("#reset-btn")
            page.wait_for_timeout(150)
            check("ui.reset", "Reset: Tier 1 · CAUTION · $3.05 · Etsy", page.input_value("#price-0") == "10.5" and page.inner_text("#signal-label") == "CAUTION" and page.inner_text("#profit-main") == "$3.05" and page.is_checked("#ch-etsy"), page.input_value("#price-0") + " " + page.inner_text("#profit-main"))

            # ---- JS vs independent Python model ----
            scenarios = [
                dict(units=25, material=4.2, packaging=0.85, labor=1.2, loss=3, price=10.5),
                dict(units=50, material=3.85, packaging=0.8, labor=1.05, loss=3, price=12),
                dict(units=100, material=3.4, packaging=0.72, labor=0.95, loss=3, price=11),
                dict(units=250, material=2.95, packaging=0.65, labor=0.85, loss=3, price=10),
                dict(units=37, material=5.1, packaging=1.1, labor=2.2, loss=7.5, price=13.99, channel="stripe", target=20),
                dict(units=120, material=3.0, packaging=0.5, labor=0.9, loss=0, price=8.0, channel="etsy", tax=0, tax_included=False, target=35),
                dict(units=60, material=2.5, packaging=0.6, labor=1.0, loss=4, price=9.5, channel="stripe", tax=8.25, tax_included=True, target=25),
                dict(units=80, material=4.0, packaging=0.7, labor=1.1, loss=2, price=10.0, channel="etsy", tax=6.5, tax_included=True, target=30),
                dict(units=250, material=1.8, packaging=0.4, labor=0.6, loss=2, price=6.0, channel="etsy", tax=7, tax_included=False, target=40),
                dict(units=10, material=6.0, packaging=1.0, labor=2.0, loss=5, price=12.0, channel="etsy", tax=7, tax_included=False, target=30),
            ]
            all_match = True
            for i, s in enumerate(scenarios):
                payload = dict(units=s["units"], material=s["material"], packaging=s["packaging"], labor=s["labor"],
                               lossPct=s["loss"], price=s["price"], channel=s.get("channel", "etsy"),
                               taxPct=s.get("tax", 7.0), taxIncluded=s.get("tax_included", False),
                               targetMarginPct=s.get("target", 30.0))
                js = page.evaluate("(p) => window.FAVORTIER.calcTier(p)", payload)
                py = ref_calc(**s)
                ok = (close(js["profitUnit"], py["profitUnit"]) and close(js["feeUnit"], py["feeUnit"])
                      and close(js["cogsUnit"], py["cogs"]) and close(js["orderProfit"], py["orderProfit"])
                      and js["status"] == py["status"]
                      and abs(js["margin"] - py["margin"]) < 1e-9
                      and (py["breakeven"] is None and js["breakevenPrice"] is None or close(js["breakevenPrice"], py["breakeven"]))
                      and (py["targetPrice"] is None and js["targetPrice"] is None or close(js["targetPrice"], py["targetPrice"])))
                if not ok:
                    all_match = False
                    check(f"model.scenario_{i + 1}", f"시나리오 {i + 1} JS↔Python 일치", False, f"js={js['profitUnit']:.4f}/{js['status']} py={py['profitUnit']:.4f}/{py['status']}")
            check("model.all_match", f"JS↔Python 독립모델 {len(scenarios)}시나리오 일치", all_match)

            # ---- breakeven & target price identities ----
            be_ok = page.evaluate("""() => {
                const P = window.FAVORTIER;
                const base = {units:25, material:4.2, packaging:0.85, labor:1.2, lossPct:3, price:10.5, channel:'etsy', taxPct:7, taxIncluded:false, targetMarginPct:30};
                const r0 = P.calcTier(base);
                const atBe = P.calcTier(Object.assign({}, base, {price:r0.breakevenPrice}));
                const atTg = P.calcTier(Object.assign({}, base, {price:r0.targetPrice}));
                const inc = Object.assign({}, base, {taxIncluded:true});
                const r1 = P.calcTier(inc);
                const atBe1 = P.calcTier(Object.assign({}, inc, {price:r1.breakevenPrice}));
                const atTg1 = P.calcTier(Object.assign({}, inc, {price:r1.targetPrice}));
                return {be0: Math.abs(atBe.profitUnit), tg0: Math.abs(atTg.margin - 0.30), be1: Math.abs(atBe1.profitUnit), tg1: Math.abs(atTg1.margin - 0.30),
                        be: r0.breakevenPrice, tg: r0.targetPrice, be1v: r1.breakevenPrice, tg1v: r1.targetPrice};
            }""")
            check("model.breakeven_identity", "손익분기가에서 이익 0 (세금 별도·포함)", be_ok["be0"] < 1e-6 and be_ok["be1"] < 1e-6, be_ok)
            check("model.target_identity", "목표가에서 마진 = 목표마진 (세금 별도·포함)", be_ok["tg0"] < 1e-9 and be_ok["tg1"] < 1e-9, be_ok)

            # ---- share link query ----
            page.fill("#price-0", "10")
            page.fill("#tax-rate", "8")
            page.wait_for_timeout(100)
            q = page.evaluate("() => { try { const s = JSON.parse(localStorage.getItem('favortier:v1')); return s && s.tiers[0].price + '|' + s.taxPct; } catch(e) { return null; } }")
            check("ui.localstorage", "localStorage에 상태 저장 (price 10 · tax 8)", q == "10|8", q)

            page.goto(base + "/?ch=stripe&tax=0&inc=1&tm=20&tier=3&t=25:4.2:0.85:1.2:3:10.5,50:3.85:0.8:1.05:3:12,100:3.4:0.72:0.95:3:11,250:2.95:0.65:0.85:3:10", wait_until="load")
            page.wait_for_timeout(250)
            check("ui.query_applied", "URL 쿼리 복원: Stripe · tax 0 · included · target 20 · tier 4",
                  page.is_checked("#ch-stripe") and page.input_value("#tax-rate") == "0" and page.is_checked("#tax-included")
                  and page.input_value("#target-margin") == "20" and page.is_visible("#tier-panel-3"),
                  f"{page.input_value('#tax-rate')} / {page.input_value('#target-margin')}")
            check("ui.query_tier4", "URL 쿼리 Tier 4: 250 units · $10 → HEALTHY", page.inner_text("#signal-label") == "HEALTHY" and page.inner_text("#profit-main") == "$5.13", page.inner_text("#profit-main") + " " + page.inner_text("#signal-label"))

            # ---- reset local state for screenshots ----
            page.evaluate("() => { try { localStorage.clear(); } catch(e) {} }")
            page.goto(base + "/", wait_until="load")
            page.wait_for_timeout(300)

            # ---- slots ----
            order = page.evaluate("""() => {
                const a = document.getElementById('promo-card'), b = document.getElementById('affiliate-card');
                if (!a || !b) return null;
                return {promoFirst: !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING), promoText: a.innerText.replace(/\\s+/g,' ').trim(), affText: b.innerText.replace(/\\s+/g,' ').trim()};
            }""")
            check("slot.both_rendered", "promo 카드 + affiliate 카드 렌더링", order is not None and order["promoFirst"], order and order["promoText"][:60])
            cta = page.get_attribute("#promo-cta", "href")
            rel = page.get_attribute("#promo-cta", "rel") or ""
            check("slot.promo_cta", "키트 CTA 링크·rel·문구", cta == PROMO_URL and "noopener" in rel and "sponsored" in rel and "$24" in page.inner_text("#promo-cta"), f"{cta} | {rel}")
            check("slot.promo_title", "키트 카드 카피: 6-tab Excel · 14-page US Letter Proof Approval·Invoice·30 Client Scripts",
                  "6-tab Excel" in order["promoText"] and "14-page US Letter Proof Approval" in order["promoText"] and "Invoice" in order["promoText"] and "30 Client Scripts" in order["promoText"], order["promoText"][:160])
            aff_href = page.get_attribute("#affiliate-cta", "href")
            aff_rel = page.get_attribute("#affiliate-cta", "rel") or ""
            check("slot.affiliate_link", "EverBee 링크·rel sponsored noopener", aff_href == AFF_URL and "sponsored" in aff_rel and "noopener" in aff_rel, f"{aff_href} | {aff_rel}")
            disc = page.inner_text("#affiliate-disclosure")
            check("slot.affiliate_disclosure", "제휴 고지 문구 정확 일치", disc.strip() == AFF_NOTE, disc)
            aff_style = page.evaluate("""() => { const el = document.getElementById('affiliate-disclosure'); const cs = getComputedStyle(el); return {size: cs.fontSize, color: cs.color}; }""")
            check("slot.affiliate_note_style", "제휴 고지 11px 회색", aff_style["size"] == "11px" and aff_style["color"] in ("rgb(154, 148, 168)",), aff_style)
            ll = page.get_attribute("#listing-link a", "href")
            cws_href = page.get_attribute("#listing-cws-link", "href")
            check("slot.listing_link", "푸터 ListingPull Pro 작은 텍스트 링크(utm_source=event-favor-pricing-calc · click ID)",
                  ll == LISTING_URL and page.get_attribute("#listing-gumroad-link", "data-goatcounter-click") == "cta:event-favor-pricing-calc:gumroad", ll)
            check("slot.listing_cws_link", "푸터 'Install free on Chrome Web Store →' 보조 링크 (target _blank · rel noopener)",
                  cws_href == LISTING_CWS_URL and page.get_attribute("#listing-cws-link", "target") == "_blank"
                  and page.get_attribute("#listing-cws-link", "rel") == "noopener"
                  and page.get_attribute("#listing-cws-link", "data-goatcounter-click") == "cta:event-favor-pricing-calc:cws"
                  and "Install free on Chrome Web Store" in page.inner_text("#listing-cws-link"), cws_href)

            # ---- FAQ interactions ----
            page.eval_on_selector_all("#faq details", "els => els.forEach(e => e.open = true)")
            page.wait_for_timeout(100)
            fs = page.eval_on_selector_all("#faq details", "els => els.map(e => e.open && e.querySelector('p').getBoundingClientRect().height > 10)")
            check("ui.faq_all_open", "FAQ 10문항 모두 펼침·답변 표시", len(fs) == 10 and all(fs), len(fs))

            # ---- screenshots (desktop) ----
            page.goto(base + "/", wait_until="load")
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(PREVIEWS, "landing.png"), full_page=False)
            page.screenshot(path=os.path.join(PREVIEWS, "landing_full.png"), full_page=True)
            page.locator("#result-card").screenshot(path=os.path.join(PREVIEWS, "result.png"))
            page.locator(".table-card").first.screenshot(path=os.path.join(PREVIEWS, "compare.png"))
            page.locator("#promo-card").screenshot(path=os.path.join(PREVIEWS, "promo.png"))
            page.locator("#affiliate-card").screenshot(path=os.path.join(PREVIEWS, "affiliate_inset.png"))

            no_overflow(page, "desktop-1280")
            check("console.desktop_errors", "데스크톱 콘솔 에러 0", len(tracker.console_errors) == 0, tracker.console_errors[:3])
            check("console.desktop_pageerrors", "데스크톱 페이지 예외 0", len(tracker.page_errors) == 0, tracker.page_errors[:3])
            check("console.desktop_external", "데스크톱 외부 요청 0", len(tracker.external_requests) == 0, tracker.external_requests[:3])
            check("console.desktop_failed", "데스크톱 리소스 실패 0", len(tracker.failed_requests) == 0, tracker.failed_requests[:3])

            # ---- mobile 390 ----
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page2 = ctx2.new_page()
            tracker2 = ConsoleTracker(origin); tracker2.attach(page2, "mobile")
            page2.goto(base + "/", wait_until="load")
            page2.wait_for_timeout(350)
            page2.screenshot(path=os.path.join(PREVIEWS, "mobile_landing.png"), full_page=False)
            no_overflow(page2, "mobile-390")
            page2.click('.tier-tab[data-tier="1"]')
            page2.wait_for_timeout(150)
            page2.locator("#result-card").screenshot(path=os.path.join(PREVIEWS, "mobile_result.png"))
            no_overflow(page2, "mobile-390-tier2")
            page2.check("#tax-included")
            page2.wait_for_timeout(150)
            no_overflow(page2, "mobile-390-taxinc")
            page2.uncheck("#tax-included")
            page2.check("#ch-stripe")
            page2.wait_for_timeout(150)
            no_overflow(page2, "mobile-390-stripe")
            page2.check("#ch-etsy")
            page2.wait_for_timeout(150)
            no_overflow(page2, "mobile-390-etsy")
            page2.eval_on_selector_all("#faq details", "els => els.forEach(e => e.open = true)")
            page2.wait_for_timeout(100)
            no_overflow(page2, "mobile-390-faq-open")

            sizes = page2.evaluate("""() => {
                const pix = s => Array.from(document.querySelectorAll(s)).map(e => { const r = e.getBoundingClientRect(); return {w: Math.round(r.width), h: Math.round(r.height)}; });
                return {tabs: pix('.tier-tab'), btns: pix('.form-actions .btn'), seg: pix('.seg-opt span')};
            }""")
            check("touch.tabs", "모바일 탭 터치 높이 ≥ 40px", all(x["h"] >= 40 for x in sizes["tabs"]), sizes["tabs"])
            check("touch.buttons", "모바일 버튼 터치 높이 ≥ 44px", all(x["h"] >= 44 for x in sizes["btns"]), sizes["btns"])

            page2.screenshot(path=os.path.join(PREVIEWS, "mobile_full.png"), full_page=True)
            check("console.mobile_errors", "모바일 콘솔 에러 0", len(tracker2.console_errors) == 0, tracker2.console_errors[:3])
            check("console.mobile_pageerrors", "모바일 페이지 예외 0", len(tracker2.page_errors) == 0, tracker2.page_errors[:3])
            check("console.mobile_external", "모바일 외부 요청 0", len(tracker2.external_requests) == 0, tracker2.external_requests[:3])

            # ---- OG image ----
            make_og_image(browser, os.path.join(PREVIEWS, "og.png"))
            from PIL import Image
            og = Image.open(os.path.join(PREVIEWS, "og.png"))
            check("og.size", "og.png 1200×630", og.size == (1200, 630), og.size)

            ctx.close(); ctx2.close(); browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            pass

    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    report = {"site": "event-favor-pricing-calc", "date": TODAY, "passed": passed, "total": total,
              "failed": [r for r in results if not r["ok"]], "results": results}
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"\n=== {passed}/{total} passed ===")
    if passed != total:
        print("FAILED:", [r["id"] for r in results if not r["ok"]])
        sys.exit(1)


if __name__ == "__main__":
    main()
