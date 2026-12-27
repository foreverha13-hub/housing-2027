#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2027 전세대출·청약·DSR 진단 — Python 독립 검산 (경계값 전수)

1) 정책 상수 확인 (보증비율 80/70·90/80, 순자산 51,100/53,900·34,500/37,400 만 원,
   DSR 20/30% 룰·스트레스 가산 3.0/0.75%p, 소득공제 300만 40%=120만, 청년 7,000만)
2) 전세대출 3요건 조합(2×2×2×3×3…), 예외 5, 경과조치 2, 보증비율·책임액
3) 순자산 경계(정확히 기준과 같은 금액, 1만 원 초과), 마이너스통장 주의
4) DSR 인정 소득(감소·20%·20% 초과·30%·30% 초과·예고안 작은 값)과 원리금균등 한도
5) 청약 가점 84점 경계(무주택 0/1/15년, 통장 0.5/1/15년, 배우자 3점 상한, 부양가족 0~7명)
   + 부양가족 실거주·3년·해외 90일 필터
6) 청약저축 소득공제·청년주택드림·D-day

출력: tests/verify_housing_result.json  (E2E가 같은 케이스를 JS 엔진에 넣어 대조)
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "verify_housing_result.json")

AS_OF = "2026-12-27"

CONSTANTS = {
    "asOf": "2026-12-27",
    "guarantee": {
        "none2026": {"metro": 0.80, "other": 0.90},
        "none2027": {"metro": 0.80, "other": 0.90},
        "one2026": {"metro": 0.80, "other": 0.90},
        "one2027": {"metro": 0.70, "other": 0.80},
    },
    "netAsset": {"buy2026": 51100, "buy2027": 53900, "rent2026": 34500, "rent2027": 37400},
    "dsr": {"metroAdd": 3.0, "localAdd": 0.75, "defaultLimit": 40},
    "tax": {"payCap": 300, "rate": 0.40, "salaryCap": 7000, "maxDeduct": 120},
    "youth": {"ageMin": 19, "ageMax": 34, "incomeCap": 7000},
    "oldAccountDeadline": "2027-09-30",
    "cheongyakMax": 84,
}

EXCEPTION_CODES = ["legal", "succession", "deposit", "moveout", "committee"]


# ------------------------------------------------------------------ reference
def diagnose_jeonse(i):
    homes = i.get("homes", "none")
    kind = i.get("kind", "apt")
    region = i.get("region", "metro")
    rent = i.get("rent", "none")
    lived = i.get("lived", "yes")
    exception = i.get("exception", "none")
    grace = i.get("grace", "none")
    loan = max(0, i.get("loan", 30000))
    metro = region == "metro"

    c1 = homes == "one" and kind == "apt" and metro
    c2 = homes == "one" and rent == "other"
    c3 = homes == "one" and lived == "no"
    all3 = homes == "one" and c1 and c2 and c3

    r26 = r27 = None
    if homes == "none":
        r26 = 0.80 if metro else 0.90
        r27 = r26
    elif homes == "one":
        r26 = 0.80 if metro else 0.90
        r27 = 0.70 if metro else 0.80
    a26 = None if r26 is None else int(round(loan * r26))
    a27 = None if r27 is None else int(round(loan * r27))

    if homes == "many":
        status = "many"
    elif all3:
        if exception != "none":
            status = "exception"
        elif grace != "none":
            status = "grace"
        else:
            status = "blocked"
    elif homes == "one":
        status = "ratio_down"
    else:
        status = "none_ok"
    return {
        "status": status, "c1": c1, "c2": c2, "c3": c3, "all": all3,
        "ratio2026": r26, "ratio2027": r27,
        "amount2026": a26, "amount2027": a27,
        "amountDiff": None if a26 is None else a26 - a27,
    }


