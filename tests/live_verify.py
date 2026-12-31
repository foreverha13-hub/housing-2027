#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
라이브 배포 검증 — https://foreverha13-hub.github.io/housing-2027/

- HTTP 200 (index.html · styles.css · app.js · robots.txt · sitemap.xml ·
  google275d23a89fcadc84.html · .nojekyll · 가이드 2편 · guide.css)
- 라이브 HTML: GSC 소유확인 메타·canonical·#kit9-card 래피드 R5A-t 링크 포함
- Playwright 모바일(390×844) · 데스크톱(1280×800): 4탭 · 전세대출 기본 진단(제한·70%·−3,000만) ·
  DSR 예시(한도 2억 5,051만) · 청약 84점 · #kit9-card 판매 카드(24,000원·지금 바로 받기 ·
  래피드 R5A-t 링크 클릭 대상 일치) · 외부 요청 0 · 콘솔/페이지 오류 0 · 가로 넘침 0
- 래피드 9호 R5A-t URL HTTP 200
- 스크린샷: live_mobile.png · live_mobile_kit.png

실행:
  LD_LIBRARY_PATH=/workspace/.syslibs/usr/lib/x86_64-linux-gnu:/workspace/.syslibs/lib/x86_64-linux-gnu \\
  PYTHONPATH=/workspace/.pylib python3 tests/live_verify.py
