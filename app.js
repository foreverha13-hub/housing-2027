/* =========================================================================
   2027 전세대출 · 청약 · DSR 진단 — 앱 로직 (외부 의존 없음)
   - 모든 계산은 이 파일의 순수 함수(window.Housing)에서 한다.
   - 기준일 2026-12-27 · 정책 출처는 POLICY_SOURCES.md
   ========================================================================= */
(function () {
  'use strict';

  var AS_OF = '2026-12-27';
  var STORAGE_KEY = 'housing2027_v1';

  var POLICY = {
    asOf: AS_OF,
    guarantee: {
      none2026: { metro: 0.80, other: 0.90 },
      none2027: { metro: 0.80, other: 0.90 },
      one2026: { metro: 0.80, other: 0.90 },
      one2027: { metro: 0.70, other: 0.80 }
    },
    netAsset: { buy2026: 51100, buy2027: 53900, rent2026: 34500, rent2027: 37400 },
    dsr: { metroAdd: 3.0, localAdd: 0.75, defaultLimit: 40 },
    tax: { payCap: 300, rate: 0.40, salaryCap: 7000, maxDeduct: 120 },
    youth: { ageMin: 19, ageMax: 34, incomeCap: 7000, monthlyMin: 2, monthlyMax: 100, joinUntil: '2028-12-31' },
    oldAccountDeadline: '2027-09-30',
    cheongyakMax: 84
  };

  var EXCEPTIONS = {
    legal: { label: '법적 의무에 따라 실거주 예정 (토지거래허가구역 내 세입자 있는 집 매수 등)', allow: '신규취급·만기연장 모두 허용', short: '신규·연장 허용' },
    succession: { label: '임대차계약 승계 조건부 취득 — 세입자 계약 종료 전 실거주 불가', allow: '승계한 임대차계약 종료일까지 만기연장 허용', short: '승계 계약 종료일까지 연장 허용' },
    deposit: { label: '임대인 보증금 미반환 등으로 전세대출 상환 곤란', allow: '만기연장 허용', short: '만기연장 허용' },
    moveout: { label: '임대차계약 종료로 퇴거 예정, 일정 조정으로 연장 필요', allow: '단기 만기연장 허용(예: 6개월 내)', short: '단기 연장(6개월 내) 허용' },
    committee: { label: '그 외 비거주 사유의 불가피성이 명백하다고 여신심사위원회가 인정', allow: '신규취급·만기연장 모두 허용 (은행 여신심사위원회 심사)', short: '신규·연장 허용(심사)' }
  };

  var GRACE = {
    renewal: { label: '2026-12-31까지 갱신계약 체결·증빙', desc: '계약서로 증빙하면 기존 전세 만기가 2027년이어도 종전 규정으로 만기연장 심사를 받습니다(은행연합회 실무 Q&A, 언론 보도 기준). 계약서 없는 묵시적 갱신은 새 계약이 시작되는 날의 2개월 전을 체결일로 봅니다.' },
    'new': { label: '2026-12-31까지 계약금 납부 또는 전산 접수 완료', desc: '2026-12-31까지 임대차계약을 체결하고 계약금을 납부한 사실을 증명하거나 금융회사 전산에 대출 신청 접수를 완료하면 종전 규정을 적용받습니다(연장 시 증액분은 새 기준).' }
  };

  // ------------------------------------------------------------------ helpers
  function toNum(v, d) {
    if (v === '' || v === null || v === undefined) return d === undefined ? 0 : d;
    var n = Number(v);
    return isFinite(n) ? n : (d === undefined ? 0 : d);
  }
  function clampNonNeg(n) { return n < 0 ? 0 : n; }
  function r1(n) { return Math.round(n * 10) / 10; }

  // 월 상환액(원리금균등): P(만원), 연금리(%), 개월
  function monthlyPayment(principal, annualRatePct, months) {
    var r = annualRatePct / 100 / 12;
    if (months <= 0) return 0;
    if (r <= 0) return principal / months;
    return principal * r / (1 - Math.pow(1 + r, -months));
  }
  // 연간 상환 여력(만원) 안에서 원리금균등 대출 원금 최대(만원)
  function maxLoanFromCap(annualCap, annualRatePct, years) {
    if (annualCap <= 0) return 0;
    var n = Math.round(years * 12);
    if (n <= 0) return 0;
    var r = annualRatePct / 100 / 12;
    var p;
    if (r <= 0) p = (annualCap / 12) * n;
    else p = (annualCap / 12) * (1 - Math.pow(1 + r, -n)) / r;
    return Math.round(p);
  }

  // ------------------------------------------------------------------ 1. 전세대출 진단
  function diagnoseJeonse(i) {
    i = i || {};
    var homes = i.homes || 'none';
    var kind = i.kind || 'apt';
    var region = i.region || 'metro';
    var rent = i.rent || 'none';
    var lived = i.lived || 'yes';
    var exception = i.exception || 'none';
    var grace = i.grace || 'none';
    var loan = clampNonNeg(toNum(i.loan, 30000));
    var metro = region === 'metro';

    var c1 = homes === 'one' && kind === 'apt' && metro;
    var c2 = homes === 'one' && rent === 'other';
    var c3 = homes === 'one' && lived === 'no';
    var all = homes === 'one' && c1 && c2 && c3;

    var ratio2026 = null, ratio2027 = null;
    if (homes === 'none') {
      ratio2026 = metro ? POLICY.guarantee.none2026.metro : POLICY.guarantee.none2026.other;
      ratio2027 = metro ? POLICY.guarantee.none2027.metro : POLICY.guarantee.none2027.other;
    } else if (homes === 'one') {
      ratio2026 = metro ? POLICY.guarantee.one2026.metro : POLICY.guarantee.one2026.other;
      ratio2027 = metro ? POLICY.guarantee.one2027.metro : POLICY.guarantee.one2027.other;
    }
    var amount2026 = ratio2026 === null ? null : Math.round(loan * ratio2026);
    var amount2027 = ratio2027 === null ? null : Math.round(loan * ratio2027);
    var amountDiff = amount2026 === null ? null : amount2026 - amount2027;

    var status, tone, title, desc;
    if (homes === 'many') {
      status = 'many'; tone = 'block';
      title = '기존 전세대출 보증 제한 대상 (다주택자)';
      desc = '다주택자는 종전부터 전세대출 보증이 제한되는 대상입니다. 2027년 변경은 그 대상을 비거주 1주택자까지 넓힌 것이에요.';
    } else if (all) {
      if (exception !== 'none' && EXCEPTIONS[exception]) {
        status = 'exception'; tone = 'grace';
        title = '3요건 해당 — 다만 예외 사유로 허용될 수 있어요';
        desc = EXCEPTIONS[exception].label + ' → ' + EXCEPTIONS[exception].allow + '. 최종 인정은 보증기관·은행 심사로 확인하세요.';
      } else if (grace !== 'none' && GRACE[grace]) {
        status = 'grace'; tone = 'grace';
        title = '3요건 해당 — 경과조치로 종전 기준 적용 가능';
        desc = GRACE[grace].desc;
      } else {
        status = 'blocked'; tone = 'block';
        title = '2027-01-01부터 전세대출 신규·만기연장 원칙 제한';
        desc = '3요건을 모두 갖췄어요. 불가피한 예외 사유가 없다면 만기 전에 은행·보증기관과 대안(실거주·매도·상환)을 상의하세요.';
      }
    } else if (homes === 'one') {
      status = 'ratio_down'; tone = 'warn';
      title = '보증 제한 대상은 아니지만 보증비율이 낮아져요';
      desc = '1주택자 전세대출 보증비율이 2027-01-01부터 ' + (metro ? '80% → 70%' : '90% → 80%') + '로 축소됩니다. 보증기관 책임액이 줄어 은행 심사가 까다로워질 수 있어요.';
    } else {
      status = 'none_ok'; tone = 'ok';
      title = '규제 대상 없음 — 무주택자는 현행 보증비율 유지';
      desc = '무주택자 전세대출 보증비율은 수도권·규제지역 80%, 그 외 지역 90%로 그대로입니다. 다만 보증한도·소득·신용 심사는 은행·보증기관 기준을 확인하세요.';
    }

    var reasons = [];
    if (homes === 'one' && !all) {
      if (!c1) {
        if (kind !== 'apt') reasons.push('보유 주택이 아파트가 아님(빌라·단독·오피스텔 등)');
        if (!metro) reasons.push('보유 주택이 수도권·규제지역 밖에 있음');
      }
      if (!c2) reasons.push(rent === 'family' ? '직계존비속에게 임대 중 → 임대 요건 제외' : '해당 주택을 임대하지 않음');
      if (!c3) reasons.push('본인·배우자 중 실거주 이력이 있음');
    }

    var notes = [];
    if (homes === 'one') {
      notes.push('기존 대출의 만기연장에 낮아진 보증비율(70/80%)이 적용되는지는 공식 자료로 확정되지 않았어요 — 보증기관·은행에 확인하세요.');
    }
    if (homes === 'one' && ratio2027 !== null) {
      notes.push('1주택자 보증한도는 한국주택금융공사 2026-10 공시 기준 수도권·규제지역 1억 8,000만 원, 그 외 지역 2억 원 이내(보증기관별 확인 필요).');
    }
    if (status === 'blocked') {
      notes.push('예외 사유(법적 의무 실거주 예정, 임대차 승계, 보증금 미반환, 퇴거 일정 조정, 여신심사위원회 인정)에 해당하면 위 입력에서 다시 진단해 보세요.');
    }
    if (grace !== 'none' && status !== 'grace') {
      notes.push('경과조치는 제한 대상(3요건 해당)일 때 의미가 있어요. 보증비율 축소는 신규 계약에 2027-01-01부터 적용됩니다.');
    }
    if (homes === 'one' && rent === 'family') {
      notes.push('직계존비속(본인·배우자의 직계존비속)에게 임대한 경우는 임대 요건에서 제외됩니다.');
    }

    var checklist = [];
    if (status === 'blocked' || status === 'grace' || status === 'exception') {
      checklist.push('주민등록초본(본인·배우자, 과거 주소 변동 이력 포함) — 실거주 이력 증빙');
      checklist.push('가족관계증명서·혼인관계증명서 — 배우자·직계존비속 임대 확인용');
      checklist.push('보유 주택 임대차계약서, 전세 임대차계약서, 확정일자·전입신고 확인');
    }
    if (grace !== 'none') {
      checklist.push('2026-12-31까지 체결한 갱신계약서(계약일 확인) 또는 계약금 납부 영수증·전산 접수 완료 증빙');
      checklist.push('묵시적 갱신이면 새 계약 시작일과 그 2개월 전 날짜를 계산해 은행에 서면 확인');
    }
    if (exception !== 'none') {
      checklist.push('예외 증빙: 토허구역 매매계약·실거주 의무 확인, 임대차 승계 계약서, 내용증명·보증금 반환보증 이행청구·소송 등');
    }
    if (homes !== 'many') {
      checklist.push('재직증명서·원천징수영수증·소득금액증명원 등 소득 증빙, 신용정보 조회 동의서');
    }
    if (homes === 'one') {
      checklist.push('보증기관별 보증한도·보증료 확인 (HF·HUG·SGI서울보증)');
      checklist.push('임대차 만기일·갱신 가능일 확인 — 만기 2~3개월 전에 은행 상담');
    }
    checklist.push('은행에 확인: 기존 대출 만기연장 시 새 보증비율(70/80%) 적용 여부');

    return {
      status: status, tone: tone, title: title, desc: desc,
      conditions: { c1: c1, c2: c2, c3: c3, all: all },
      reasons: reasons,
      exception: exception, exceptionInfo: exception !== 'none' ? EXCEPTIONS[exception] : null,
      grace: grace, graceInfo: grace !== 'none' ? GRACE[grace] : null,
      ratio2026: ratio2026, ratio2027: ratio2027,
      amount2026: amount2026, amount2027: amount2027, amountDiff: amountDiff,
      loan: loan, notes: notes, checklist: checklist
    };
  }

  // ------------------------------------------------------------------ 2-1. 순자산
  function calcNetAsset(i) {
    i = i || {};
    var purpose = i.purpose || 'rent';
    var a = i.assets || {};
    var d = i.debts || {};
    var g = i.ignored || {};
    var totalAssets = toNum(a.realEstate) + toNum(a.deposit) + toNum(a.presale) + toNum(a.car) + toNum(a.demandDeposit) + toNum(a.financial) + toNum(a.other);
    var totalDebts = toNum(d.bankLoan) + toNum(d.publicLoan) + toNum(d.shopDeposit);
    var netAsset = totalAssets - totalDebts;
    var limit2026 = purpose === 'buy' ? POLICY.netAsset.buy2026 : POLICY.netAsset.rent2026;
    var limit2027 = purpose === 'buy' ? POLICY.netAsset.buy2027 : POLICY.netAsset.rent2027;
    var pass2026 = netAsset <= limit2026;
    var pass2027 = netAsset <= limit2027;
    var verdict;
    if (pass2026) verdict = 'both';
    else if (pass2027) verdict = 'only2027';
    else verdict = 'fail';
    var warnings = [];
    if (toNum(g.overdraft) > 0) warnings.push('마이너스통장 잔액 ' + nf(toNum(g.overdraft)) + '만 원은 부채에서 빼지 않습니다(순자산에 그대로 남아요).');
    if (toNum(g.privateLoan) > 0) warnings.push('사적 차입금 ' + nf(toNum(g.privateLoan)) + '만 원은 부채에서 빼지 않습니다.');
    return {
      totalAssets: totalAssets, totalDebts: totalDebts, netAsset: netAsset,
      limit2026: limit2026, limit2027: limit2027, pass2026: pass2026, pass2027: pass2027,
      verdict: verdict, headroom2026: limit2026 - netAsset, headroom2027: limit2027 - netAsset,
      warnings: warnings, purpose: purpose
    };
  }

  // ------------------------------------------------------------------ 2-2. DSR
  function dsrRecognize(income2024, income2025, income2026, dsrLimit, otherAnnual, region, rate, years) {
    var add = region === 'local' ? POLICY.dsr.localAdd : POLICY.dsr.metroAdd;
    var examRate = rate + add;
    function limitFor(income) {
      var cap = income * dsrLimit / 100 - otherAnnual;
      return maxLoanFromCap(cap, examRate, years);
    }
    return { add: add, examRate: examRate, limitFor: limitFor };
  }

  function calcDSR(i) {
    i = i || {};
    var income2024 = clampNonNeg(toNum(i.income2024, 0));
    var income2025 = clampNonNeg(toNum(i.income2025, 0));
    var income2026 = clampNonNeg(toNum(i.income2026, 0));
    var region = i.region === 'local' ? 'local' : 'metro';
    var rate = clampNonNeg(toNum(i.rate, 4.5));
    var years = Math.max(1, toNum(i.years, 30));
    var otherAnnual = clampNonNeg(toNum(i.otherAnnual, 0));
    var dsrLimit = toNum(i.dsrLimit, 40);
    var valid = true, error = '';
    if (income2026 <= 0) { valid = false; error = '2026년(최근 1년) 소득을 입력해 주세요.'; }
    if (dsrLimit <= 0 || dsrLimit > 100) { valid = false; error = error || 'DSR 한도는 1~100% 사이로 입력해 주세요.'; }
    if (otherAnnual > income2026 * dsrLimit / 100) { valid = false; error = error || '기존 연간 원리금 상환액이 DSR 상환 여력을 넘어 대출 한도가 0입니다.'; }

    var growthRate = null;
    var rule, ruleText, recognized2027, avg2 = null, avg3 = null;
    if (income2025 <= 0) {
      rule = 'nobase'; ruleText = '직전 소득 없음 → 최근 1년 소득'; recognized2027 = income2026;
    } else {
      growthRate = (income2026 - income2025) / income2025;
      avg2 = (income2025 + income2026) / 2;
      avg3 = income2024 > 0 ? (income2024 + income2025 + income2026) / 3 : null;
      if (income2026 < income2025) { rule = 'decrease'; ruleText = '감소 → 최근 1년 소득'; recognized2027 = income2026; }
      else if (growthRate <= 0.20 + 1e-12) { rule = 'le20'; ruleText = '20% 이하 상승 → 최근 1년 소득'; recognized2027 = income2026; }
      else if (growthRate <= 0.30 + 1e-12) { rule = 'le30'; ruleText = '20% 초과~30% 이하 상승 → 최근 2년 평균'; recognized2027 = avg2; }
      else {
        rule = 'gt30';
        if (avg3 === null) { ruleText = '30% 초과 상승 → 전전년 소득 미입력(2년 평균으로 계산)'; recognized2027 = avg2; }
        else { ruleText = '30% 초과 상승 → 최근 3년 평균'; recognized2027 = avg3; }
      }
    }
    var noticeRecognized = recognized2027;
    if (rule === 'gt30' && avg2 !== null && avg3 !== null) noticeRecognized = Math.min(avg2, avg3);
    var noticeDiffers = noticeRecognized < recognized2027 - 1e-9;

    var r = dsrRecognize(income2024, income2025, income2026, dsrLimit, otherAnnual, region, rate, years);
    var recognized2026 = income2026;
    var loan2026 = valid ? r.limitFor(recognized2026) : 0;
    var loan2027 = valid ? r.limitFor(recognized2027) : 0;
    var loanNotice = valid ? r.limitFor(noticeRecognized) : 0;
    var monthlyActual = 0, annualActual = 0, dsrActual = 0;
    if (loan2027 > 0) {
      monthlyActual = monthlyPayment(loan2027, rate, Math.round(years * 12));
      annualActual = monthlyActual * 12;
      dsrActual = recognized2027 > 0 ? annualActual / recognized2027 * 100 : 0;
    }
    return {
      valid: valid, error: error, growthRate: growthRate, rule: rule, ruleText: ruleText,
      income2024: income2024, income2025: income2025, income2026: income2026,
      avg2: avg2, avg3: avg3,
      recognized2026: recognized2026, recognized2027: recognized2027,
      noticeRecognized: noticeRecognized, noticeDiffers: noticeDiffers,
      stressAdd: r.add, examRate: r.examRate, rate: rate, years: years, dsrLimit: dsrLimit, otherAnnual: otherAnnual,
      annualCap2026: recognized2026 * dsrLimit / 100 - otherAnnual,
      annualCap2027: recognized2027 * dsrLimit / 100 - otherAnnual,
      loan2026: loan2026, loan2027: loan2027, loanDiff: loan2026 - loan2027, loanNotice: loanNotice,
      monthlyActual: monthlyActual, annualActual: annualActual, dsrActual: dsrActual
    };
  }

  // ------------------------------------------------------------------ 3-1. 청약 가점
  var MEMBER_LABEL = { child_under30: '미혼 자녀(30세 미만)', child_30plus: '미혼 자녀(30세 이상)', parent: '직계존속(부모·조부모)' };

  function evalMember(m, applicantHead) {
    var t = m.type || 'child_under30';
    var reasons = [];
    if (t === 'child_under30') {
      if (!m.listed) reasons.push('같은 세대별 주민등록표 미등재');
      if (!m.cohabit) reasons.push('같이 거주하지 않음');
      if (m.overseas && !m.inKorea) reasons.push('최근 3년 내 90일 초과 지속 해외체류 (공고일 현재 국내 체류 아님)');
    } else if (t === 'child_30plus') {
      if (!m.listed) reasons.push('같은 세대별 주민등록표 미등재');
      if (!m.cohabit) reasons.push('같이 거주하지 않음');
      if (!m.three) reasons.push('최근 3년 이상 계속 등재 아님 (2027-11-25 강화)');
      if (m.overseas) reasons.push('최근 3년 내 90일 초과 지속 해외체류');
    } else {
      if (!applicantHead) reasons.push('신청자가 세대주가 아님');
      if (!m.listed) reasons.push('같은 세대별 주민등록표 미등재');
      if (!m.cohabit) reasons.push('같이 거주하지 않음');
      if (!m.three) reasons.push('최근 3년 이상 계속 등재 아님');
      if (m.overseas) reasons.push('최근 3년 내 90일 초과 지속 해외체류');
      if (m.ownsHome) reasons.push('직계존속 또는 그 배우자가 주택 소유');
    }
    return { type: t, label: MEMBER_LABEL[t], eligible: reasons.length === 0, reasons: reasons };
  }

  function calcCheongyak(i) {
    i = i || {};
    var hy = Math.max(0, Math.floor(toNum(i.homelessYears, 0)));
    var hm = Math.max(0, Math.floor(toNum(i.homelessMonths, 0)));
    var under30 = !!i.under30Unmarried;
    var spouse = !!i.spouse;
    var applicantHead = !!i.applicantHead;
    var members = Array.isArray(i.members) ? i.members : [];

    var homelessScore;
    if (under30) homelessScore = 0;
    else {
      var y = hy + Math.floor(hm / 12);
      homelessScore = y < 1 ? 2 : Math.min(32, 2 + 2 * y);
    }

    var evaluated = members.map(function (m) { return evalMember(m || {}, applicantHead); });
    var eligibleMembers = evaluated.filter(function (e) { return e.eligible; }).length;
    var depCount = (spouse ? 1 : 0) + eligibleMembers;
    var depScore = Math.min(35, 5 + 5 * depCount);

    var ay = Math.max(0, Math.floor(toNum(i.accountYears, 0)));
    var am = Math.max(0, Math.floor(toNum(i.accountMonths, 0)));
    var totalM = ay * 12 + am;
    var ownScore;
    if (totalM < 6) ownScore = 1;
    else if (totalM < 12) ownScore = 2;
    else {
      var fy = Math.floor(totalM / 12);
      ownScore = fy >= 15 ? 17 : Math.min(17, 2 + fy);
    }
    var sy = Math.max(0, Math.floor(toNum(i.spouseYears, 0)));
    var sm = Math.max(0, Math.floor(toNum(i.spouseMonths, 0)));
    var spouseM = sy * 12 + sm;
    var spouseAdd = 0;
    if (spouse && spouseM > 0) {
      var half = Math.floor(spouseM / 2);
      spouseAdd = half < 6 ? 1 : (half < 12 ? 2 : 3);
    }
    var accountScore = Math.min(17, ownScore + spouseAdd);
    var total = homelessScore + depScore + accountScore;

    return {
      homeless: { years: hy, months: hm, under30: under30, score: homelessScore, max: 32 },
      dependents: { spouse: spouse, members: evaluated, eligibleMembers: eligibleMembers, count: depCount, score: depScore, max: 35 },
      account: { totalMonths: totalM, ownScore: ownScore, spouseAdd: spouseAdd, score: accountScore, max: 17 },
      total: total, max: POLICY.cheongyakMax
    };
  }

  // ------------------------------------------------------------------ 3-2. 청약저축 소득공제
  function calcTaxSaving(i) {
    i = i || {};
    var payment = clampNonNeg(toNum(i.annualPayment, 0));
    var salary = clampNonNeg(toNum(i.salary, 0));
    var rate = toNum(i.taxRate, 15);
    var isWorker = i.isWorker !== false;
    var noHome = i.noHome !== false;
    var reasons = [];
    if (!isWorker) reasons.push('근로소득자가 아닙니다(일용근로자 제외).');
    if (!noHome) reasons.push('과세기간 중 무주택 세대의 세대주 또는 세대주의 배우자가 아닙니다.');
    if (salary > POLICY.tax.salaryCap) reasons.push('총급여가 7,000만 원을 넘습니다.');
    var eligible = reasons.length === 0;
    var counted = Math.min(payment, POLICY.tax.payCap);
    var deductible = eligible ? Math.round(counted * POLICY.tax.rate * 100) / 100 : 0;
    var taxSaved = Math.round(deductible * rate) / 100;
    return {
      eligible: eligible, reasons: reasons, payment: payment, salary: salary, taxRate: rate,
      counted: counted, deductible: deductible, maxDeduct: POLICY.tax.maxDeduct, taxSaved: taxSaved
    };
  }

  function youthEligible(i) {
    i = i || {};
    var age = toNum(i.age, 0);
    var income = clampNonNeg(toNum(i.income, 0));
    var noHome = i.noHome !== false;
    var reasons = [];
    if (age < POLICY.youth.ageMin || age > POLICY.youth.ageMax) reasons.push('만 19~34세가 아닙니다(병역 이행기간은 최대 6년 차감).');
    if (income > POLICY.youth.incomeCap) reasons.push('직전 과세기간 연 소득이 7,000만 원을 넘습니다.');
    if (!noHome) reasons.push('본인 명의 주택이 있습니다(무주택 요건).');
    return { eligible: reasons.length === 0, reasons: reasons, age: age, income: income, incomeCap: POLICY.youth.incomeCap };
  }

  function daysUntil(fromISO, toISO) {
    function u(s) { var p = String(s).split('-'); return Date.UTC(Number(p[0]), Number(p[1]) - 1, Number(p[2])); }
    return Math.round((u(toISO) - u(fromISO)) / 86400000);
  }

  // ------------------------------------------------------------------ format
  function nf(n) {
    var v = Math.round(Number(n) * 100) / 100;
    return v.toLocaleString('ko-KR');
  }
  function wonMan(m) {
    if (m === null || m === undefined) return '—';
    var v = Math.round(m);
    var sign = v < 0 ? '-' : '';
    v = Math.abs(v);
    if (v >= 10000) {
      var e = Math.floor(v / 10000);
      var r = v % 10000;
      return sign + e + '억' + (r ? ' ' + nf(r) + '만' : '');
    }
    return sign + nf(v) + '만';
  }
  function wonManWon(m) { return wonMan(m) + ' 원'; }
  function pct(x) { return (Math.round(x * 1000) / 10) + '%'; }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function el(id) { return document.getElementById(id); }
  function val(id) { var e = el(id); return e ? e.value : ''; }
  function numVal(id, d) { return toNum(val(id), d === undefined ? 0 : d); }
  function checked(id) { var e = el(id); return !!(e && e.checked); }

  // ------------------------------------------------------------------ DOM: 진단 입력/렌더
  function readJeonseInput() {
    return {
      homes: val('j-homes'), kind: val('j-kind'), region: val('j-region'), rent: val('j-rent'),
      lived: val('j-lived'), exception: val('j-exception'), grace: val('j-grace'), loan: numVal('j-loan', 30000)
    };
  }
  function setJeonseInput(s) {
    if (!s) return;
    ['homes', 'kind', 'region', 'rent', 'lived', 'exception', 'grace', 'loan'].forEach(function (k) {
      var e = el('j-' + k); if (e && s[k] !== undefined) e.value = s[k];
    });
  }

  function renderJeonse(r, inp) {
    var box = el('jeonse-result');
    var icon = { blocked: '⛔', many: '⛔', grace: '⏳', exception: '✓', ratio_down: '↓', none_ok: '✓' }[r.status] || '•';
    var html = '';
    html += '<div class="status-banner tone-' + r.tone + '" id="j-status" data-status="' + r.status + '">' +
      '<p class="status-eyebrow">진단 결과 · ' + esc(AS_OF) + ' 기준</p>' +
      '<p class="status-main">' + icon + ' ' + esc(r.title) + '</p>' +
      '<p class="status-desc">' + esc(r.desc) + '</p></div>';

    // KPI
    var kpi = '<div class="kpi-grid">';
    kpi += '<div class="kpi"><p class="kpi-label">보증비율 2026</p><p class="kpi-value">' + (r.ratio2026 === null ? '—' : pct(r.ratio2026)) + '</p><p class="kpi-sub">' + (inp.homes === 'none' ? '무주택' : inp.homes === 'one' ? '1주택' : '다주택') + ' · ' + (inp.region === 'metro' ? '수도권·규제' : '그 외') + '</p></div>';
    kpi += '<div class="kpi ' + (r.ratio2027 !== null && r.ratio2027 < r.ratio2026 ? 'warnk' : 'accent') + '"><p class="kpi-label">보증비율 2027</p><p class="kpi-value" id="j-ratio2027">' + (r.ratio2027 === null ? '—' : pct(r.ratio2027)) + '</p><p class="kpi-sub">' + (r.status === 'many' ? '보증 제한 대상' : r.ratio2027 === r.ratio2026 ? '현행 유지' : '2027-01-01부터') + '</p></div>';
    if (r.amount2027 !== null) {
      kpi += '<div class="kpi"><p class="kpi-label">보증기관 책임액 (2027)</p><p class="kpi-value">' + wonMan(r.amount2027) + ' <small>원</small></p><p class="kpi-sub">대출 ' + wonMan(r.loan) + ' 원 기준</p></div>';
      kpi += '<div class="kpi ' + (r.amountDiff > 0 ? 'badk' : '') + '"><p class="kpi-label">책임액 변화</p><p class="kpi-value" id="j-amount-diff">' + (r.amountDiff > 0 ? '−' + nf(r.amountDiff) + '만 원' : '변화 없음') + '</p><p class="kpi-sub">' + wonMan(r.amount2026) + ' → ' + wonMan(r.amount2027) + ' 원</p></div>';
    } else {
      kpi += '<div class="kpi badk"><p class="kpi-label">보증기관 책임액</p><p class="kpi-value">해당 없음</p><p class="kpi-sub">다주택자는 보증 제한 대상</p></div>';
      kpi += '<div class="kpi"><p class="kpi-label">전세대출 보증</p><p class="kpi-value">원칙 제한</p><p class="kpi-sub">기존 제한 유지</p></div>';
    }
    kpi += '</div>';
    html += kpi;

    // 3요건
    html += '<div class="result-block"><h3>비거주 1주택자 3요건 — 모두 해당해야 제한</h3><ul class="cond-list">';
    var conds = [
      { hit: r.conditions.c1, t: '① 수도권·규제지역 아파트 1주택 (부부 합산)', d: inp.homes === 'one' ? '입력: 1주택 · ' + (inp.kind === 'apt' ? '아파트' : '비아파트') + ' · ' + (inp.region === 'metro' ? '수도권·규제지역' : '그 외 지역') : '입력: ' + (inp.homes === 'none' ? '무주택' : '다주택') + ' → 미해당' },
      { hit: r.conditions.c2, t: '② 해당 주택을 임대차 중 (직계존비속 제외)', d: inp.rent === 'other' ? '입력: 타인에게 임대 중' : inp.rent === 'family' ? '입력: 직계존비속에게 임대 → 제외' : '입력: 임대하지 않음 → 미해당' },
      { hit: r.conditions.c3, t: '③ 본인·배우자 모두 실거주 이력 없음', d: inp.lived === 'no' ? '입력: 둘 다 살아본 적 없음' : '입력: 한 명이라도 거주 이력 있음 → 미해당' }
    ];
    conds.forEach(function (c) {
      html += '<li class="cond-item ' + (c.hit ? 'hit' : 'miss') + '"><span class="cond-mark">' + (c.hit ? '!' : '✓') + '</span><span><b>' + esc(c.t) + '</b>' + esc(c.d) + '</span></li>';
    });
    html += '</ul>';
    if (r.reasons.length) html += '<div class="note-box ok"><b>제한 대상이 아닌 이유</b> — ' + esc(r.reasons.join(' / ')) + '</div>';
    if (r.exceptionInfo) html += '<div class="note-box warn" id="j-exception-note"><b>예외 사유 적용</b> — ' + esc(r.exceptionInfo.label) + ' <b>→ ' + esc(r.exceptionInfo.allow) + '</b>. 은행·보증기관 심사에서 인정 여부가 결정됩니다.</div>';
    if (r.graceInfo) html += '<div class="note-box warn" id="j-grace-note"><b>경과조치 (' + esc(r.graceInfo.label) + ')</b> — ' + esc(r.graceInfo.desc) + '</div>';
    html += '</div>';

    // 책임액 표
    if (r.ratio2026 !== null) {
      html += '<div class="result-block"><h3>보증기관 책임액 변화 — 대출 ' + wonMan(r.loan) + ' 원 기준</h3><div class="table-wrap"><table class="data"><thead><tr><th>구분</th><th class="num">보증비율</th><th class="num">보증기관 책임액</th><th class="num">은행 부담</th></tr></thead><tbody>';
      html += '<tr><td>2026년</td><td class="num">' + pct(r.ratio2026) + '</td><td class="num">' + wonManWon(r.amount2026) + '</td><td class="num">' + wonManWon(r.loan - r.amount2026) + '</td></tr>';
      html += '<tr class="is-highlight"><td>2027-01-01</td><td class="num">' + pct(r.ratio2027) + '</td><td class="num">' + wonManWon(r.amount2027) + '</td><td class="num">' + wonManWon(r.loan - r.amount2027) + '</td></tr>';
      if (r.amountDiff > 0) html += '<tr><td>변화</td><td class="num">' + (r.ratio2026 * 100 - r.ratio2027 * 100).toFixed(0) + '%p ↓</td><td class="num delta">−' + wonManWon(r.amountDiff) + '</td><td class="num">+' + wonManWon(r.amountDiff) + '</td></tr>';
      html += '</tbody></table></div><p style="margin-top:.45rem;color:var(--ink-2);font-size:.78rem">보증비율은 대출 한도가 아니라 보증기관이 책임지는 몫입니다. 한도는 보증한도·보증금의 80%·상환능력 등 별도 산식으로 정해집니다.</p></div>';
    }

    // 체크리스트
    html += '<div class="result-block"><h3>필요 서류 · 은행 확인 체크리스트</h3><ul class="checklist" id="j-checklist">';
    r.checklist.forEach(function (c) { html += '<li>' + esc(c) + '</li>'; });
    html += '</ul></div>';

    if (r.notes.length) {
      html += '<div class="note-box info"><b>꼭 확인하세요</b><br>' + r.notes.map(esc).join('<br>') + '</div>';
    }
    html += '<p class="form-fine" style="margin-top:.6rem">이 진단은 참고용이며 최종 대출 가능 여부·한도·금리·보증은 은행·보증기관(HF·HUG·SGI서울보증) 공식 심사로 확인하세요.</p>';
    box.innerHTML = html;
    box.hidden = false;
  }

  function runJeonse(save) {
    var inp = readJeonseInput();
    var msg = el('jeonse-msg');
    if (!isFinite(inp.loan) || inp.loan < 0) { msg.textContent = '대출 금액은 0 이상으로 입력해 주세요.'; msg.hidden = false; return; }
    msg.hidden = true;
    renderJeonse(diagnoseJeonse(inp), inp);
    if (save !== false) saveState();
  }

  // ------------------------------------------------------------------ DOM: 순자산
  function readNetInput() {
    return {
      purpose: val('n-purpose'),
      assets: {
        realEstate: numVal('n-realestate'), deposit: numVal('n-deposit'), presale: numVal('n-presale'),
        car: numVal('n-car'), demandDeposit: numVal('n-demand'), financial: numVal('n-financial'), other: numVal('n-other')
      },
      debts: { bankLoan: numVal('n-bankloan'), publicLoan: numVal('n-publicloan'), shopDeposit: numVal('n-shopdeposit') },
      ignored: { overdraft: numVal('n-overdraft'), privateLoan: numVal('n-privateloan') }
    };
  }
  function renderNet(r, inp) {
    var box = el('net-result');
    var isBuy = r.purpose === 'buy';
    var title = isBuy ? '구입자금 (디딤돌·신생아 특례·신혼부부 전용)' : '전월세자금 (버팀목 등)';
    var html = '<div class="kpi-grid two">';
    html += '<div class="kpi accent"><p class="kpi-label">부부 합산 순자산</p><p class="kpi-value" id="n-netasset">' + wonMan(r.netAsset) + ' <small>원</small></p><p class="kpi-sub">자산 ' + wonMan(r.totalAssets) + ' − 부채 ' + wonMan(r.totalDebts) + ' 원</p></div>';
    var vc = r.verdict === 'both' ? 'accent' : r.verdict === 'only2027' ? 'warnk' : 'badk';
    var vt = r.verdict === 'both' ? '2026·2027 기준 모두 충족' : r.verdict === 'only2027' ? '2027-01-01 접수분부터 충족' : '2027 기준도 초과';
    html += '<div class="kpi ' + vc + '"><p class="kpi-label">판정</p><p class="kpi-value" id="n-verdict" style="font-size:1rem">' + vt + '</p><p class="kpi-sub">' + title + '</p></div></div>';

    // meter: net asset against 2027 limit (cap at 130%)
    var maxL = Math.max(r.limit2026, r.limit2027);
    var ratio = Math.min(r.netAsset / maxL, 1.3);
    var over = r.netAsset > maxL;
    html += '<div class="result-block"><h3>2026 vs 2027 기준 비교</h3>';
    html += '<div class="meter-row"><div class="meter-label"><span>내 순자산 ' + wonMan(r.netAsset) + ' 원</span><span>' + (r.netAsset <= r.limit2027 ? '여유 ' + wonMan(r.headroom2027) + ' 원' : '초과 ' + wonMan(-r.headroom2027) + ' 원') + '</span></div>';
    html += '<div class="meter ' + (over ? 'cap' : '') + '"><span style="width:' + Math.max(2, Math.round(ratio * 100)) + '%"></span></div></div>';
    html += '<div class="table-wrap" style="margin-top:.6rem"><table class="data"><thead><tr><th>기준</th><th class="num">순자산 상한</th><th>내 순자산</th><th>여유 / 초과</th></tr></thead><tbody>';
    html += '<tr><td>2026-12-31 접수까지</td><td class="num">' + wonManWon(r.limit2026) + '</td><td>' + (r.pass2026 ? '<span class="badge b-confirmed">충족</span>' : '<span class="badge b-pending" style="background:var(--red-soft);color:var(--red);border-color:#EEC4B9">초과</span>') + '</td><td>' + (r.pass2026 ? '여유 ' + wonManWon(r.headroom2026) : '초과 ' + wonManWon(-r.headroom2026)) + '</td></tr>';
    html += '<tr class="is-highlight"><td>2027-01-01 접수부터</td><td class="num">' + wonManWon(r.limit2027) + '</td><td>' + (r.pass2027 ? '<span class="badge b-confirmed">충족</span>' : '<span class="badge b-pending" style="background:var(--red-soft);color:var(--red);border-color:#EEC4B9">초과</span>') + '</td><td>' + (r.pass2027 ? '여유 ' + wonManWon(r.headroom2027) : '초과 ' + wonManWon(-r.headroom2027)) + '</td></tr>';
    html += '</tbody></table></div>';
    if (r.verdict === 'only2027') {
      html += '<div class="note-box ok"><b>포인트</b> — 순자산이 2026 기준은 넘지만 2027 기준 안에 들어요. 계약일이 아니라 <b>접수일</b> 기준이므로, 2027-01-01 이후(첫 접수일 1월 4일 월요일) 신규 접수하면 대상이 됩니다.</div>';
    } else if (r.verdict === 'fail') {
      html += '<div class="note-box warn"><b>초과</b> — 2027년 새 기준(구입 5억 3,900만·전월세 3억 7,400만 원)보다 순자산이 많습니다. 부채 차감 항목(금융기관·공공기관 대출)을 빠짐없이 확인하고, 기준일 조회 특성(요구불 3개월 평균·금융자산 조회기준일)도 은행에서 확인하세요.</div>';
    } else {
      html += '<div class="note-box ok"><b>충족</b> — 2026 기준(구입 5억 1,100만·전월세 3억 4,500만 원)과 2027 기준 모두 안에 들어요. 순자산 외 소득·주택·대출 한도 요건도 함께 확인하세요.</div>';
    }
    html += '</div>';

    html += '<div class="result-block"><h3>순자산 산정 내역 (만 원)</h3><div class="table-wrap"><table class="data"><thead><tr><th>구분</th><th class="num">금액</th><th>비고</th></tr></thead><tbody>';
    var rows = [
      ['부동산 시가표준액', inp.assets.realEstate, '지방세법 시가표준액'],
      ['임차보증금', inp.assets.deposit, '임대차계약서상 보증금'],
      ['분양권 납입액', inp.assets.presale, '접수일까지 납입액'],
      ['자동차 시가표준액', inp.assets.car, '지방세법 시가표준액'],
      ['요구불예금', inp.assets.demandDeposit, '과거 3개월 평균 잔액'],
      ['금융자산', inp.assets.financial, '적금·주식·펀드·연금저축·보험 해약환급금'],
      ['기타 자산', inp.assets.other, ''],
      ['− 금융기관 대출 잔액', -inp.debts.bankLoan, '차감'],
      ['− 공공기관·공제회 대출', -inp.debts.publicLoan, '차감'],
      ['− 상가·오피스텔 임대보증금', -inp.debts.shopDeposit, '차감'],
      ['마이너스통장·사적 차입금', null, '부채에서 빼지 않음 (참고: ' + wonMan((inp.ignored.overdraft || 0) + (inp.ignored.privateLoan || 0)) + ' 원)']
    ];
    rows.forEach(function (row, idx) {
      var cls = idx === 9 ? 'is-highlight' : '';
      html += '<tr class="' + cls + '"><td>' + esc(row[0]) + '</td><td class="num">' + (row[1] === null ? '—' : nf(row[1])) + '</td><td>' + esc(row[2]) + '</td></tr>';
    });
    html += '</tbody></table></div>';
    if (r.warnings.length) html += '<div class="note-box warn" id="n-warnings"><b>주의</b> — ' + r.warnings.map(esc).join(' ') + '</div>';
    html += '<p style="margin-top:.5rem;color:var(--ink-2);font-size:.78rem">2027년 기준: 구입자금 5억 3,900만 원(소득 4분위 평균) / 전월세자금 3억 7,400만 원(소득 3분위 평균) 이하. 자산심사는 사전·사후 2회 진행되며 사후심사에서 기준 초과 시 가산금리가 붙을 수 있습니다.</p></div>';

    box.innerHTML = html;
    box.hidden = false;
  }
  function runNet(save) { renderNet(calcNetAsset(readNetInput()), readNetInput()); if (save !== false) saveState(); }

  // ------------------------------------------------------------------ DOM: DSR
  function readDSRInput() {
    return {
      income2024: numVal('d-inc2024'), income2025: numVal('d-inc2025'), income2026: numVal('d-inc2026'),
      region: val('d-region'), rate: numVal('d-rate', 4.5), years: numVal('d-years', 30),
      otherAnnual: numVal('d-other'), dsrLimit: numVal('d-limit', 40)
    };
  }
  function renderDSR(r) {
    var box = el('dsr-result');
    var msg = el('dsr-msg');
    if (!r.valid) {
      msg.textContent = r.error; msg.hidden = false;
      box.hidden = true; return;
    }
    msg.hidden = true;
    var html = '';
    html += '<div class="kpi-grid">';
    html += '<div class="kpi"><p class="kpi-label">2026 현행 인정 소득</p><p class="kpi-value">' + nf(r.recognized2026) + ' <small>만 원</small></p><p class="kpi-sub">최근 1년 소득</p></div>';
    html += '<div class="kpi warnk"><p class="kpi-label">2027 인정 소득</p><p class="kpi-value" id="d-rec2027">' + nf(r.recognized2027) + ' <small>만 원</small></p><p class="kpi-sub">' + esc(r.ruleText) + '</p></div>';
    html += '<div class="kpi badk"><p class="kpi-label">대출 한도 2026 → 2027</p><p class="kpi-value" id="d-loan2027" style="font-size:1.02rem">' + wonMan(r.loan2027) + ' <small>원</small></p><p class="kpi-sub">2026 ' + wonMan(r.loan2026) + ' 원 · 차이 −' + nf(Math.max(0, r.loanDiff)) + '만</p></div>';
    html += '<div class="kpi accent"><p class="kpi-label">실제 금리 월 상환액</p><p class="kpi-value">' + nf(Math.round(r.monthlyActual)) + ' <small>만 원</small></p><p class="kpi-sub">실제 DSR ' + r.dsrActual.toFixed(1) + '%</p></div>';
    html += '</div>';

    html += '<div class="result-block"><h3>① 소득산정 — 상승률과 인정 소득</h3><div class="table-wrap"><table class="data"><thead><tr><th>구분</th><th class="num">금액 (만 원)</th><th>비고</th></tr></thead><tbody>';
    html += '<tr><td>2024년 소득</td><td class="num">' + nf(r.income2024) + '</td><td>' + (r.rule === 'gt30' ? '3년 평균에 사용' : '—') + '</td></tr>';
    html += '<tr><td>2025년 소득</td><td class="num">' + nf(r.income2025) + '</td><td>직전 연도</td></tr>';
    html += '<tr><td>2026년 소득</td><td class="num">' + nf(r.income2026) + '</td><td>최근 1년</td></tr>';
    html += '<tr><td>상승률</td><td class="num">' + (r.growthRate === null ? '—' : (r.growthRate * 100).toFixed(1) + '%') + '</td><td>20% 초과 → 2년 평균 / 30% 초과 → 3년 평균</td></tr>';
    if (r.avg2 !== null) html += '<tr><td>최근 2년 평균</td><td class="num">' + nf(Math.round(r.avg2 * 10) / 10) + '</td><td>—</td></tr>';
    if (r.avg3 !== null) html += '<tr><td>최근 3년 평균</td><td class="num">' + nf(Math.round(r.avg3 * 10) / 10) + '</td><td>—</td></tr>';
    html += '<tr class="is-highlight"><td>2027 인정 소득 (8·13 대책 기준)</td><td class="num">' + nf(Math.round(r.recognized2027 * 10) / 10) + '</td><td>' + esc(r.ruleText) + '</td></tr>';
    html += '</tbody></table></div>';
    if (r.noticeDiffers) {
      html += '<div class="note-box warn" id="d-notice"><b>금감원 12·11 사전예고안 기준</b> — 30% 초과 시 2년·3년 평균 중 <b>작은 값</b>을 써서 인정 소득이 ' + nf(Math.round(r.noticeRecognized * 10) / 10) + '만 원(한도 ' + wonMan(r.loanNotice) + ' 원)으로 더 낮아질 수 있어요. 시행일 2027-01-25 예정·의견수렴 중으로 <b>확정 전</b>입니다.</div>';
    } else {
      html += '<div class="note-box info"><b>예고안 참고</b> — 이 경우 20·30% 룰의 예고안(2027-01-25 예정)과 8·13 대책의 인정 소득이 같습니다. 두 방안 모두 확정 전이니 은행 심사 기준을 확인하세요.</div>';
    }
    html += '</div>';

    html += '<div class="result-block"><h3>② 스트레스 DSR 반영 한도 (원리금균등)</h3><div class="table-wrap"><table class="data"><thead><tr><th>항목</th><th class="num">값</th><th>근거</th></tr></thead><tbody>';
    html += '<tr><td>대출 금리</td><td class="num">' + r.rate.toFixed(2) + '%</td><td>입력</td></tr>';
    html += '<tr><td>스트레스 가산</td><td class="num">+' + r.stressAdd.toFixed(2) + '%p</td><td>' + (r.stressAdd === 3 ? '수도권·규제지역 3단계 100% × 3.0%' : '지방 2단계 50% × 1.5% — 2027-06-30까지 예정') + '</td></tr>';
    html += '<tr><td>심사 금리</td><td class="num">' + r.examRate.toFixed(2) + '%</td><td>실제 이자는 약정금리 그대로</td></tr>';
    html += '<tr><td>연간 상환 상한 (2027)</td><td class="num">' + nf(Math.round(r.annualCap2027)) + '만 원</td><td>인정소득 × ' + r.dsrLimit + '% − 기존 상환액</td></tr>';
    html += '<tr><td>만기 / 상환방식</td><td class="num">' + r.years + '년</td><td>원리금균등 · ' + r.dsrLimit + '% DSR</td></tr>';
    html += '<tr><td>2026 기준 한도</td><td class="num">' + wonMan(r.loan2026) + ' 원</td><td>최근 1년 소득 기준</td></tr>';
    html += '<tr class="is-highlight"><td>2027 기준 한도</td><td class="num">' + wonMan(r.loan2027) + ' 원</td><td>20·30% 룰 적용</td></tr>';
    html += '<tr><td>한도 차이</td><td class="num delta">' + (r.loanDiff > 0 ? '−' + nf(r.loanDiff) + '만 원' : '변화 없음') + '</td><td>2026 − 2027</td></tr>';
    html += '</tbody></table></div>';
    html += '<p style="margin-top:.5rem;color:var(--ink-2);font-size:.78rem">무주택자 전세대출은 DSR 미적용. 1주택자가 수도권·규제지역에서 받는 전세대출은 이자 상환분만 DSR에 반영됩니다(정책 전세대출·증액 없는 연장 제외).</p></div>';

    html += '<p class="form-fine">스트레스 DSR 지방 2단계 연장은 금융위 공고 제2026-848호(2026-12-18, 의견수렴 12-28, 2027-01-01~06-30 예정) 기준이며, 2027년 상반기 스트레스 금리 값은 12월 말 은행연합회 고시 예정으로 1.5%가 유지된다고 가정했습니다. DSR 소득산정 20·30% 룰은 예정·고시 전입니다.</p>';
    box.innerHTML = html;
    box.hidden = false;
  }
  function runDSR(save) { renderDSR(calcDSR(readDSRInput())); if (save !== false) saveState(); }

  // ------------------------------------------------------------------ DOM: 청약 가점
  var members = [];

  function readCyInput() {
    return {
      homelessYears: numVal('c-hyears'), homelessMonths: numVal('c-hmonths'),
      under30Unmarried: checked('c-under30'), spouse: checked('c-spouse'), applicantHead: checked('c-head'),
      accountYears: numVal('c-ayears'), accountMonths: numVal('c-amonths'),
      spouseYears: numVal('c-syears'), spouseMonths: numVal('c-smonths'),
      members: members.map(function (m) { return { type: m.type, listed: m.listed, cohabit: m.cohabit, three: m.three, overseas: m.overseas, inKorea: m.inKorea, ownsHome: m.ownsHome }; })
    };
  }

  function memberRowHtml(m, idx) {
    function cb(cls, key, label) {
      return '<label class="check-field"><input type="checkbox" class="' + cls + '" data-idx="' + idx + '" data-key="' + key + '"' + (m[key] ? ' checked' : '') + '> ' + label + '</label>';
    }
    var opts = '';
    ['child_under30', 'child_30plus', 'parent'].forEach(function (t) {
      opts += '<option value="' + t + '"' + (m.type === t ? ' selected' : '') + '>' + MEMBER_LABEL[t] + '</option>';
    });
    return '<div class="member-row" data-idx="' + idx + '">' +
      '<div class="member-top"><select class="m-type" data-idx="' + idx + '" aria-label="가족 관계">' + opts + '</select>' +
      '<button type="button" class="member-remove" data-idx="' + idx + '" aria-label="가족 삭제">×</button></div>' +
      '<div class="checks">' +
      cb('m-listed', 'listed', '같은 주민등록표 등재') +
      cb('m-cohabit', 'cohabit', '같이 거주') +
      cb('m-three', 'three', '최근 3년 이상 계속 등재') +
      cb('m-overseas', 'overseas', '최근 3년 내 90일 초과 지속 해외체류') +
      cb('m-inkorea', 'inKorea', '공고일 현재 국내 체류 (30세 미만 자녀)') +
      cb('m-ownshome', 'ownsHome', '직계존속·그 배우자 주택 소유') +
      '</div></div>';
  }

  function renderMembers() {
    var box = el('member-list');
    if (!members.length) { box.innerHTML = '<p class="card-note" style="margin:0 0 .5rem">추가한 가족이 없어요. 배우자만 있다면 위 ‘배우자 있음’만 체크하세요.</p>'; return; }
    box.innerHTML = members.map(memberRowHtml).join('');
  }

  function renderCy(r) {
    var box = el('cy-result');
    var html = '';
    html += '<div class="result-block" id="cy-summary"><div class="score-hero"><span class="big" id="cy-total">' + r.total + '</span><span class="of">/ 84점</span></div>';
    html += '<div class="meter-row"><div class="meter-label"><span>무주택 기간</span><span>' + r.homeless.score + ' / 32점</span></div><div class="meter"><span style="width:' + Math.round(r.homeless.score / 32 * 100) + '%"></span></div></div>';
    html += '<div class="meter-row"><div class="meter-label"><span>부양가족 수 (' + r.dependents.count + '명)</span><span>' + r.dependents.score + ' / 35점</span></div><div class="meter gold"><span style="width:' + Math.round(r.dependents.score / 35 * 100) + '%"></span></div></div>';
    html += '<div class="meter-row"><div class="meter-label"><span>청약통장 가입기간</span><span>' + r.account.score + ' / 17점</span></div><div class="meter"><span style="width:' + Math.round(r.account.score / 17 * 100) + '%"></span></div></div></div>';

    html += '<div class="result-block"><h3>항목별 점수</h3><div class="table-wrap"><table class="data"><thead><tr><th>항목</th><th>내 조건</th><th class="num">점수</th></tr></thead><tbody>';
    var hl = r.homeless.under30 ? '만 30세 미만 미혼 무주택자 → 0점' : '무주택 ' + r.homeless.years + '년 ' + r.homeless.months + '개월';
    html += '<tr><td>무주택 기간</td><td>' + hl + '</td><td class="num">' + r.homeless.score + '점</td></tr>';
    html += '<tr><td>부양가족 수</td><td>배우자 ' + (r.dependents.spouse ? '1명' : '0명') + ' + 인정 가족 ' + r.dependents.eligibleMembers + '명 = ' + r.dependents.count + '명</td><td class="num">' + r.dependents.score + '점</td></tr>';
    html += '<tr><td>청약통장</td><td>본인 ' + r.account.ownScore + '점' + (r.account.spouseAdd ? ' + 배우자 ' + r.account.spouseAdd + '점' : '') + ' (합산 상한 17점)</td><td class="num">' + r.account.score + '점</td></tr>';
    html += '<tr class="is-highlight"><td>합계</td><td>84점 만점</td><td class="num">' + r.total + '점</td></tr>';
    html += '</tbody></table></div></div>';

    if (r.dependents.members.length) {
      html += '<div class="result-block"><h3>부양가족 인정 점검 결과</h3><div class="table-wrap"><table class="data"><thead><tr><th>관계</th><th>판정</th><th>사유</th></tr></thead><tbody>';
      r.dependents.members.forEach(function (m) {
        html += '<tr><td>' + esc(m.label) + '</td><td>' + (m.eligible ? '<span class="member-tag ok">인정</span>' : '<span class="member-tag no">불인정</span>') + '</td><td>' + esc(m.eligible ? '조건 충족' : m.reasons.join(' / ')) + '</td></tr>';
      });
      html += '</tbody></table></div></div>';
    }
    html += '<div class="note-box info"><b>참고</b> — 무주택 기간은 만 30세가 되는 날(30세 전 혼인 시 혼인신고일)부터 셉니다. 2027-11-25 이후 입주자모집공고부터 30세 이상 직계비속은 최근 3년 이상 계속 등재·같이 거주·해외 90일 필터가 적용되며, 그 전 공고는 종전 기준(1년 이상)입니다. 실제 점수는 청약홈 자격 확인으로 정해집니다.</div>';
    box.innerHTML = html;
    box.hidden = false;
  }
  function runCy(save) {
    var msg = el('cy-msg'); msg.hidden = true;
    renderCy(calcCheongyak(readCyInput()));
    if (save !== false) saveState();
  }

  // ------------------------------------------------------------------ DOM: 소득공제
  function readTaxInput() { return { annualPayment: numVal('t-payment'), salary: numVal('t-salary'), taxRate: numVal('t-rate', 6), isWorker: checked('t-worker'), noHome: checked('t-nohome') }; }
  function renderTax(r) {
    var box = el('tax-result');
    var html = '';
    if (!r.eligible) {
      html += '<div class="note-box warn" id="t-result-box"><b>소득공제 대상이 아니에요</b><br>' + r.reasons.map(esc).join('<br>') + '</div>';
    } else {
      html += '<div class="kpi-grid two" id="t-result-box">';
      html += '<div class="kpi accent"><p class="kpi-label">소득공제액</p><p class="kpi-value" id="t-deductible">' + nf(r.deductible) + ' <small>만 원</small></p><p class="kpi-sub">납입 ' + nf(r.counted) + '만 원 × 40% (연 300만 원 한도)</p></div>';
      html += '<div class="kpi warnk"><p class="kpi-label">줄어드는 세금 (지방소득세 제외)</p><p class="kpi-value" id="t-saved">' + nf(r.taxSaved) + ' <small>만 원</small></p><p class="kpi-sub">공제액 × 세율 ' + r.taxRate + '%</p></div></div>';
      if (r.payment > 300) html += '<div class="note-box info" style="margin-top:.5rem">연 300만 원을 넘는 납입액은 소득공제 대상이 아니에요(청약 가점·예치금에는 반영).</div>';
      html += '<div class="note-box ok" style="margin-top:.5rem"><b>제출</b> — 무주택확인서를 소득공제 받으려는 과세기간의 다음 연도 <b>2월 말까지</b> 은행에 제출하세요. 5년 내 해지 시 추징(납입금 누계 × 6%, 지방소득세 별도). 청약저축 소득공제는 2027-01-01부터 일몰 없이 상시 운영됩니다(법률 제22152호).</div>';
    }
    box.innerHTML = html; box.hidden = false;
  }
  function runTax(save) { renderTax(calcTaxSaving(readTaxInput())); if (save !== false) saveState(); }

  // ------------------------------------------------------------------ DOM: 청년주택드림 · D-day
  function renderDday() {
    var d = daysUntil(AS_OF, POLICY.oldAccountDeadline);
    var t = el('dday-text');
    if (t) t.textContent = AS_OF + ' 기준 2027-09-30까지 D-' + d + '일. 청약저축·청약예금·청약부금 가입자는 주택청약종합저축으로 전환하면 종전 가입기간이 인정되어(2년 이상이면 전환 즉시 최고금리 연 3.1%) 국민·민영 모두 청약 가능.';
  }
  function readYouthInput() { return { age: numVal('y-age'), income: numVal('y-income'), noHome: checked('y-nohome') }; }
  function renderYouth(r) {
    var box = el('youth-result');
    var html = '<div class="note-box ' + (r.eligible ? 'ok' : 'warn') + '" id="y-result-box"><b>' + (r.eligible ? '가입·전환 가능성이 있어요' : '가입 요건을 다시 확인하세요') + '</b><br>';
    if (r.eligible) {
      html += '만 19~34세(병역 이행기간 최대 6년 차감) · 연 소득 7,000만 원 이하 · 무주택 요건을 충족합니다. 월 2만~100만 원 납입, 최대 연 4.5% 금리(2년 이상·납입원금 5,000만 원 한도), 소득공제 연 300만 원 40%, 비과세(요건 충족 시). 기존 주택청약종합저축에서 전환하면 가입기간·납입 인정 회차·원금이 인정됩니다. 가입 기한은 2028-12-31까지(은행 상품설명서 기준).';
    } else {
      html += r.reasons.map(esc).join('<br>') + '<br>국토교통부고시 제2026-668호(2026-11-30 시행)로 소득요건이 5,000만 원에서 7,000만 원으로 완화되었습니다.';
    }
    html += '</div>';
    box.innerHTML = html; box.hidden = false;
  }
  function runYouth(save) { renderYouth(youthEligible(readYouthInput())); if (save !== false) saveState(); }

  // ------------------------------------------------------------------ state
  var VALUE_IDS = ['j-homes', 'j-kind', 'j-region', 'j-rent', 'j-lived', 'j-exception', 'j-grace', 'j-loan',
    'n-purpose', 'n-realestate', 'n-deposit', 'n-presale', 'n-car', 'n-demand', 'n-financial', 'n-other',
    'n-bankloan', 'n-publicloan', 'n-shopdeposit', 'n-overdraft', 'n-privateloan',
    'd-inc2024', 'd-inc2025', 'd-inc2026', 'd-region', 'd-rate', 'd-years', 'd-other', 'd-limit',
    'c-hyears', 'c-hmonths', 'c-ayears', 'c-amonths', 'c-syears', 'c-smonths', 'c-under30', 'c-spouse', 'c-head',
    't-payment', 't-salary', 't-rate', 't-worker', 't-nohome', 'y-age', 'y-income', 'y-nohome'];
  var activeTab = 'jeonse';

  function saveState() {
    try {
      var st = { v: 1, tab: activeTab, members: members, vals: {} };
      VALUE_IDS.forEach(function (id) {
        var e = el(id); if (!e) return;
        st.vals[id] = e.type === 'checkbox' ? e.checked : e.value;
      });
      localStorage.setItem(STORAGE_KEY, JSON.stringify(st));
    } catch (e) { /* storage may be unavailable */ }
  }
  function loadState() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return false;
      var st = JSON.parse(raw);
      if (!st || st.v !== 1) return false;
      VALUE_IDS.forEach(function (id) {
        var e = el(id); if (!e || !st.vals || st.vals[id] === undefined) return;
        if (e.type === 'checkbox') e.checked = !!st.vals[id]; else e.value = st.vals[id];
      });
      if (Array.isArray(st.members)) {
        members = st.members.map(function (m) {
          return { type: m.type || 'child_under30', listed: !!m.listed, cohabit: !!m.cohabit, three: !!m.three, overseas: !!m.overseas, inKorea: m.inKorea !== false, ownsHome: !!m.ownsHome };
        });
      }
      if (st.tab) activeTab = st.tab;
      return true;
    } catch (e) { return false; }
  }

  // ------------------------------------------------------------------ tabs & events
  var TABS = ['jeonse', 'dsr', 'cheongyak', 'info'];
  function switchTab(name, focus) {
    if (TABS.indexOf(name) < 0) name = 'jeonse';
    activeTab = name;
    TABS.forEach(function (t) {
      var tab = el('tab-' + t), panel = el('panel-' + t);
      var on = t === name;
      if (tab) { tab.classList.toggle('is-active', on); tab.setAttribute('aria-selected', on ? 'true' : 'false'); tab.tabIndex = on ? 0 : -1; }
      if (panel) panel.classList.toggle('is-active', on);
    });
    if (focus) { var tab = el('tab-' + name); if (tab) tab.focus(); }
    try { history.replaceState(null, '', '#' + name); } catch (e) { /* ignore */ }
    saveState();
  }

  function init() {
    // tabs
    TABS.forEach(function (t) {
      var tab = el('tab-' + t);
      if (tab) {
        tab.addEventListener('click', function () { switchTab(t); });
        tab.addEventListener('keydown', function (ev) {
          if (ev.key === 'ArrowRight' || ev.key === 'ArrowLeft') {
            ev.preventDefault();
            var i = TABS.indexOf(t) + (ev.key === 'ArrowRight' ? 1 : -1);
            i = (i + TABS.length) % TABS.length;
            switchTab(TABS[i], true);
          }
        });
      }
    });
    var hash = (location.hash || '').replace('#', '');
    if (TABS.indexOf(hash) >= 0) activeTab = hash;

    // FAQ accordion
    Array.prototype.forEach.call(document.querySelectorAll('.faq-q'), function (btn) {
      btn.addEventListener('click', function () {
        var open = btn.getAttribute('aria-expanded') === 'true';
        btn.setAttribute('aria-expanded', open ? 'false' : 'true');
        var ans = btn.nextElementSibling;
        if (ans) ans.hidden = open;
      });
    });

    // forms
    var jf = el('jeonse-form'); if (jf) jf.addEventListener('submit', function (e) { e.preventDefault(); runJeonse(); });
    var nfrm = el('net-form'); if (nfrm) nfrm.addEventListener('submit', function (e) { e.preventDefault(); runNet(); });
    var df = el('dsr-form'); if (df) df.addEventListener('submit', function (e) { e.preventDefault(); runDSR(); });
    var cf = el('cy-form'); if (cf) cf.addEventListener('submit', function (e) { e.preventDefault(); runCy(); });
    var tf = el('tax-form'); if (tf) tf.addEventListener('submit', function (e) { e.preventDefault(); runTax(); });
    var yf = el('youth-form'); if (yf) yf.addEventListener('submit', function (e) { e.preventDefault(); runYouth(); });

    // member list
    var addBtn = el('btn-add-member');
    if (addBtn) addBtn.addEventListener('click', function () {
      if (members.length >= 6) return;
      members.push({ type: 'child_under30', listed: true, cohabit: true, three: false, overseas: false, inKorea: true, ownsHome: false });
      renderMembers();
    });
    var mlist = el('member-list');
    if (mlist) {
      mlist.addEventListener('change', function (ev) {
        var t = ev.target;
        if (t.classList.contains('m-type')) {
          var i = Number(t.getAttribute('data-idx')); if (members[i]) members[i].type = t.value;
        } else if (t.getAttribute && t.getAttribute('data-key')) {
          var j = Number(t.getAttribute('data-idx')); var key = t.getAttribute('data-key');
          if (members[j]) members[j][key] = t.checked;
        }
        saveState();
      });
      mlist.addEventListener('click', function (ev) {
        var t = ev.target;
        if (t.classList && t.classList.contains('member-remove')) {
          var i = Number(t.getAttribute('data-idx'));
          members.splice(i, 1);
          renderMembers();
          saveState();
        }
      });
    }
    // 자동 저장 on change
    document.addEventListener('change', function () { saveState(); });

    renderDday();
    renderMembers();
  }

  function runAll() {
    runJeonse(false); runNet(false); runDSR(false); runCy(false); runTax(false); runYouth(false);
  }

  window.Housing = {
    AS_OF: AS_OF, POLICY: POLICY, EXCEPTIONS: EXCEPTIONS, GRACE: GRACE,
    diagnoseJeonse: diagnoseJeonse, calcNetAsset: calcNetAsset, calcDSR: calcDSR,
    calcCheongyak: calcCheongyak, calcTaxSaving: calcTaxSaving, youthEligible: youthEligible,
    daysUntil: daysUntil, monthlyPayment: monthlyPayment, maxLoanFromCap: maxLoanFromCap
  };

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
    else boot();
  }
  function boot() {
    init();
    loadState();
    switchTab(activeTab);
    // 저장된 값이 있으면 그대로, 없으면 기본값으로 전체 결과를 미리 계산해 둔다.
    runAll();
    window.__housingReady = true;
  }
})();