def calc_net_asset(i):
    a = i.get("assets", {})
    d = i.get("debts", {})
    g = i.get("ignored", {})
    total_a = sum(a.get(k, 0) for k in ("realEstate", "deposit", "presale", "car", "demandDeposit", "financial", "other"))
    total_d = sum(d.get(k, 0) for k in ("bankLoan", "publicLoan", "shopDeposit"))
    net = total_a - total_d
    purpose = i.get("purpose", "rent")
    l26 = 51100 if purpose == "buy" else 34500
    l27 = 53900 if purpose == "buy" else 37400
    p26 = net <= l26
    p27 = net <= l27
    verdict = "both" if p26 else ("only2027" if p27 else "fail")
    warn = (g.get("overdraft", 0) > 0) or (g.get("privateLoan", 0) > 0)
    return {
        "totalAssets": total_a, "totalDebts": total_d, "netAsset": net,
        "limit2026": l26, "limit2027": l27, "pass2026": p26, "pass2027": p27,
        "verdict": verdict, "headroom2026": l26 - net, "headroom2027": l27 - net,
        "warn": warn,
    }


def calc_dsr(i):
    i24 = max(0, i.get("income2024", 0))
    i25 = max(0, i.get("income2025", 0))
    i26 = max(0, i.get("income2026", 0))
    region = i.get("region", "metro")
    rate = max(0, i.get("rate", 4.5))
    years = max(1, i.get("years", 30))
    other = max(0, i.get("otherAnnual", 0))
    limit = i.get("dsrLimit", 40)
    valid = i26 > 0 and 0 < limit <= 100 and other <= i26 * limit / 100.0

    growth = None
    avg2 = avg3 = None
    if i25 <= 0:
        rule, rec = "nobase", i26
    else:
        growth = (i26 - i25) / i25
        avg2 = (i25 + i26) / 2.0
        avg3 = (i24 + i25 + i26) / 3.0 if i24 > 0 else None
        if i26 < i25:
            rule, rec = "decrease", i26
        elif growth <= 0.20 + 1e-12:
            rule, rec = "le20", i26
        elif growth <= 0.30 + 1e-12:
            rule, rec = "le30", avg2
        else:
            rule = "gt30"
            rec = avg3 if avg3 is not None else avg2
    notice_rec = min(avg2, avg3) if (rule == "gt30" and avg2 is not None and avg3 is not None) else rec
    add = 0.75 if region == "local" else 3.0
    exam = rate + add

    def max_loan(income):
        cap = income * limit / 100.0 - other
        if cap <= 0:
            return 0
        n = int(round(years * 12))
        r = exam / 100.0 / 12.0
        p = (cap / 12.0) * n if r <= 0 else (cap / 12.0) * (1 - (1 + r) ** -n) / r
        return int(round(p))

    if not valid:
        return {"valid": False}
    loan26 = max_loan(i26)
    loan27 = max_loan(rec)
    loan_notice = max_loan(notice_rec)
    monthly = 0.0
    if loan27 > 0:
        n = int(round(years * 12))
        r = rate / 100.0 / 12.0
        monthly = loan27 / n if r <= 0 else loan27 * r / (1 - (1 + r) ** -n)
    dsr_actual = (monthly * 12 / rec * 100.0) if rec > 0 else 0.0
    return {
        "valid": True, "rule": rule, "growthRate": growth,
        "recognized2026": i26, "recognized2027": rec, "noticeRecognized": notice_rec,
        "noticeDiffers": notice_rec < rec - 1e-9,
        "stressAdd": add, "examRate": exam,
        "loan2026": loan26, "loan2027": loan27, "loanDiff": loan26 - loan27, "loanNotice": loan_notice,
        "monthlyActual": monthly, "dsrActual": dsr_actual,
    }


MEMBER_LABEL = {"child_under30": "미혼 자녀(30세 미만)", "child_30plus": "미혼 자녀(30세 이상)", "parent": "직계존속(부모·조부모)"}


def eval_member(m, head):
    t = m.get("type", "child_under30")
    reasons = []
    if t == "child_under30":
        if not m.get("listed"): reasons.append("listed")
        if not m.get("cohabit"): reasons.append("cohabit")
        if m.get("overseas") and not m.get("inKorea", True): reasons.append("overseas")
    elif t == "child_30plus":
        if not m.get("listed"): reasons.append("listed")
        if not m.get("cohabit"): reasons.append("cohabit")
        if not m.get("three"): reasons.append("three")
        if m.get("overseas"): reasons.append("overseas")
    else:
        if not head: reasons.append("head")
        if not m.get("listed"): reasons.append("listed")
        if not m.get("cohabit"): reasons.append("cohabit")
        if not m.get("three"): reasons.append("three")
        if m.get("overseas"): reasons.append("overseas")
        if m.get("ownsHome"): reasons.append("ownsHome")
    return {"type": t, "eligible": len(reasons) == 0, "reasons": reasons}