"""
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE = "https://foreverha13-hub.github.io/housing-2027/"
LATPEED = "https://www.latpeed.com/products/R5A-t"
KMONG_CUSTOM = "https://kmong.com/gig/984032"
KMONG_KIT9 = "https://kmong.com/gig/1001218"
GSC_META = "mv__CUnzqFUcFL1ciuEWTpu5w4YwCf8nHWPSEFSsvF4"
GSC_FILE = "google275d23a89fcadc84.html"
DISCLAIMER = "참고용 시뮬레이터"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  PASS  " if cond else "  FAIL  ") + name + ("  [OK]" if cond else "  → " + str(detail)[:400]))
    return bool(cond)


def http(url, ua=UA):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.geturl(), r.read()


def txt(page, sel):
    return page.inner_text(sel).strip()


def scroll_to(page, sel, extra=10):
    page.evaluate(
        "(a) => { const el = document.querySelector(a[0]); if (!el) return;"
        "const tabs = document.querySelector('.tabs'); const off = (tabs ? tabs.getBoundingClientRect().height : 0) + a[1];"
        "const y = el.getBoundingClientRect().top + window.pageYOffset - off;"
        "window.scrollTo({top: Math.max(0, y), left: 0, behavior: 'instant'}); }", [sel, extra])
    page.wait_for_timeout(250)


def attach(page, bucket):
    page.on("console", lambda m: bucket["console"].append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: bucket["pageerrors"].append(str(e)))
    page.on("request", lambda r: bucket["external"].append(r.url)
            if not (r.url.startswith(LIVE) or r.url.startswith("data:") or r.url.startswith("blob:")) else None)


def main():
    # 1) 정적 파일 HTTP 200
    for path in ["", "index.html", "styles.css", "app.js", "robots.txt", "sitemap.xml",
                 GSC_FILE, ".nojekyll", "guides/2027-jeonse-loan-changes.html",
                 "guides/2027-dsr-cheongyak-guide.html", "guides/guide.css"]:
        try:
            st, final, body = http(LIVE + path)
            ok = st == 200 and (len(body) > 0 or path == ".nojekyll")
            check("HTTP 200 %s%s" % (LIVE, path), ok, "%s %s" % (st, final))
        except Exception as e:  # noqa
            check("HTTP 200 %s%s" % (LIVE, path), False, e)

    try:
        st, final, body = http(LIVE)
        html = body.decode("utf-8", "ignore")
        check("라이브 HTML: title 2027 전세대출·청약·DSR 진단", "<title>2027 전세대출·청약·DSR 진단" in html, "")
        check("라이브 HTML: GSC 소유확인 메타", ('name="google-site-verification" content="%s"' % GSC_META) in html, "")
        check("라이브 HTML: canonical URL", '<link rel="canonical" href="%s">' % LIVE in html, "")
        check("라이브 HTML: #kit9-card 래피드 R5A-t 링크", ('href="%s"' % LATPEED) in html, "")
        check("라이브 HTML: #kit9-card 크몽 병행 #1001218 링크", ('href="%s"' % KMONG_KIT9) in html, "")
        check("라이브 HTML: 엑셀 맞춤 제작 크몽 #984032 링크", ('href="%s"' % KMONG_CUSTOM) in html, "")
        check("라이브 HTML: 면책 문구", DISCLAIMER in html, "")
    except Exception as e:  # noqa
        check("라이브 HTML 확인", False, e)

    try:
        st, final, body = http(LIVE + GSC_FILE)
        check("GSC 확인 파일 내용", st == 200 and ("google-site-verification: " + GSC_FILE) in body.decode("utf-8", "ignore"), body[:120])
    except Exception as e:  # noqa
        check("GSC 확인 파일 내용", False, e)

    try:
        st, final, body = http(LIVE + "sitemap.xml")
        sm = body.decode("utf-8", "ignore")
        check("사이트맵 URL 3개 포함", st == 200 and ("<loc>%s</loc>" % LIVE) in sm and sm.count("<url>") == 3, sm[:160])
    except Exception as e:  # noqa
        check("사이트맵 URL 포함", False, e)

    # 2) 래피드 9호 R5A-t HTTP 200
    try:
        st, final, body = http(LATPEED)
        check("래피드 9호 R5A-t HTTP 200", st == 200 and "2027 전세대출 청약 DSR 실전 엑셀 키트" in body.decode("utf-8", "ignore"), st)
    except Exception as e:  # noqa
        check("래피드 9호 R5A-t HTTP 200", False, e)

    # 3) Playwright 라이브
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # --- 모바일
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, has_touch=True, is_mobile=True)
        page = mctx.new_page()
        mb = {"console": [], "pageerrors": [], "external": []}
        attach(page, mb)
        page.goto(LIVE, wait_until="load")
        page.wait_for_function("() => window.__housingReady === true")
        page.wait_for_timeout(400)

        check("라이브 모바일: h1 제목", "전세대출" in txt(page, "h1") and "DSR" in txt(page, "h1"), txt(page, "h1").replace("\n", " "))
        check("라이브 모바일: 기본 전세대출 진단 = 제한(blocked)", page.get_attribute("#j-status", "data-status") == "blocked", page.get_attribute("#j-status", "data-status"))
        check("라이브 모바일: 보증비율 2027 70% · 책임액 −3,000만 원", "70%" in txt(page, "#j-ratio2027") and "−3,000만 원" in txt(page, "#j-amount-diff"), (txt(page, "#j-ratio2027"), txt(page, "#j-amount-diff")))
        scroll_to(page, "#jeonse-result")
        page.screenshot(path=os.path.join(BASE, "live_mobile.png"))

        # DSR 예시
        page.click("#tab-dsr"); page.wait_for_timeout(250)
        page.fill("#d-inc2024", "4000"); page.fill("#d-inc2025", "4500"); page.fill("#d-inc2026", "6500")
        page.fill("#d-rate", "4"); page.fill("#d-years", "30"); page.fill("#d-other", "0"); page.fill("#d-limit", "40")
        page.click("#btn-dsr"); page.wait_for_timeout(300)
        check("라이브 모바일: DSR 인정 소득 5,000 · 한도 2억 5,051만", "5,000" in txt(page, "#d-rec2027") and "2억 5,051만" in txt(page, "#d-loan2027"), (txt(page, "#d-rec2027"), txt(page, "#d-loan2027")))

        # 청약 84점
        page.click("#tab-cheongyak"); page.wait_for_timeout(250)
        page.fill("#c-hyears", "15"); page.fill("#c-hmonths", "0"); page.fill("#c-ayears", "15"); page.fill("#c-amonths", "0")
        for _ in range(5):
            page.click("#btn-add-member"); page.wait_for_timeout(40)
        page.click("#btn-cheongyak"); page.wait_for_timeout(300)
        check("라이브 모바일: 청약 가점 84점", txt(page, "#cy-total") == "84", txt(page, "#cy-total"))

        # 탭4 · 9호 키트 카드
        page.click("#tab-info"); page.wait_for_timeout(300)
        check("라이브 모바일: 변경표 9항목 · FAQ 10문", page.locator("#panel-info .change-item").count() == 9 and page.locator("#faq-list .faq-item").count() == 10, (page.locator("#panel-info .change-item").count(), page.locator("#faq-list .faq-item").count()))
        kit = txt(page, "#kit9-card")
        check("라이브 모바일: #kit9-card 판매 카드(24,000원·지금 바로 받기·판매 중)", "24,000원" in kit and "지금 바로 받기" in kit and "판매 중" in kit and "출시 예정" not in kit, kit.replace("\n", " | ")[:200])
        href = page.get_attribute("#kit9-card a", "href")
        check("라이브 모바일: #kit9-card 링크 클릭 대상 = R5A-t", href == LATPEED, href)
        check("라이브 모바일: #kit9-card 링크 target=_blank · rel noopener", page.get_attribute("#kit9-card a", "target") == "_blank" and "noopener" in (page.get_attribute("#kit9-card a", "rel") or ""), "")
        km9 = page.locator('#kit9-card a[href="%s"]' % KMONG_KIT9)
        check("라이브 모바일: #kit9-card 크몽 병행 버튼(#1001218 · 24,000원 · 새 창)", km9.count() == 1 and "24,000원" in kit and "크몽에서도 받기" in kit and km9.get_attribute("target") == "_blank" and "noopener" in (km9.get_attribute("rel") or ""), km9.count())
        check("라이브 모바일: 엑셀 맞춤 제작 크몽 #984032 · 첫 주문 29,000원~ · 새 창",
              page.locator("#excel-custom").count() == 1 and page.get_attribute("#excel-custom", "href") == KMONG_CUSTOM
              and page.get_attribute("#excel-custom", "target") == "_blank" and "noopener" in (page.get_attribute("#excel-custom", "rel") or "")
              and "29,000원" in txt(page, "#excel-custom"),
              txt(page, "#excel-custom")[:120] if page.locator("#excel-custom").count() else "missing")
        check("라이브 모바일: 면책 문구 상시 표시", DISCLAIMER in txt(page, "#disclaimer"), txt(page, "#disclaimer")[:80])
        scroll_to(page, "#kit9-card")
        page.screenshot(path=os.path.join(BASE, "live_mobile_kit.png"))

        sw = page.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        iw = page.evaluate("() => window.innerWidth")
        check("라이브 모바일: 가로 넘침 없음", sw <= iw + 1, "sw=%s iw=%s" % (sw, iw))
        check("라이브 모바일: 콘솔 오류 0", len(mb["console"]) == 0, mb["console"][:3])
        check("라이브 모바일: pageerror 0", len(mb["pageerrors"]) == 0, mb["pageerrors"][:3])
        check("라이브 모바일: 외부 요청 0", len(mb["external"]) == 0, mb["external"][:3])
        mctx.close()

        # --- 데스크톱
        dctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        dp = dctx.new_page()
        db = {"console": [], "pageerrors": [], "external": []}
        attach(dp, db)
        dp.goto(LIVE, wait_until="load")
        dp.wait_for_function("() => window.__housingReady === true")
        dp.wait_for_timeout(400)
        check("라이브 데스크톱: 기본 진단 제한(blocked)", dp.get_attribute("#j-status", "data-status") == "blocked", "")
        dp.click("#tab-info"); dp.wait_for_timeout(250)
        check("라이브 데스크톱: #kit9-card 링크 R5A-t", dp.get_attribute("#kit9-card a", "href") == LATPEED, dp.get_attribute("#kit9-card a", "href"))
        check("라이브 데스크톱: #kit9-card 크몽 병행 링크 #1001218", dp.locator('#kit9-card a[href="%s"]' % KMONG_KIT9).count() == 1, "")
        check("라이브 데스크톱: 엑셀 맞춤 제작 크몽 #984032 링크", dp.locator("#excel-custom").count() == 1 and dp.get_attribute("#excel-custom", "href") == KMONG_CUSTOM, dp.get_attribute("#excel-custom", "href") if dp.locator("#excel-custom").count() else "missing")
        sw = dp.evaluate("() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        iw = dp.evaluate("() => window.innerWidth")
        check("라이브 데스크톱: 가로 넘침 없음", sw <= iw + 1, "sw=%s iw=%s" % (sw, iw))
        check("라이브 데스크톱: 콘솔 오류 0", len(db["console"]) == 0, db["console"][:3])
        check("라이브 데스크톱: pageerror 0", len(db["pageerrors"]) == 0, db["pageerrors"][:3])
        check("라이브 데스크톱: 외부 요청 0", len(db["external"]) == 0, db["external"][:3])
        dctx.close()
        browser.close()

    passed = sum(1 for _, ok, _ in results if ok)
    print("\n=== 라이브 결과: %d / %d 통과 ===" % (passed, len(results)))
    if passed != len(results):
        sys.exit(1)


if __name__ == "__main__":
    main()
