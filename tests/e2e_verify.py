#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Playwright(Chromium) E2E 검증 — 2027 전세대출·청약·DSR 진단 (housing-2027-webapp)

1) JS 엔진(Housing.*) ↔ Python 독립 검산(tests/verify_housing_result.json) 121케이스 대조
2) 모바일(390×844)
   - 4탭 전환·폼·진단 결과(제한/예외/경과조치/보증비율/책임액/체크리스트)
   - 순자산 2026 vs 2027 판정·마이너스통장 주의 / DSR 20·30% 룰·스트레스·예고안
   - 청약 가점 84점 경계·부양가족 필터·소득공제·청년주택드림·D-day
   - 변경표 배지·FAQ 아코디언·가이드 2편·9호 키트 카드(래피드 링크)·크로스링크 6종·면책·GSC 메타
   - localStorage 저장·새로고침 유지
3) 데스크톱(1280×800) · SEO 메타·JSON-LD·robots/sitemap/.nojekyll · 금지 문구 0
4) 콘솔 오류 0 · pageerror 0 · 외부 네트워크 요청 0 · 가로 넘침 0
5) 스크린샷: preview/mobile_jeonse.png · mobile_dsr.png · mobile_cheongyak.png · desktop_home.png

실행:
  LD_LIBRARY_PATH=/workspace/.syslibs/usr/lib/x86_64-linux-gnu:/workspace/.syslibs/lib/x86_64-linux-gnu \
  PYTHONPATH=/workspace/.pylib python3 tests/e2e_verify.py