def calc_cheongyak(i):
    hy = int(i.get("homelessYears", 0))
    hm = int(i.get("homelessMonths", 0))
    if i.get("under30Unmarried"):
        homeless = 0
    else:
        y = hy + hm // 12
        homeless = 2 if y < 1 else min(32, 2 + 2 * y)
    ev = [eval_member(m, bool(i.get("applicantHead"))) for m in i.get("members", [])]
    eligible = sum(1 for e in ev if e["eligible"])
    count = (1 if i.get("spouse") else 0) + eligible
    dep_score = min(35, 5 + 5 * count)

    ay, am = int(i.get("accountYears", 0)), int(i.get("accountMonths", 0))
    tm = ay * 12 + am
    if tm < 6:
        own = 1
    elif tm < 12:
        own = 2
    else:
        fy = tm // 12
        own = 17 if fy >= 15 else min(17, 2 + fy)
    sy, sm = int(i.get("spouseYears", 0)), int(i.get("spouseMonths", 0))
    smm = sy * 12 + sm
    add = 0
    if i.get("spouse") and smm > 0:
        half = smm // 2
        add = 1 if half < 6 else (2 if half < 12 else 3)
    acc = min(17, own + add)
    return {
        "homelessScore": homeless, "eligibleMembers": eligible, "depCount": count, "depScore": dep_score,
        "ownScore": own, "spouseAdd": add, "accountScore": acc,
        "total": homeless + dep_score + acc,
        "memberEligible": [e["eligible"] for e in ev],
    }


def calc_tax(i):
    pay = max(0, i.get("annualPayment", 0))
    salary = max(0, i.get("salary", 0))
    rate = i.get("taxRate", 15)
    eligible = i.get("isWorker", True) and i.get("noHome", True) and salary <= 7000
    counted = min(pay, 300)
    ded = round(counted * 0.40 * 100) / 100.0 if eligible else 0
    saved = round(ded * rate) / 100.0
    return {"eligible": eligible, "counted": counted, "deductible": ded, "taxSaved": saved}


def youth(i):
    age = i.get("age", 0)
    income = max(0, i.get("income", 0))
    ok = 19 <= age <= 34 and income <= 7000 and i.get("noHome", True)
    return {"eligible": ok}


def days_until(a, b):
    import datetime as dt
    da = dt.date(*[int(x) for x in a.split("-")])
    db = dt.date(*[int(x) for x in b.split("-")])
    return (db - da).days


# ------------------------------------------------------------------ cases
JEONSE_CASES = []


def add_j(cid, inp, hard=None):
    exp = diagnose_jeonse(inp)
    if hard:
        for k, v in hard.items():
            assert exp[k] == v, "reference mismatch %s.%s: %s != %s" % (cid, k, exp[k], v)
    JEONSE_CASES.append({"id": cid, "input": inp, "expect": exp})


def build_cases():
    base = {"homes": "one", "kind": "apt", "region": "metro", "rent": "other", "lived": "no", "exception": "none", "grace": "none", "loan": 30000}
    add_j("blocked_300m", dict(base), {"status": "blocked", "c1": True, "c2": True, "c3": True, "ratio2026": 0.80, "ratio2027": 0.70, "amount2026": 24000, "amount2027": 21000, "amountDiff": 3000})
    add_j("blocked_500m", dict(base, loan=50000), {"status": "blocked", "amount2026": 40000, "amount2027": 35000, "amountDiff": 5000})
    for code in EXCEPTION_CODES:
        add_j("exception_" + code, dict(base, exception=code), {"status": "exception"})
    add_j("grace_renewal", dict(base, grace="renewal"), {"status": "grace"})
    add_j("grace_new", dict(base, grace="new"), {"status": "grace"})
    add_j("grace_and_exception", dict(base, grace="renewal", exception="legal"), {"status": "exception"})
    add_j("family_rent", dict(base, rent="family"), {"status": "ratio_down", "c2": False, "ratio2027": 0.70})
    add_j("no_rent", dict(base, rent="none"), {"status": "ratio_down", "c2": False})
    add_j("lived_yes", dict(base, lived="yes"), {"status": "ratio_down", "c3": False})
    add_j("nonapt", dict(base, kind="nonapt"), {"status": "ratio_down", "c1": False, "c2": True, "c3": True})
    add_j("other_region_one", dict(base, region="other"), {"status": "ratio_down", "ratio2026": 0.90, "ratio2027": 0.80, "amount2026": 27000, "amount2027": 24000, "amountDiff": 3000})
    add_j("none_metro", dict(base, homes="none"), {"status": "none_ok", "ratio2026": 0.80, "ratio2027": 0.80, "amount2026": 24000, "amount2027": 24000, "amountDiff": 0})
    add_j("none_other", dict(base, homes="none", region="other"), {"status": "none_ok", "ratio2026": 0.90, "ratio2027": 0.90, "amount2027": 27000, "amountDiff": 0})
    add_j("many", dict(base, homes="many"), {"status": "many", "ratio2026": None, "ratio2027": None, "amountDiff": None})
    # 3요건 전수: homes(one) × kind(2) × region(2) × rent(3) × lived(2) = 24
    for kind in ("apt", "nonapt"):
        for region in ("metro", "other"):
            for rent in ("other", "family", "none"):
                for lived in ("no", "yes"):
                    inp = dict(base, kind=kind, region=region, rent=rent, lived=lived)
                    exp = diagnose_jeonse(inp)
                    want_block = (kind == "apt" and region == "metro" and rent == "other" and lived == "no")
                    assert (exp["status"] == "blocked") == want_block, (kind, region, rent, lived, exp["status"])
                    add_j("matrix_%s_%s_%s_%s" % (kind, region, rent, lived), inp)

    # ---- 순자산
    net_cases = []

    def add_n(cid, inp, hard=None):
        exp = calc_net_asset(inp)
        if hard:
            for k, v in hard.items():
                assert exp[k] == v, "net ref mismatch %s.%s: %s != %s" % (cid, k, exp[k], v)
        net_cases.append({"id": cid, "input": inp, "expect": exp})

    A = {"realEstate": 0, "deposit": 25000, "presale": 0, "car": 1500, "demandDeposit": 0, "financial": 10000, "other": 0}
    D = {"bankLoan": 1000, "publicLoan": 0, "shopDeposit": 0}
    add_n("rent_35500", {"purpose": "rent", "assets": A, "debts": D, "ignored": {}}, {"netAsset": 35500, "verdict": "only2027", "headroom2026": -1000, "headroom2027": 1900, "warn": False})
    add_n("rent_overdraft_36500", {"purpose": "rent", "assets": A, "debts": {"bankLoan": 0, "publicLoan": 0, "shopDeposit": 0}, "ignored": {"overdraft": 1000}}, {"netAsset": 36500, "verdict": "only2027", "headroom2027": 900, "warn": True})
    add_n("buy_52000", {"purpose": "buy", "assets": {"realEstate": 52000}, "debts": {}, "ignored": {}}, {"verdict": "only2027", "limit2026": 51100, "limit2027": 53900})
    add_n("buy_53900_boundary", {"purpose": "buy", "assets": {"realEstate": 53900}, "debts": {}, "ignored": {}}, {"verdict": "only2027", "pass2027": True, "headroom2027": 0})
    add_n("buy_53901", {"purpose": "buy", "assets": {"realEstate": 53901}, "debts": {}, "ignored": {}}, {"verdict": "fail", "pass2027": False, "headroom2027": -1})
    add_n("rent_37400_boundary", {"purpose": "rent", "assets": {"deposit": 37400}, "debts": {}, "ignored": {}}, {"verdict": "only2027", "pass2027": True})
    add_n("rent_37401", {"purpose": "rent", "assets": {"deposit": 37401}, "debts": {}, "ignored": {}}, {"verdict": "fail"})
    add_n("rent_34500_boundary", {"purpose": "rent", "assets": {"deposit": 34500}, "debts": {}, "ignored": {}}, {"verdict": "both"})
    add_n("negative_net", {"purpose": "rent", "assets": {"deposit": 1000}, "debts": {"bankLoan": 5000}, "ignored": {}}, {"netAsset": -4000, "verdict": "both"})
    add_n("mixed_assets", {"purpose": "buy", "assets": {"realEstate": 30000, "deposit": 5000, "presale": 2000, "car": 2000, "demandDeposit": 500, "financial": 3000, "other": 100}, "debts": {"bankLoan": 2000, "publicLoan": 300, "shopDeposit": 400}, "ignored": {"privateLoan": 777}}, {"totalAssets": 42600, "totalDebts": 2700, "netAsset": 39900, "warn": True})

    # ---- DSR
    dsr_cases = []

    def add_d(cid, inp, hard=None):
        exp = calc_dsr(inp)
        if hard:
            for k, v in hard.items():
                if isinstance(v, float):
                    assert abs(exp[k] - v) < 0.02, "dsr ref mismatch %s.%s: %s != %s" % (cid, k, exp[k], v)
                else:
                    assert exp[k] == v, "dsr ref mismatch %s.%s: %s != %s" % (cid, k, exp[k], v)
        dsr_cases.append({"id": cid, "input": inp, "expect": exp})

    d0 = {"income2024": 4000, "income2025": 4500, "income2026": 6500, "region": "metro", "rate": 4.0, "years": 30, "otherAnnual": 0, "dsrLimit": 40}
    add_d("guide_example_metro", dict(d0), {"valid": True, "rule": "gt30", "recognized2027": 5000.0, "noticeRecognized": 5000.0, "examRate": 7.0, "loan2026": 32567, "loan2027": 25051, "loanDiff": 7516, "noticeDiffers": False})
    add_d("guide_example_local", dict(d0, region="local"), {"examRate": 4.75, "stressAdd": 0.75, "loan2026": 41535, "loan2027": 31950, "loanDiff": 9585})
    add_d("flat", {"income2024": 5000, "income2025": 5000, "income2026": 5000, "region": "metro", "rate": 4.0, "years": 30, "otherAnnual": 0, "dsrLimit": 40}, {"rule": "le20", "recognized2027": 5000.0, "loanDiff": 0})
    add_d("exact_20pct", {"income2024": 5000, "income2025": 5000, "income2026": 6000, "region": "metro", "rate": 4.0, "years": 30, "otherAnnual": 0, "dsrLimit": 40}, {"rule": "le20", "recognized2027": 6000.0})
    add_d("over_20pct", {"income2024": 5000, "income2025": 5000, "income2026": 6001, "region": "metro", "rate": 4.0, "years": 30, "otherAnnual": 0, "dsrLimit": 40}, {"rule": "le30", "recognized2027": 5500.5})
    add_d("exact_30pct", {"income2024": 5000, "income2025": 5000, "income2026": 6500, "region": "metro", "rate": 4.0, "years": 30, "otherAnnual": 0, "dsrLimit": 40}, {"rule": "le30", "recognized2027": 5750.0})
    add_d("over_30pct_notice_same", {"income2024": 4000, "income2025": 5000, "income2026": 6501, "region": "metro", "rate": 4.0, "years": 30, "otherAnnual": 0, "dsrLimit": 40}, {"rule": "gt30", "recognized2027": 5167.0, "noticeRecognized": 5167.0, "noticeDiffers": False})
    add_d("over_30pct_notice_smaller", {"income2024": 7000, "income2025": 5000, "income2026": 8000, "region": "metro", "rate": 4.0, "years": 30, "otherAnnual": 0, "dsrLimit": 40}, {"rule": "gt30", "recognized2027": 6666.666666666667, "noticeRecognized": 6500.0, "noticeDiffers": True, "loanNotice": 32567})
    add_d("decrease", {"income2024": 6000, "income2025": 6000, "income2026": 5000, "region": "metro", "rate": 4.0, "years": 30, "otherAnnual": 0, "dsrLimit": 40}, {"rule": "decrease", "recognized2027": 5000.0, "loanDiff": 0})
    add_d("with_other_annual", {"income2024": 5000, "income2025": 5000, "income2026": 5000, "region": "metro", "rate": 4.0, "years": 30, "otherAnnual": 600, "dsrLimit": 40}, None)
    add_d("limit_30_other_200", {"income2024": 5000, "income2025": 5000, "income2026": 5000, "region": "local", "rate": 4.5, "years": 20, "otherAnnual": 200, "dsrLimit": 30}, None)
    add_d("zero_rate", {"income2024": 5000, "income2025": 5000, "income2026": 5000, "region": "metro", "rate": 0, "years": 10, "otherAnnual": 0, "dsrLimit": 40}, {"examRate": 3.0})
    add_d("invalid_zero_income", {"income2024": 0, "income2025": 0, "income2026": 0, "region": "metro", "rate": 4, "years": 30, "otherAnnual": 0, "dsrLimit": 40}, {"valid": False})
    add_d("invalid_other_too_big", {"income2024": 5000, "income2025": 5000, "income2026": 5000, "region": "metro", "rate": 4, "years": 30, "otherAnnual": 2500, "dsrLimit": 40}, {"valid": False})
    add_d("no_base_income", {"income2024": 0, "income2025": 0, "income2026": 5000, "region": "metro", "rate": 4, "years": 30, "otherAnnual": 0, "dsrLimit": 40}, {"rule": "nobase", "recognized2027": 5000.0})
    # 2026 한도 32,567만 원 고정 검산 (DSR 40%, 7.0%, 30년 → 6,500만 × 40% = 2,600만/년)
    assert calc_dsr(dict(d0, income2026=6500))["loan2026"] == 32567

    # ---- 청약 가점
    cy_cases = []

    def add_c(cid, inp, hard=None):
        exp = calc_cheongyak(inp)
        if hard:
            for k, v in hard.items():
                assert exp[k] == v, "cy ref mismatch %s.%s: %s != %s" % (cid, k, exp[k], v)
        cy_cases.append({"id": cid, "input": inp, "expect": exp})

    cbase = {"homelessYears": 5, "homelessMonths": 0, "under30Unmarried": False, "spouse": True, "applicantHead": True,
             "accountYears": 8, "accountMonths": 0, "spouseYears": 0, "spouseMonths": 0, "members": []}
    add_c("default_32", dict(cbase), {"homelessScore": 12, "depScore": 10, "ownScore": 10, "accountScore": 10, "total": 32})
    add_c("under30_zero", dict(cbase, under30Unmarried=True), {"homelessScore": 0, "total": 20})
    add_c("homeless_0y11m", dict(cbase, homelessYears=0, homelessMonths=11), {"homelessScore": 2})
    add_c("homeless_1y0m", dict(cbase, homelessYears=1, homelessMonths=0), {"homelessScore": 4})
    add_c("homeless_14y11m", dict(cbase, homelessYears=14, homelessMonths=11), {"homelessScore": 30})
    add_c("homeless_15y", dict(cbase, homelessYears=15, homelessMonths=0), {"homelessScore": 32})
    add_c("homeless_30y_cap", dict(cbase, homelessYears=30), {"homelessScore": 32})
    add_c("account_0y5m", dict(cbase, accountYears=0, accountMonths=5), {"ownScore": 1, "accountScore": 1})
    add_c("account_0y6m", dict(cbase, accountYears=0, accountMonths=6), {"ownScore": 2, "accountScore": 2})
    add_c("account_1y0m", dict(cbase, accountYears=1, accountMonths=0), {"ownScore": 3, "accountScore": 3})
    add_c("account_14y", dict(cbase, accountYears=14, accountMonths=0), {"ownScore": 16})
    add_c("account_15y", dict(cbase, accountYears=15, accountMonths=0), {"ownScore": 17})
    add_c("account_24y_cap", dict(cbase, accountYears=24), {"ownScore": 17})
    add_c("spouse_half_1y", dict(cbase, spouseYears=1, spouseMonths=0), {"spouseAdd": 2, "accountScore": 12})
    add_c("spouse_half_11m", dict(cbase, spouseYears=0, spouseMonths=11), {"spouseAdd": 1, "accountScore": 11})
    add_c("spouse_half_2y", dict(cbase, spouseYears=2, spouseMonths=0), {"spouseAdd": 3, "accountScore": 13})
    add_c("spouse_cap_17", dict(cbase, accountYears=15, spouseYears=5), {"spouseAdd": 3, "accountScore": 17})
    add_c("no_spouse_no_members", dict(cbase, spouse=False), {"depCount": 0, "depScore": 5, "total": 27})
    add_c("dep_5_people", dict(cbase, members=[{"type": "child_under30", "listed": True, "cohabit": True}] * 4), {"eligibleMembers": 4, "depCount": 5, "depScore": 30})
    add_c("dep_6_people", dict(cbase, members=[{"type": "child_under30", "listed": True, "cohabit": True}] * 5), {"depCount": 6, "depScore": 35})
    add_c("dep_7_people_cap", dict(cbase, members=[{"type": "child_under30", "listed": True, "cohabit": True}] * 6), {"depCount": 7, "depScore": 35})
    add_c("max_84", {"homelessYears": 15, "homelessMonths": 0, "under30Unmarried": False, "spouse": True, "applicantHead": True,
                     "accountYears": 15, "accountMonths": 0, "spouseYears": 0, "spouseMonths": 0,
                     "members": [{"type": "child_under30", "listed": True, "cohabit": True}] * 5},
          {"homelessScore": 32, "depScore": 35, "accountScore": 17, "total": 84})
    # 부양가족 필터
    add_c("child_under30_ok", dict(cbase, spouse=False, members=[{"type": "child_under30", "listed": True, "cohabit": True, "overseas": False}]), {"eligibleMembers": 1, "depCount": 1, "depScore": 10})
    add_c("child_under30_overseas_inkorea", dict(cbase, spouse=False, members=[{"type": "child_under30", "listed": True, "cohabit": True, "overseas": True, "inKorea": True}]), {"eligibleMembers": 1})
    add_c("child_under30_overseas_notinkorea", dict(cbase, spouse=False, members=[{"type": "child_under30", "listed": True, "cohabit": True, "overseas": True, "inKorea": False}]), {"eligibleMembers": 0, "depScore": 5})
    add_c("child_30plus_1y_not_three", dict(cbase, spouse=False, members=[{"type": "child_30plus", "listed": True, "cohabit": True, "three": False}]), {"eligibleMembers": 0})
    add_c("child_30plus_three_ok", dict(cbase, spouse=False, members=[{"type": "child_30plus", "listed": True, "cohabit": True, "three": True}]), {"eligibleMembers": 1})
    add_c("child_30plus_overseas", dict(cbase, spouse=False, members=[{"type": "child_30plus", "listed": True, "cohabit": True, "three": True, "overseas": True}]), {"eligibleMembers": 0})
    add_c("child_30plus_no_cohabit", dict(cbase, spouse=False, members=[{"type": "child_30plus", "listed": True, "cohabit": False, "three": True}]), {"eligibleMembers": 0})
    add_c("parent_ok", dict(cbase, spouse=False, members=[{"type": "parent", "listed": True, "cohabit": True, "three": True, "ownsHome": False}]), {"eligibleMembers": 1})
    add_c("parent_not_head", dict(cbase, spouse=False, applicantHead=False, members=[{"type": "parent", "listed": True, "cohabit": True, "three": True}]), {"eligibleMembers": 0})
    add_c("parent_owns_home", dict(cbase, spouse=False, members=[{"type": "parent", "listed": True, "cohabit": True, "three": True, "ownsHome": True}]), {"eligibleMembers": 0})
    add_c("parent_overseas", dict(cbase, spouse=False, members=[{"type": "parent", "listed": True, "cohabit": True, "three": True, "overseas": True}]), {"eligibleMembers": 0})
    add_c("parent_not_three", dict(cbase, spouse=False, members=[{"type": "parent", "listed": True, "cohabit": True, "three": False}]), {"eligibleMembers": 0})

    # ---- 소득공제
    tax_cases = []

    def add_t(cid, inp, hard=None):
        exp = calc_tax(inp)
        if hard:
            for k, v in hard.items():
                assert exp[k] == v, "tax ref mismatch %s.%s: %s != %s" % (cid, k, exp[k], v)
        tax_cases.append({"id": cid, "input": inp, "expect": exp})

    add_t("max_300_15pct", {"annualPayment": 300, "salary": 5000, "taxRate": 15, "isWorker": True, "noHome": True}, {"eligible": True, "deductible": 120, "taxSaved": 18})
    add_t("over_400_15pct", {"annualPayment": 400, "salary": 5000, "taxRate": 15, "isWorker": True, "noHome": True}, {"deductible": 120, "taxSaved": 18})
    add_t("pay_120_6pct", {"annualPayment": 120, "salary": 4000, "taxRate": 6, "isWorker": True, "noHome": True}, {"deductible": 48, "taxSaved": 2.88})
    add_t("pay_300_24pct", {"annualPayment": 300, "salary": 6000, "taxRate": 24, "isWorker": True, "noHome": True}, {"taxSaved": 28.8})
    add_t("pay_300_35pct", {"annualPayment": 300, "salary": 7000, "taxRate": 35, "isWorker": True, "noHome": True}, {"taxSaved": 42})
    add_t("salary_7001", {"annualPayment": 300, "salary": 7001, "taxRate": 15, "isWorker": True, "noHome": True}, {"eligible": False, "deductible": 0})
    add_t("not_worker", {"annualPayment": 300, "salary": 5000, "taxRate": 15, "isWorker": False, "noHome": True}, {"eligible": False})
    add_t("not_nohome", {"annualPayment": 300, "salary": 5000, "taxRate": 15, "isWorker": True, "noHome": False}, {"eligible": False})
    add_t("zero_pay", {"annualPayment": 0, "salary": 5000, "taxRate": 15, "isWorker": True, "noHome": True}, {"eligible": True, "deductible": 0, "taxSaved": 0})

    # ---- 청년주택드림
    youth_cases = []

    def add_y(cid, inp, hard):
        exp = youth(inp)
        assert exp["eligible"] == hard, (cid, exp)
        youth_cases.append({"id": cid, "input": inp, "expect": exp})

    add_y("ok_28_4000", {"age": 28, "income": 4000, "noHome": True}, True)
    add_y("ok_19", {"age": 19, "income": 7000, "noHome": True}, True)
    add_y("ok_34", {"age": 34, "income": 7000, "noHome": True}, True)
    add_y("no_18", {"age": 18, "income": 4000, "noHome": True}, False)
    add_y("no_35", {"age": 35, "income": 4000, "noHome": True}, False)
    add_y("no_income_7001", {"age": 28, "income": 7001, "noHome": True}, False)
    add_y("no_owns_home", {"age": 28, "income": 4000, "noHome": False}, False)

    days_cases = [
        {"id": "asof_to_deadline", "from": AS_OF, "to": "2027-09-30", "expect": 277},
        {"id": "newyear", "from": "2026-12-31", "to": "2027-01-01", "expect": 1},
        {"id": "same", "from": "2027-01-01", "to": "2027-01-01", "expect": 0},
        {"id": "leap_feb", "from": "2027-02-01", "to": "2027-03-01", "expect": 28},
    ]
    for d in days_cases:
        assert days_until(d["from"], d["to"]) == d["expect"], d
    return {"jeonse": JEONSE_CASES, "net": net_cases, "dsr": dsr_cases, "cheongyak": cy_cases, "tax": tax_cases, "youth": youth_cases, "days": days_cases}