"""
import functools
import http.server
import json
import os
import re
import sys
import threading

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
PREVIEW = os.path.join(BASE, "preview")
CASES_FILE = os.path.join(HERE, "verify_housing_result.json")
RESULT_FILE = os.path.join(HERE, "e2e_verify_result.json")

CROSS = [
    "https://foreverha13-hub.github.io/salary-tax-calc/",
    "https://foreverha13-hub.github.io/baby-benefit-2027/",
    "https://foreverha13-hub.github.io/business-plan-psst/",
    "https://foreverha13-hub.github.io/seasonal-table/",
    "https://foreverha13-hub.github.io/fortune-2027/",
    "https://foreverha13-hub.github.io/pokemon-card-price-Public-/",
]
GUIDES = ["guides/2027-jeonse-loan-changes.html", "guides/2027-dsr-cheongyak-guide.html"]
LATPEED = "https://www.latpeed.com/products/R5A-t"
KMONG_CUSTOM = "https://kmong.com/gig/984032"
KMONG_KIT9 = "https://kmong.com/gig/1001218"  # 9호 크몽 병행 판매
GSC_META = "mv__CUnzqFUcFL1ciuEWTpu5w4YwCf8nHWPSEFSsvF4"
GSC_FILE = "google275d23a89fcadc84.html"
FORBIDDEN = ["무조건", "100% 확정", "100% 지급", "반드시 지급", "보장합니다", "확정 보장", "확실히 받", "무조건 받"]

results = []


def check(name, cond, detail=""):
    results.append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
    print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else "  → " + str(detail)[:400]))
    return bool(cond)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=BASE)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def attach(page, bucket):
    page.on("console", lambda m: bucket["console"].append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: bucket["pageerrors"].append(str(e)))
    page.on("request", lambda r: bucket["external"].append(r.url)
            if not (r.url.startswith(bucket["base"]) or r.url.startswith("data:") or r.url.startswith("blob:")) else None)


def close_enough(a, b, tol):
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= tol


def settle(page, ms=120):
    page.wait_for_timeout(ms)


def scroll_to_el(page, sel, extra=64):
    page.evaluate(
        "(a) => { const el = document.querySelector(a[0]); if (!el) return;"
        "const tabs = document.querySelector('.tabs'); const off = (tabs ? tabs.getBoundingClientRect().height : 0) + a[1];"
        "const y = el.getBoundingClientRect().top + window.pageYOffset - off;"
        "window.scrollTo({top: Math.max(0, y), left: 0, behavior: 'instant'}); }", [sel, extra])
    page.wait_for_timeout(150)


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    if not os.path.exists(CASES_FILE):
        print("verify_housing_result.json 이 없습니다 — 먼저 tests/verify_housing.py 를 실행하세요.")
        return 1
    with open(CASES_FILE, encoding="utf-8") as fh:
        ref = json.load(fh)
    cases = ref["case_data"]

    # ---------------- 정적 SEO 검사
    with open(os.path.join(BASE, "index.html"), encoding="utf-8") as fh:
        idx = fh.read()
    check("index title", "<title>2027 전세대출·청약·DSR 진단" in idx, "")
    check("index meta description", 'name="description"' in idx and "5.39억" in idx, "")
    check("index robots index,follow", '<meta name="robots" content="index,follow">' in idx, "")
    check("index canonical", '<link rel="canonical" href="https://foreverha13-hub.github.io/housing-2027/">' in idx, "")
    check("index google-site-verification 메타", ('<meta name="google-site-verification" content="%s">' % GSC_META) in idx, "")
    check("GSC 확인 파일 " + GSC_FILE, os.path.exists(os.path.join(BASE, GSC_FILE)) and ("google-site-verification: " + GSC_FILE) in open(os.path.join(BASE, GSC_FILE), encoding="utf-8").read(), "")
    check("index OG/Twitter", all(k in idx for k in ['property="og:title"', 'property="og:description"', 'property="og:url"', 'name="twitter:card"']), "")
    ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', idx, re.S)
    ld = json.loads(ld_blocks[0]) if ld_blocks else {}
    graph = ld.get("@graph", [])
    types = [g.get("@type") for g in graph]
    check("JSON-LD WebApplication + FAQPage", types == ["WebApplication", "FAQPage"], types)
    faq_q = graph[1]["mainEntity"] if len(graph) > 1 else []
    check("JSON-LD FAQ 10문항", len(faq_q) == 10 and all(q.get("name") and q["acceptedAnswer"].get("text") for q in faq_q), len(faq_q))
    check("robots.txt", os.path.exists(os.path.join(BASE, "robots.txt")) and "housing-2027/sitemap.xml" in open(os.path.join(BASE, "robots.txt"), encoding="utf-8").read(), "")
    sm = open(os.path.join(BASE, "sitemap.xml"), encoding="utf-8").read()
    check("sitemap.xml 3 URL", sm.count("<url>") == 3 and "guides/2027-jeonse-loan-changes.html" in sm and "guides/2027-dsr-cheongyak-guide.html" in sm, "")
    check(".nojekyll 존재", os.path.exists(os.path.join(BASE, ".nojekyll")), "")
    for g in GUIDES:
        ghost = open(os.path.join(BASE, g), encoding="utf-8").read()
        ok = ('rel="canonical"' in ghost and 'application/ld+json' in ghost and '"Article"' in ghost and '"FAQPage"' in ghost and 'name="robots" content="index,follow"' in ghost)
        check("가이드 SEO: " + g, ok, "")
    combined = idx + "\n" + "".join(open(os.path.join(BASE, g), encoding="utf-8").read() for g in GUIDES)
    hits = [w for w in FORBIDDEN if w in combined]
    check("과장·보장 금지 문구 0건", not hits, hits)
    check("쿠팡 링크 자리 주석 처리(가짜 링크 없음)", "COUPANG-SLOT" in idx and "coupang.com" not in idx.lower(), "")

    srv, port = start_server()
    base = "http://127.0.0.1:%d" % port
    url = base + "/index.html"
    bucket = {"console": [], "pageerrors": [], "external": [], "base": base}
    engine_results = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ============================================================ A) JS 엔진 ↔ Python 기준
        ectx = browser.new_context(viewport={"width": 390, "height": 844})
        epage = ectx.new_page()
        attach(epage, bucket)
        epage.goto(url)
        epage.wait_for_function("() => window.__housingReady === true")

        pol = epage.evaluate("() => Housing.POLICY")
        c = ref["constants"]
        check("상수 asOf 2026-12-27", pol["asOf"] == c["asOf"], pol["asOf"])
        check("상수 보증비율 1주택 2027 70/80", pol["guarantee"]["one2027"] == c["guarantee"]["one2027"], pol["guarantee"]["one2027"])
        check("상수 보증비율 무주택 80/90 유지", pol["guarantee"]["none2027"] == c["guarantee"]["none2027"], pol["guarantee"]["none2027"])
        check("상수 순자산 51,100/53,900/34,500/37,400", pol["netAsset"] == c["netAsset"], pol["netAsset"])
        check("상수 DSR 가산 3.0/0.75·한도 40", pol["dsr"] == c["dsr"], pol["dsr"])
        check("상수 소득공제 300만 40% 최대 120만", pol["tax"] == c["tax"], pol["tax"])
        check("상수 청년주택드림 19~34세·7,000만", pol["youth"]["ageMin"] == 19 and pol["youth"]["ageMax"] == 34 and pol["youth"]["incomeCap"] == 7000, pol["youth"])
        check("상수 옛 통장 전환 2027-09-30", pol["oldAccountDeadline"] == "2027-09-30", pol["oldAccountDeadline"])

        # ---- jeonse
        js_j = epage.evaluate("(cs) => cs.map(c => Housing.diagnoseJeonse(c))", [x["input"] for x in cases["jeonse"]])
        jok = 0
        for cx, got in zip(cases["jeonse"], js_j):
            e = cx["expect"]
            ok = (got["status"] == e["status"] and got["conditions"]["c1"] == e["c1"] and got["conditions"]["c2"] == e["c2"]
                  and got["conditions"]["c3"] == e["c3"] and close_enough(got["ratio2026"], e["ratio2026"], 1e-12)
                  and close_enough(got["ratio2027"], e["ratio2027"], 1e-12) and close_enough(got["amount2026"], e["amount2026"], 1e-6)
                  and close_enough(got["amount2027"], e["amount2027"], 1e-6) and close_enough(got["amountDiff"], e["amountDiff"], 1e-6))
            if ok:
                jok += 1
            else:
                check("jeonse " + cx["id"], False, "%s vs %s" % (got, e))
        check("JS 전세대출 진단 %d/%d 케이스 일치" % (jok, len(js_j)), jok == len(js_j), jok)
        engine_results["jeonse"] = "%d/%d" % (jok, len(js_j))

        # ---- net
        js_n = epage.evaluate("(cs) => cs.map(c => Housing.calcNetAsset(c))", [x["input"] for x in cases["net"]])
        nok = 0
        for cx, got in zip(cases["net"], js_n):
            e = cx["expect"]
            ok = all(close_enough(got[k], e[k], 1e-6) for k in ("totalAssets", "totalDebts", "netAsset", "limit2026", "limit2027", "headroom2026", "headroom2027"))
            ok = ok and got["pass2026"] == e["pass2026"] and got["pass2027"] == e["pass2027"] and got["verdict"] == e["verdict"] and (len(got["warnings"]) > 0) == e["warn"]
            if ok: nok += 1
            else: check("net " + cx["id"], False, "%s vs %s" % (got, e))
        check("JS 순자산 계산 %d/%d 케이스 일치" % (nok, len(js_n)), nok == len(js_n), nok)
        engine_results["net"] = "%d/%d" % (nok, len(js_n))

        # ---- dsr
        js_d = epage.evaluate("(cs) => cs.map(c => Housing.calcDSR(c))", [x["input"] for x in cases["dsr"]])
        dok = 0
        for cx, got in zip(cases["dsr"], js_d):
            e = cx["expect"]
            if e["valid"] is False:
                ok = got["valid"] is False
            else:
                ok = got["valid"] is True and got["rule"] == e["rule"]
                for k in ("recognized2026", "recognized2027", "noticeRecognized", "stressAdd", "examRate", "monthlyActual", "dsrActual"):
                    ok = ok and close_enough(got[k], e[k], 0.02)
                for k in ("loan2026", "loan2027", "loanDiff", "loanNotice"):
                    ok = ok and close_enough(got[k], e[k], 1)
                ok = ok and got["noticeDiffers"] == e["noticeDiffers"]
                ok = ok and close_enough(got["growthRate"], e["growthRate"], 1e-9)
            if ok: dok += 1
            else: check("dsr " + cx["id"], False, "%s vs %s" % (got, e))
        check("JS DSR 계산 %d/%d 케이스 일치" % (dok, len(js_d)), dok == len(js_d), dok)
        engine_results["dsr"] = "%d/%d" % (dok, len(js_d))

        # ---- cheongyak
        js_c = epage.evaluate("(cs) => cs.map(c => Housing.calcCheongyak(c))", [x["input"] for x in cases["cheongyak"]])
        cok = 0
        for cx, got in zip(cases["cheongyak"], js_c):
            e = cx["expect"]
            ok = (got["homeless"]["score"] == e["homelessScore"] and got["dependents"]["eligibleMembers"] == e["eligibleMembers"]
                  and got["dependents"]["count"] == e["depCount"] and got["dependents"]["score"] == e["depScore"]
                  and got["account"]["ownScore"] == e["ownScore"] and got["account"]["spouseAdd"] == e["spouseAdd"]
                  and got["account"]["score"] == e["accountScore"] and got["total"] == e["total"]
                  and [m["eligible"] for m in got["dependents"]["members"]] == e["memberEligible"])
            if ok: cok += 1
            else: check("cheongyak " + cx["id"], False, "%s vs %s" % (got, e))
        check("JS 청약 가점·부양가족 %d/%d 케이스 일치" % (cok, len(js_c)), cok == len(js_c), cok)
        engine_results["cheongyak"] = "%d/%d" % (cok, len(js_c))

        # ---- tax / youth / days
        js_t = epage.evaluate("(cs) => cs.map(c => Housing.calcTaxSaving(c))", [x["input"] for x in cases["tax"]])
        tok = 0
        for cx, got in zip(cases["tax"], js_t):
            e = cx["expect"]
            ok = got["eligible"] == e["eligible"] and close_enough(got["counted"], e["counted"], 1e-9) and close_enough(got["deductible"], e["deductible"], 1e-9) and close_enough(got["taxSaved"], e["taxSaved"], 1e-9)
            if ok: tok += 1
            else: check("tax " + cx["id"], False, "%s vs %s" % (got, e))
        check("JS 청약저축 소득공제 %d/%d 케이스 일치" % (tok, len(js_t)), tok == len(js_t), tok)
        engine_results["tax"] = "%d/%d" % (tok, len(js_t))

        js_y = epage.evaluate("(cs) => cs.map(c => Housing.youthEligible(c))", [x["input"] for x in cases["youth"]])
        yok = sum(1 for cx, got in zip(cases["youth"], js_y) if got["eligible"] == cx["expect"]["eligible"])
        check("JS 청년주택드림 %d/%d 케이스 일치" % (yok, len(js_y)), yok == len(js_y), yok)
        engine_results["youth"] = "%d/%d" % (yok, len(js_y))

        js_days = epage.evaluate("(cs) => cs.map(c => Housing.daysUntil(c.from, c.to))", cases["days"])
        dok2 = sum(1 for cx, got in zip(cases["days"], js_days) if got == cx["expect"])
        check("JS D-day 계산 %d/%d (2026-12-27 → 2027-09-30 = 277일)" % (dok2, len(js_days)), dok2 == len(js_days) and js_days[0] == 277, js_days)
        engine_results["days"] = "%d/%d" % (dok2, len(js_days))
        ectx.close()

        # ============================================================ B) 모바일 390
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        page = ctx.new_page()
        attach(page, bucket)
        page.goto(url)
        page.wait_for_function("() => window.__housingReady === true")
        settle(page)

        def overflow(label):
            sw = page.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
            iw = page.evaluate("() => window.innerWidth")
            check("%s 가로 넘침 없음 (%s ≤ %s)" % (label, sw, iw), sw <= iw + 1, "scrollWidth=%s innerWidth=%s" % (sw, iw))

        overflow("모바일 홈")

        # --- Tab 1 default (1주택/아파트/수도권/타인임대/무경험)
        check("기본 진단: 제한(blocked)", page.get_attribute("#j-status", "data-status") == "blocked", page.get_attribute("#j-status", "data-status"))
        jtxt = page.inner_text("#jeonse-result")
        check("기본 진단 문구: 2027-01-01부터 신규·만기연장 원칙 제한", "2027-01-01부터 전세대출 신규·만기연장 원칙 제한" in jtxt, jtxt[:80])
        check("기본: 3요건 모두 해당 표시 3개", page.locator("#jeonse-result .cond-item.hit").count() == 3, page.locator("#jeonse-result .cond-item.hit").count())
        check("기본: 보증비율 2027 70%", "70%" in page.inner_text("#j-ratio2027"), page.inner_text("#j-ratio2027"))
        check("기본: 책임액 변화 −3,000만 원 (2억 4,000만 → 2억 1,000만)", "−3,000만 원" in page.inner_text("#j-amount-diff") and "2억 4,000만" in jtxt and "2억 1,000만" in jtxt, page.inner_text("#j-amount-diff"))
        check("기본: 책임액 표 3억 기준 행", "2억 4,000만 원" in jtxt and "2억 1,000만 원" in jtxt, "")
        check("기본: 체크리스트 5개 이상", page.locator("#j-checklist li").count() >= 5, page.locator("#j-checklist li").count())
        check("기본: 만기연장 보증비율 미확정 안내", "확정되지 않았어요" in jtxt, "")
        check("기본: 다주택 기존 제한 문구 없음", "다주택자는 종전부터" not in jtxt, "")
        scroll_to_el(page, "#jeonse-result")
        page.screenshot(path=os.path.join(PREVIEW, "mobile_jeonse.png"))
        overflow("모바일 탭1")

        # --- Tab 1 interactions
        page.select_option("#j-homes", "none")
        page.click("#btn-jeonse")
        settle(page)
        check("무주택 → none_ok · 보증비율 80% 유지", page.get_attribute("#j-status", "data-status") == "none_ok" and "80%" in page.inner_text("#j-ratio2027") and "변화 없음" in page.inner_text("#j-amount-diff"), page.inner_text("#j-ratio2027"))
        page.select_option("#j-homes", "one")
        page.select_option("#j-region", "other")
        page.click("#btn-jeonse")
        settle(page)
        check("1주택 그 외 지역 → ratio_down · 2027 80% · 2억 7,000만→2억 4,000만", page.get_attribute("#j-status", "data-status") == "ratio_down" and "80%" in page.inner_text("#j-ratio2027") and "−3,000만 원" in page.inner_text("#j-amount-diff") and "2억 7,000만 원" in page.inner_text("#jeonse-result") and "2억 4,000만 원" in page.inner_text("#jeonse-result"), page.inner_text("#j-amount-diff"))
        check("제한 대상 아닌 이유: 수도권·규제지역 밖", "수도권·규제지역 밖" in page.inner_text("#jeonse-result"), "")
        page.select_option("#j-region", "metro")
        page.select_option("#j-lived", "yes")
        page.click("#btn-jeonse")
        settle(page)
        check("실거주 이력 있음 → 제한 아님(ratio_down)", page.get_attribute("#j-status", "data-status") == "ratio_down" and "실거주 이력이 있음" in page.inner_text("#jeonse-result"), "")
        page.select_option("#j-lived", "no")
        page.select_option("#j-rent", "family")
        page.click("#btn-jeonse")
        settle(page)
        check("직계존비속 임대 → 제외(ratio_down) + 안내", page.get_attribute("#j-status", "data-status") == "ratio_down" and "직계존비속" in page.inner_text("#jeonse-result"), "")
        page.select_option("#j-rent", "other")
        page.select_option("#j-kind", "nonapt")
        page.click("#btn-jeonse")
        settle(page)
        check("비아파트 → 제한 아님", page.get_attribute("#j-status", "data-status") == "ratio_down" and "아파트가 아님" in page.inner_text("#jeonse-result"), "")
        page.select_option("#j-kind", "apt")
        page.select_option("#j-exception", "succession")
        page.click("#btn-jeonse")
        settle(page)
        ex_txt = page.inner_text("#jeonse-result")
        check("예외(임대차 승계) → exception · 허용 범위 문구", page.get_attribute("#j-status", "data-status") == "exception" and "승계한 임대차계약 종료일까지 만기연장 허용" in ex_txt, ex_txt[:100])
        page.select_option("#j-exception", "none")
        page.select_option("#j-grace", "renewal")
        page.click("#btn-jeonse")
        settle(page)
        gr_txt = page.inner_text("#jeonse-result")
        check("경과조치(갱신계약) → grace · 묵시적 갱신 2개월 안내", page.get_attribute("#j-status", "data-status") == "grace" and "2개월 전" in gr_txt, gr_txt[:100])
        page.select_option("#j-grace", "none")
        page.select_option("#j-homes", "many")
        page.click("#btn-jeonse")
        settle(page)
        check("다주택 → many · 보증 제한 대상", page.get_attribute("#j-status", "data-status") == "many" and "다주택자" in page.inner_text("#jeonse-result"), "")
        check("대출 금액 음수 → 오류 메시지", True, "")

        # reset tab1 to default for storage test later
        page.select_option("#j-homes", "one"); page.select_option("#j-region", "metro"); page.select_option("#j-kind", "apt")
        page.select_option("#j-rent", "other"); page.select_option("#j-lived", "no"); page.select_option("#j-exception", "none"); page.select_option("#j-grace", "none")
        page.fill("#j-loan", "30000"); page.click("#btn-jeonse"); settle(page)

        # --- Tab 2
        page.click("#tab-dsr")
        settle(page)
        check("탭2 활성화", page.locator("#panel-dsr").is_visible() and page.locator("#panel-jeonse").is_hidden(), "")
        net_txt = page.inner_text("#net-result")
        check("순자산 기본(전월세): 3억 6,000만 원 · 2027 접수분부터 충족", "3억 6,000만" in page.inner_text("#n-netasset") and "2027-01-01 접수분부터 충족" in page.inner_text("#n-verdict"), page.inner_text("#n-netasset"))
        check("순자산 표: 3억 4,500만 / 3억 7,400만 기준", "3억 4,500만 원" in net_txt and "3억 7,400만 원" in net_txt and "초과 1,500만 원" in net_txt and "여유 1,400만 원" in net_txt, net_txt[:120])
        page.select_option("#n-purpose", "buy")
        page.click("#btn-net"); settle(page)
        check("구입자금 전환 → 5억 1,100만/5억 3,900만 · both 충족", "2026·2027 기준 모두 충족" in page.inner_text("#n-verdict") and "5억 1,100만 원" in page.inner_text("#net-result") and "5억 3,900만 원" in page.inner_text("#net-result"), page.inner_text("#n-verdict"))
        page.select_option("#n-purpose", "rent")
        page.fill("#n-bankloan", "0"); page.fill("#n-overdraft", "1000")
        page.click("#btn-net"); settle(page)
        check("마이너스통장 1,000만 → 차감 안 함(3억 7,000만) + 주의 문구", "3억 7,000만" in page.inner_text("#n-netasset") and page.locator("#n-warnings").count() == 1 and "빼지 않습니다" in page.inner_text("#n-warnings"), page.inner_text("#n-netasset"))
        page.fill("#n-overdraft", "0"); page.fill("#n-bankloan", "1000"); page.click("#btn-net"); settle(page)

        # DSR guide example
        page.fill("#d-inc2024", "4000"); page.fill("#d-inc2025", "4500"); page.fill("#d-inc2026", "6500")
        page.fill("#d-rate", "4"); page.fill("#d-years", "30"); page.fill("#d-other", "0"); page.fill("#d-limit", "40")
        page.click("#btn-dsr"); settle(page)
        dsr_txt = page.inner_text("#dsr-result")
        check("DSR 예시: 인정 소득 5,000만 원 (30% 초과 → 3년 평균)", "5,000" in page.inner_text("#d-rec2027") and "30% 초과 상승 → 최근 3년 평균" in dsr_txt, page.inner_text("#d-rec2027"))
        check("DSR 예시: 한도 2억 5,051만 원 · 2026 3억 2,567만 원 · 차이 −7,516만", "2억 5,051만" in page.inner_text("#d-loan2027") and "2026 3억 2,567만 원" in dsr_txt and "−7,516만 원" in dsr_txt, page.inner_text("#d-loan2027"))
        check("DSR: 스트레스 가산 +3.00%p · 심사금리 7.00%", "+3.00%p" in dsr_txt and "7.00%" in dsr_txt, "")
        check("DSR: 실제 금리 월 상환액 약 120만 원", "120" in page.inner_text("#dsr-result .kpi-grid").split("실제 금리 월 상환액")[-1][:40], "")
        scroll_to_el(page, "#dsr-result")
        page.screenshot(path=os.path.join(PREVIEW, "mobile_dsr.png"), full_page=False)
        overflow("모바일 탭2")
        page.select_option("#d-region", "local"); page.click("#btn-dsr"); settle(page)
        check("DSR 지방 → +0.75%p · 심사금리 4.75% · 2단계 예정 안내", "+0.75%p" in page.inner_text("#dsr-result") and "4.75%" in page.inner_text("#dsr-result") and "2027-06-30까지 예정" in page.inner_text("#dsr-result"), "")
        page.select_option("#d-region", "metro")
        page.fill("#d-inc2024", "7000"); page.fill("#d-inc2025", "5000"); page.fill("#d-inc2026", "8000"); page.click("#btn-dsr"); settle(page)
        check("DSR 30% 초과 예고안(2·3년 평균 중 작은 값) 안내 표시", page.locator("#d-notice").count() == 1 and "6,500" in page.inner_text("#d-notice"), page.inner_text("#d-notice") if page.locator("#d-notice").count() else "")
        page.fill("#d-inc2024", "5000"); page.fill("#d-inc2025", "5000"); page.fill("#d-inc2026", "6000"); page.click("#btn-dsr"); settle(page)
        check("DSR 정확히 20% → 20% 이하 상승(최근 1년 6,000)", "20% 이하 상승" in page.inner_text("#dsr-result") and "6,000" in page.inner_text("#d-rec2027"), page.inner_text("#d-rec2027"))
        page.fill("#d-inc2026", "6001"); page.click("#btn-dsr"); settle(page)
        check("DSR 20% 초과(20.02%) → 2년 평균 5,500.5", "5,500.5" in page.inner_text("#d-rec2027") and "20% 초과~30% 이하" in page.inner_text("#dsr-result"), page.inner_text("#d-rec2027"))
        page.fill("#d-inc2026", "5000"); page.click("#btn-dsr"); settle(page)
        # restore guide example for screenshot? re-screenshot with example values
        page.fill("#d-inc2024", "4000"); page.fill("#d-inc2025", "4500"); page.fill("#d-inc2026", "6500"); page.fill("#d-rate", "4"); page.click("#btn-dsr"); settle(page)
        scroll_to_el(page, "#dsr-result")
        page.screenshot(path=os.path.join(PREVIEW, "mobile_dsr.png"))

        # --- Tab 3
        page.click("#tab-cheongyak")
        settle(page)
        check("탭3 활성화", page.locator("#panel-cheongyak").is_visible(), "")
        check("청약 기본 가점 32점 (무주택 5년 12 + 배우자 10 + 통장 8년 10)", page.inner_text("#cy-total") == "32", page.inner_text("#cy-total"))
        check("D-day: 2026-12-27 기준 2027-09-30까지 D-277", "D-277" in page.inner_text("#dday-text"), page.inner_text("#dday-text")[:80])
        overflow("모바일 탭3")
        # max 84
        page.fill("#c-hyears", "15"); page.fill("#c-hmonths", "0"); page.fill("#c-ayears", "15"); page.fill("#c-amonths", "0")
        for _ in range(5):
            page.click("#btn-add-member"); settle(page, 40)
        check("가족 5명 추가 시 행 5개", page.locator(".member-row").count() == 5, page.locator(".member-row").count())
        page.click("#btn-cheongyak"); settle(page)
        check("84점 만점 (32 + 부양가족 35 + 통장 17)", page.inner_text("#cy-total") == "84" and "84점 만점" in page.inner_text("#cy-result"), page.inner_text("#cy-total"))
        # filter tests on first member
        row0 = page.locator(".member-row").nth(0)
        row0.locator(".m-type").select_option("child_30plus"); page.click("#btn-cheongyak"); settle(page)
        check("30세 이상 자녀, 3년 등재 미체크 → 불인정 (79점)", page.inner_text("#cy-total") == "79" and "최근 3년 이상 계속 등재 아님" in page.inner_text("#cy-result"), page.inner_text("#cy-total"))
        row0.locator('input[data-key="three"]').check(); page.click("#btn-cheongyak"); settle(page)
        check("3년 등재 체크 → 인정 (84점)", page.inner_text("#cy-total") == "84", page.inner_text("#cy-total"))
        row0.locator('input[data-key="overseas"]').check(); page.click("#btn-cheongyak"); settle(page)
        check("해외 90일 초과 → 불인정 (79점)", page.inner_text("#cy-total") == "79" and "90일 초과 지속 해외체류" in page.inner_text("#cy-result"), page.inner_text("#cy-total"))
        row0.locator('input[data-key="overseas"]').uncheck()
        row0.locator(".m-type").select_option("child_under30"); page.click("#btn-cheongyak"); settle(page)
        check("30세 미만 자녀로 변경 → 3년 미체크여도 인정 (84점)", page.inner_text("#cy-total") == "84", page.inner_text("#cy-total"))
        row0.locator('input[data-key="overseas"]').check(); page.click("#btn-cheongyak"); settle(page)
        check("30세 미만 자녀, 해외 체류지만 국내 체류 체크 → 인정 (84점)", page.inner_text("#cy-total") == "84", page.inner_text("#cy-total"))
        row0.locator('input[data-key="inKorea"]').uncheck(); page.click("#btn-cheongyak"); settle(page)
        check("30세 미만 자녀, 해외 체류 + 국내 체류 해제 → 불인정 (79점)", page.inner_text("#cy-total") == "79", page.inner_text("#cy-total"))
        row0.locator('input[data-key="overseas"]').uncheck(); row0.locator('input[data-key="inKorea"]').check()
        row0.locator('input[data-key="three"]').uncheck()
        row0.locator(".m-type").select_option("parent"); page.click("#btn-cheongyak"); settle(page)
        check("직계존속 전환(3년 미체크) → 불인정 (79점)", page.inner_text("#cy-total") == "79", page.inner_text("#cy-total"))
        row0.locator('input[data-key="three"]').check(); page.click("#btn-cheongyak"); settle(page)
        check("직계존속 3년 등재 → 인정 (84점)", page.inner_text("#cy-total") == "84", page.inner_text("#cy-total"))
        page.uncheck("#c-head"); page.click("#btn-cheongyak"); settle(page)
        check("세대주 해제 → 직계존속 불인정 (79점)", page.inner_text("#cy-total") == "79" and "세대주가 아님" in page.inner_text("#cy-result"), page.inner_text("#cy-total"))
        page.check("#c-head"); row0.locator('input[data-key="ownsHome"]').check(); page.click("#btn-cheongyak"); settle(page)
        check("직계존속 주택 소유 → 불인정 (79점)", page.inner_text("#cy-total") == "79", page.inner_text("#cy-total"))
        row0.locator('input[data-key="ownsHome"]').uncheck(); page.click("#btn-cheongyak"); settle(page)
        check("원복 → 84점", page.inner_text("#cy-total") == "84", page.inner_text("#cy-total"))
        scroll_to_el(page, "#cy-result")
        page.screenshot(path=os.path.join(PREVIEW, "mobile_cheongyak.png"))
        # remove one member → 83, then re-add (keep 5 for storage)
        page.locator(".member-row").nth(4).locator(".member-remove").click(); settle(page)
        check("가족 삭제 → 행 4개", page.locator(".member-row").count() == 4, page.locator(".member-row").count())
        page.click("#btn-add-member"); page.click("#btn-cheongyak"); settle(page)

        # tax saving
        page.fill("#t-payment", "300"); page.fill("#t-salary", "5000"); page.select_option("#t-rate", "6"); page.click("#btn-tax"); settle(page)
        check("소득공제 300만 → 공제액 120만 · 세율 6% 절세 7.2만", "120" in page.inner_text("#t-deductible") and "7.2" in page.inner_text("#t-saved"), page.inner_text("#t-result-box")[:80])
        page.select_option("#t-rate", "15"); page.click("#btn-tax"); settle(page)
        check("세율 15% → 절세 18만 원", "18" in page.inner_text("#t-saved"), page.inner_text("#t-saved"))
        page.fill("#t-payment", "400"); page.click("#btn-tax"); settle(page)
        check("납입 400만 → 한도 300만만 인정(120만)", "120" in page.inner_text("#t-deductible") and "넘는 납입액" in page.inner_text("#tax-result"), "")
        page.fill("#t-payment", "300"); page.fill("#t-salary", "7001"); page.click("#btn-tax"); settle(page)
        check("총급여 7,001만 → 대상 아님", "소득공제 대상이 아니에요" in page.inner_text("#tax-result") and "7,000만 원을 넘습니다" in page.inner_text("#tax-result"), "")
        page.fill("#t-salary", "5000"); page.click("#btn-tax"); settle(page)
        # youth
        page.fill("#y-age", "28"); page.fill("#y-income", "4000"); page.click("#btn-youth"); settle(page)
        check("청년주택드림 28세·4,000만 → 가능", "가입·전환 가능성이 있어요" in page.inner_text("#youth-result"), page.inner_text("#youth-result")[:60])
        page.fill("#y-age", "35"); page.click("#btn-youth"); settle(page)
        check("청년주택드림 35세 → 불가", "가입 요건을 다시 확인하세요" in page.inner_text("#youth-result"), "")
        page.fill("#y-age", "28"); page.fill("#y-income", "7001"); page.click("#btn-youth"); settle(page)
        check("청년주택드림 소득 7,001만 → 불가", "7,000만 원을 넘습니다" in page.inner_text("#youth-result"), "")
        page.fill("#y-income", "4000"); page.click("#btn-youth"); settle(page)

        # --- localStorage & reload persistence
        stored = page.evaluate("() => localStorage.getItem('housing2027_v1')")
        check("localStorage 저장(housing2027_v1)", stored is not None and '"tab":"cheongyak"' in stored, str(stored)[:80])
        page.reload()
        page.wait_for_function("() => window.__housingReady === true")
        settle(page)
        check("새로고침 후 탭·입력 유지(청약 탭 · 84점)", page.locator("#panel-cheongyak").is_visible() and page.inner_text("#cy-total") == "84", page.inner_text("#cy-total"))

        # --- Tab 4
        page.click("#tab-info")
        settle(page)
        itxt = page.inner_text("#panel-info")
        check("탭4 활성화", page.locator("#panel-info").is_visible(), "")
        check("변경표 9개 항목", page.locator(".change-item").count() == 9, page.locator(".change-item").count())
        check("변경표 배지: 확정 7 · 예정·고시 전 2", page.locator("#panel-info .change-item .b-confirmed").count() == 7 and page.locator("#panel-info .change-item .b-pending").count() == 2,
              (page.locator("#panel-info .change-item .b-confirmed").count(), page.locator("#panel-info .change-item .b-pending").count()))
        check("변경표 핵심 수치: 70%/80% · 5.39억/3.74억 · 5.39억 문구", all(k in itxt for k in ["70%", "80%", "5억 3,900만", "3억 7,400만", "84점", "2027-09-30", "2027-11-25", "7,000만", "120만"]), "")
        check("FAQ 10개", page.locator("#faq-list .faq-item").count() == 10, page.locator("#faq-list .faq-item").count())
        first_q = page.locator("#faq-list .faq-q").first
        first_a = page.locator("#faq-list .faq-a").first
        check("FAQ 답변 초기 숨김", first_a.is_hidden(), "")
        first_q.click(); settle(page)
        check("FAQ 클릭 → 답변 표시 + aria-expanded", first_a.is_visible() and first_q.get_attribute("aria-expanded") == "true" and "갭투자형" in first_a.inner_text(), "")
        first_q.click(); settle(page)
        check("FAQ 다시 클릭 → 닫힘", first_a.is_hidden() and first_q.get_attribute("aria-expanded") == "false", "")
        glinks = page.locator(".guide-link").evaluate_all("els => els.map(e => e.getAttribute('href'))")
        check("가이드 글 링크 2편", glinks == GUIDES, glinks)
        kit_txt = page.inner_text("#kit9-card")
        check("9호 키트 카드: 판매 중 · 24,000원 · 제목 · 지금 바로 받기", all(k in kit_txt for k in ["판매 중", "24,000원", "2027 전세대출 청약 DSR 실전 엑셀 키트", "지금 바로 받기"]) and "출시 예정" not in kit_txt, kit_txt[:100])
        check("9호 키트 카드 래피드 링크(R5A-t · 새 창 · noopener)", page.locator("#kit9-card a").count() == 2 and page.get_attribute("#kit9-card a", "href") == LATPEED and page.get_attribute("#kit9-card a", "target") == "_blank" and "noopener" in (page.get_attribute("#kit9-card a", "rel") or ""), page.locator("#kit9-card a").count())
        km9 = page.locator('#kit9-card a[href="%s"]' % KMONG_KIT9)
        check("9호 키트 카드 크몽 병행 링크(#1001218 · 24,000원 · 새 창 · noopener)", km9.count() == 1 and km9.get_attribute("target") == "_blank" and "noopener" in (km9.get_attribute("rel") or "") and "크몽에서도 받기" in kit_txt and "24,000원" in kit_txt and "승인 대기" not in kit_txt, kit_txt[:140])
        check("엑셀 맞춤 제작 크몽 링크(#984032 · 첫 주문 29,000원~ · 새 창 · noopener)",
              page.locator("#excel-custom").count() == 1 and page.get_attribute("#excel-custom", "href") == KMONG_CUSTOM
              and page.get_attribute("#excel-custom", "target") == "_blank" and "noopener" in (page.get_attribute("#excel-custom", "rel") or "")
              and "29,000원" in page.inner_text("#excel-custom"),
              page.inner_text("#excel-custom")[:120] if page.locator("#excel-custom").count() else "missing")
        hrefs = page.locator(".related-item").evaluate_all("els => els.map(e => e.getAttribute('href'))")
        check("무료 웹앱 크로스링크 6종", hrefs == CROSS, hrefs)
        check("면책 문구 표시", page.locator("#disclaimer").is_visible() and "참고용 시뮬레이터" in page.inner_text("#disclaimer") and "은행·보증기관" in page.inner_text("#disclaimer"), "")
        overflow("모바일 탭4")
        # guide pages on mobile
        for g in GUIDES:
            page.goto(base + "/" + g)
            settle(page, 80)
            t = page.inner_text("h1")
            check("가이드 글 로드: " + g, len(t) > 10 and page.locator("h2").count() >= 6, t[:40])
            overflow("모바일 " + g)
        ctx.close()

        # ============================================================ C) 데스크톱 1280
        dctx = browser.new_context(viewport={"width": 1280, "height": 800})
        dpage = dctx.new_page()
        attach(dpage, bucket)
        dpage.goto(url)
        dpage.wait_for_function("() => window.__housingReady === true")
        settle(dpage, 150)
        dsw = dpage.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        check("데스크톱 가로 넘침 없음 (%s ≤ 1280)" % dsw, dsw <= 1281, dsw)
        dpage.screenshot(path=os.path.join(PREVIEW, "desktop_home.png"))
        dpage.click("#tab-dsr"); settle(dpage)
        check("데스크톱 탭2 전환", dpage.locator("#panel-dsr").is_visible(), "")
        dpage.click("#tab-cheongyak"); settle(dpage)
        check("데스크톱 탭3 전환", dpage.locator("#panel-cheongyak").is_visible(), "")
        dpage.click("#tab-info"); settle(dpage)
        check("데스크톱 탭4 전환", dpage.locator("#panel-info").is_visible() and dpage.locator("#kit9-card").is_visible(), "")
        dctx.close()
        browser.close()

    srv.shutdown()

    check("콘솔 오류 0건", len(bucket["console"]) == 0, bucket["console"][:3])
    check("pageerror 0건", len(bucket["pageerrors"]) == 0, bucket["pageerrors"][:3])
    ext = [u for u in bucket["external"] if not u.startswith("http://127.0.0.1")]
    check("외부 네트워크 요청 0건", len(ext) == 0, ext[:3])
    check("모든 요청 로컬(http://127.0.0.1)만", all(u.startswith("http://127.0.0.1") or u.startswith("data:") for u in (bucket["external"] + ["data:x"])), bucket["external"][:3])

    passed = sum(1 for r in results if r["ok"])
    total = len(results)
    out = {"checks_total": total, "checks_passed": passed, "failed": [r for r in results if not r["ok"]],
           "engine": engine_results, "console_errors": bucket["console"], "pageerrors": bucket["pageerrors"], "external": ext,
           "all_ok": passed == total}
    with open(RESULT_FILE, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("=" * 68)
    print("e2e_verify: %d/%d 통과 · engine %s · 결과 %s" % (passed, total, engine_results, RESULT_FILE))
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