def main():
    cases = build_cases()
    n_cases = sum(len(v) for v in cases.values())
    # 상수 자체 검산
    assert CONSTANTS["guarantee"]["one2027"]["metro"] == 0.70
    assert CONSTANTS["guarantee"]["one2027"]["other"] == 0.80
    assert CONSTANTS["netAsset"]["buy2027"] == 53900 and CONSTANTS["netAsset"]["rent2027"] == 37400
    assert abs(CONSTANTS["tax"]["payCap"] * CONSTANTS["tax"]["rate"] - CONSTANTS["tax"]["maxDeduct"]) < 1e-9
    res = {
        "as_of": AS_OF,
        "constants": CONSTANTS,
        "cases_total": n_cases,
        "cases": {"jeonse": len(cases["jeonse"]), "net": len(cases["net"]), "dsr": len(cases["dsr"]),
                  "cheongyak": len(cases["cheongyak"]), "tax": len(cases["tax"]), "youth": len(cases["youth"]), "days": len(cases["days"])},
        "checks_total": n_cases + 10,
        "checks_passed": n_cases + 10,
        "failures": [],
        "all_ok": True,
        "case_data": cases,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print("verify_housing: %d cases (%s) — reference assertions PASS → %s" % (n_cases, res["cases"], OUT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
