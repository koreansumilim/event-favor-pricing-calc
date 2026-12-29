/* ==========================================================================
   FavorTier — US Event Favor Tiered Pricing Calculator (client-side only)
   --------------------------------------------------------------------------
   No server, no login, no network calls. Everything runs in this browser and
   the last inputs are kept in localStorage under "favortier:v1".

   Fee policy (checked 2026-12-23):
     Etsy   : 6.5% transaction fee + $0.20 listing fee per order
              + 3% + $0.25 payment processing per order
              = 9.5% of the item subtotal + $0.45 per order
     Stripe : 2.9% + $0.30 per successful card charge
              = 2.9% of the charge + $0.30 per order

   Each tier is one client order for Q units. The $0.20 Etsy listing renewal,
   the $0.25 Etsy processing fixed fee and the $0.30 Stripe fixed fee are
   charged once per order; the percentage parts apply to the order subtotal.
   ========================================================================== */
(function () {
  'use strict';

  var STORAGE_KEY = 'favortier:v1';

  var POLICY = {
    etsy: {
      id: 'etsy',
      name: 'Etsy',
      percent: 0.065 + 0.03,          // 6.5% transaction + 3% payment processing
      transactionPct: 0.065,
      paymentPct: 0.03,
      listingFixed: 0.20,
      processingFixed: 0.25,
      fixedPerOrder: 0.45,
      short: '6.5% + $0.20 + 3% + $0.25'
    },
    stripe: {
      id: 'stripe',
      name: 'Stripe',
      percent: 0.029,
      transactionPct: 0.029,
      paymentPct: 0,
      listingFixed: 0,
      processingFixed: 0.30,
      fixedPerOrder: 0.30,
      short: '2.9% + $0.30'
    }
  };

  /* Default worksheet — 4 quantity tiers (one client order each) */
  var DEFAULTS = {
    channel: 'etsy',
    taxPct: 7.0,
    taxIncluded: false,
    targetMarginPct: 30,
    activeTier: 0,
    tiers: [
      { units: 25,  material: 4.20, packaging: 0.85, labor: 1.20, lossPct: 3.0, price: 10.50 },
      { units: 50,  material: 3.85, packaging: 0.80, labor: 1.05, lossPct: 3.0, price: 12.00 },
      { units: 100, material: 3.40, packaging: 0.72, labor: 0.95, lossPct: 3.0, price: 11.00 },
      { units: 250, material: 2.95, packaging: 0.65, labor: 0.85, lossPct: 3.0, price: 10.00 }
    ]
  };

  /* ------------------------------------------------------------------ utils */
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function numOf(v, fallback) {
    var n = Number(String(v == null ? '' : v).replace(/[^0-9.\-]/g, ''));
    if (!isFinite(n)) return fallback == null ? 0 : fallback;
    return n;
  }
  function nonNeg(v) { return Math.max(0, numOf(v, 0)); }
  function round2(x) { return Math.round((Number(x) + Number.EPSILON) * 100) / 100; }
  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  var usdFmt = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  function money(x) {
    var n = Number(x) || 0;
    var sign = n < 0 ? '−' : '';
    return sign + '$' + usdFmt.format(Math.abs(n));
  }
  function moneySigned(x) {
    var n = Number(x) || 0;
    return (n < 0 ? '−' : '') + '$' + usdFmt.format(Math.abs(n));
  }
  function pct(x) { return (Math.round((Number(x) || 0) * 1000) / 10).toFixed(1) + '%'; }
  function pct2(x) { return (Math.round((Number(x) || 0) * 10000) / 100).toFixed(2) + '%'; }
  function pctPlain(x) { return (Math.round((Number(x) || 0) * 10) / 10).toFixed(1) + '%'; }

  /* ------------------------------------------------------------ core logic */
  function feeDetail(channel, orderSubtotal) {
    var p = POLICY[channel] || POLICY.etsy;
    if (p.id === 'etsy') {
      return {
        transaction: orderSubtotal * p.transactionPct,
        listing: p.listingFixed,
        paymentPct: orderSubtotal * p.paymentPct,
        processingFixed: p.processingFixed,
        total: orderSubtotal * p.percent + p.fixedPerOrder
      };
    }
    return {
      transaction: orderSubtotal * p.transactionPct,
      listing: 0,
      paymentPct: 0,
      processingFixed: p.processingFixed,
      total: orderSubtotal * p.percent + p.fixedPerOrder
    };
  }

  /**
   * calcTier(input) — pure function, all money in USD, rates in %.
   * Returns per-unit and per-order economics plus breakeven / target price.
   */
  function calcTier(input) {
    var channel = input.channel === 'stripe' ? 'stripe' : 'etsy';
    var p = POLICY[channel];
    var units = Math.max(1, Math.round(nonNeg(input.units)));
    var material = nonNeg(input.material);
    var packaging = nonNeg(input.packaging);
    var labor = nonNeg(input.labor);
    var lossPct = Math.min(100, nonNeg(input.lossPct));
    var price = nonNeg(input.price);
    var taxPct = Math.min(100, nonNeg(input.taxPct));
    var taxIncluded = !!input.taxIncluded;
    var targetMarginPct = Math.min(99, nonNeg(input.targetMarginPct));

    var lossMultiplier = 1 + lossPct / 100;
    var cogsUnit = (material + packaging + labor) * lossMultiplier;
    var materialUnit = material * lossMultiplier;
    var packagingUnit = packaging * lossMultiplier;
    var laborUnit = labor * lossMultiplier;

    var orderSubtotal = price * units;
    var fee = feeDetail(channel, orderSubtotal);
    var feeUnit = fee.total / units;

    var netUnit, salesTaxUnit;
    if (taxIncluded) {
      netUnit = price / (1 + taxPct / 100);
      salesTaxUnit = price - netUnit;
    } else {
      netUnit = price;
      salesTaxUnit = 0;
    }

    var profitUnit = netUnit - feeUnit - cogsUnit;
    var margin = netUnit > 0 ? profitUnit / netUnit : 0;
    var targetMargin = targetMarginPct / 100;

    var status;
    if (profitUnit < 0) status = 'LOSS';
    else if (margin + 1e-9 < targetMargin) status = 'CAUTION';
    else status = 'HEALTHY';

    var fixedUnit = p.fixedPerOrder / units;
    var taxRate = taxPct / 100;
    var breakevenDenom = taxIncluded ? (1 / (1 + taxRate) - p.percent) : (1 - p.percent);
    var breakevenPrice = breakevenDenom > 0 ? (cogsUnit + fixedUnit) / breakevenDenom : null;

    var targetDenom = taxIncluded
      ? ((1 - targetMargin) / (1 + taxRate) - p.percent)
      : (1 - p.percent - targetMargin);
    var targetPrice = targetDenom > 0 ? (cogsUnit + fixedUnit) / targetDenom : null;

    return {
      channel: channel,
      channelName: p.name,
      units: units,
      price: price,
      netUnit: netUnit,
      salesTaxUnit: salesTaxUnit,
      buyerPaysUnit: taxIncluded ? price : price * (1 + taxRate),
      cogsUnit: cogsUnit,
      materialUnit: materialUnit,
      packagingUnit: packagingUnit,
      laborUnit: laborUnit,
      lossPct: lossPct,
      feeUnit: feeUnit,
      feeOrder: fee.total,
      feeDetail: fee,
      profitUnit: profitUnit,
      margin: margin,
      targetMargin: targetMargin,
      status: status,
      orderSubtotal: orderSubtotal,
      orderFees: fee.total,
      orderCogs: cogsUnit * units,
      orderTax: salesTaxUnit * units,
      orderProfit: profitUnit * units,
      breakevenPrice: breakevenPrice,
      targetPrice: targetPrice
    };
  }

  function calcAll(state) {
    return {
      channel: state.channel,
      taxPct: state.taxPct,
      taxIncluded: state.taxIncluded,
      targetMarginPct: state.targetMarginPct,
      tiers: state.tiers.map(function (t) {
        var r = calcTier({
          units: t.units, material: t.material, packaging: t.packaging, labor: t.labor,
          lossPct: t.lossPct, price: t.price,
          channel: state.channel, taxPct: state.taxPct, taxIncluded: state.taxIncluded,
          targetMarginPct: state.targetMarginPct
        });
        return r;
      })
    };
  }

  /* Expose for tests / debugging */
  window.FAVORTIER = {
    POLICY: POLICY,
    DEFAULTS: DEFAULTS,
    calcTier: calcTier,
    calcAll: calcAll,
    money: money,
    pct: pct
  };

  /* --------------------------------------------------------------- DOM I/O */
  function cloneDefaults() { return JSON.parse(JSON.stringify(DEFAULTS)); }

  function readState() {
    var chEl = $('input[name="channel"]:checked');
    var state = {
      channel: chEl && chEl.value === 'stripe' ? 'stripe' : 'etsy',
      taxPct: Math.min(100, nonNeg($('#tax-rate') ? $('#tax-rate').value : DEFAULTS.taxPct)),
      taxIncluded: !!( $('#tax-included') && $('#tax-included').checked ),
      targetMarginPct: Math.min(99, nonNeg($('#target-margin') ? $('#target-margin').value : DEFAULTS.targetMarginPct)),
      tiers: []
    };
    for (var i = 0; i < 4; i++) {
      state.tiers.push({
        units: Math.max(1, Math.round(nonNeg($('#q-' + i) ? $('#q-' + i).value : DEFAULTS.tiers[i].units))),
        material: nonNeg($('#mat-' + i) ? $('#mat-' + i).value : DEFAULTS.tiers[i].material),
        packaging: nonNeg($('#pack-' + i) ? $('#pack-' + i).value : DEFAULTS.tiers[i].packaging),
        labor: nonNeg($('#labor-' + i) ? $('#labor-' + i).value : DEFAULTS.tiers[i].labor),
        lossPct: Math.min(100, nonNeg($('#loss-' + i) ? $('#loss-' + i).value : DEFAULTS.tiers[i].lossPct)),
        price: nonNeg($('#price-' + i) ? $('#price-' + i).value : DEFAULTS.tiers[i].price)
      });
    }
    return state;
  }

  function writeState(state) {
    $all('input[name="channel"]').forEach(function (r) { r.checked = (r.value === state.channel); });
    if ($('#tax-rate')) $('#tax-rate').value = state.taxPct;
    if ($('#tax-included')) $('#tax-included').checked = !!state.taxIncluded;
    if ($('#target-margin')) $('#target-margin').value = state.targetMarginPct;
    state.tiers.forEach(function (t, i) {
      if ($('#q-' + i)) $('#q-' + i).value = t.units;
      if ($('#mat-' + i)) $('#mat-' + i).value = t.material;
      if ($('#pack-' + i)) $('#pack-' + i).value = t.packaging;
      if ($('#labor-' + i)) $('#labor-' + i).value = t.labor;
      if ($('#loss-' + i)) $('#loss-' + i).value = t.lossPct;
      if ($('#price-' + i)) $('#price-' + i).value = t.price;
    });
  }

  function setActiveTier(idx) {
    activeTier = Math.max(0, Math.min(3, idx));
    $all('.tier-tab').forEach(function (b) {
      var on = Number(b.getAttribute('data-tier')) === activeTier;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
      b.tabIndex = on ? 0 : -1;
    });
    $all('.tier-panel').forEach(function (p) {
      var on = Number(p.getAttribute('data-panel')) === activeTier;
      p.hidden = !on;
    });
  }

  var activeTier = 0;
  var lastResult = null;

  function signalCopy(r) {
    if (r.status === 'LOSS') {
      return {
        label: 'LOSS',
        title: 'This tier loses money at ' + money(r.price) + '.',
        text: 'Each unit costs ' + money(r.cogsUnit + r.feeUnit) + ' to make and sell (cost + fees) against ' + money(r.netUnit) + ' of net revenue. Raise the price above the breakeven of ' + (r.breakevenPrice == null ? '—' : money(r.breakevenPrice)) + ' or cut your cost per unit.'
      };
    }
    if (r.status === 'CAUTION') {
      return {
        label: 'CAUTION',
        title: 'Profitable, but under your ' + pct(r.targetMargin) + ' target.',
        text: 'You make ' + money(r.profitUnit) + ' per unit (' + pct2(r.margin) + ' margin). To hit a ' + pct(r.targetMargin) + ' margin on this tier, price at ' + (r.targetPrice == null ? '— (fees too high for this target)' : money(r.targetPrice) + ' per unit') + '.'
      };
    }
    return {
      label: 'HEALTHY',
      title: 'This tier clears your ' + pct(r.targetMargin) + ' target.',
      text: 'You keep ' + money(r.profitUnit) + ' per unit (' + pct2(r.margin) + ' margin) — ' + pct2(r.margin - r.targetMargin) + ' above target. Breakeven is ' + money(r.breakevenPrice) + ' per unit.'
    };
  }

  function render() {
    var state = readState();
    var res = calcAll(state);
    var r = res.tiers[activeTier];
    lastResult = { state: state, res: res, active: r };

    /* Hero snapshot */
    res.tiers.forEach(function (t, i) {
      var row = $('.snap-row[data-snap="' + i + '"]');
      if (!row) return;
      var m = $('.snap-margin', row);
      var d = $('.snap-dot', row);
      if (m) m.textContent = pct(t.margin);
      row.setAttribute('data-status', t.status.toLowerCase());
      row.style.setProperty('--w', Math.max(3, Math.min(100, Math.round(t.margin / 0.6 * 100))) + '%');
      if (d) d.setAttribute('title', t.status);
    });

    /* Signal lamp */
    var lamp = $('#signal-lamp');
    if (lamp) lamp.setAttribute('data-status', r.status.toLowerCase());
    if ($('#signal-label')) $('#signal-label').textContent = r.status;
    var copy = signalCopy(r);
    if ($('#signal-title')) $('#signal-title').textContent = copy.title;
    if ($('#signal-text')) $('#signal-text').textContent = copy.text;

    if ($('#profit-main')) $('#profit-main').textContent = money(r.profitUnit);
    if ($('#profit-sub')) $('#profit-sub').textContent = pct2(r.margin) + ' margin · target ' + pct(r.targetMargin) + ' · ' + r.units + ' units @ ' + money(r.price) + ' each';

    if ($('#bd-price')) $('#bd-price').textContent = money(r.price);
    if ($('#bd-fee-label')) $('#bd-fee-label').textContent = r.channelName + ' fees per unit';
    if ($('#bd-fees')) $('#bd-fees').textContent = moneySigned(-r.feeUnit);
    var fd = r.feeDetail;
    if ($('#bd-fees-detail')) {
      $('#bd-fees-detail').textContent = r.channel === 'etsy'
        ? '6.5% transaction ' + money(fd.transaction) + ' + $0.20 listing + 3% ' + money(fd.paymentPct) + ' + $0.25 processing, per order ÷ ' + r.units
        : '2.9% ' + money(fd.transaction) + ' + $0.30 fixed, per order ÷ ' + r.units;
    }
    if ($('#bd-mat')) $('#bd-mat').textContent = moneySigned(-r.materialUnit);
    if ($('#bd-mat-detail')) $('#bd-mat-detail').textContent = 'incl. ' + pctPlain(r.lossPct) + ' loss allowance';
    if ($('#bd-pack')) $('#bd-pack').textContent = moneySigned(-r.packagingUnit);
    if ($('#bd-labor')) $('#bd-labor').textContent = moneySigned(-r.laborUnit);
    var taxRow = $('#bd-tax-row');
    if (taxRow) taxRow.hidden = !r.salesTaxUnit;
    if ($('#bd-tax')) $('#bd-tax').textContent = moneySigned(-r.salesTaxUnit);
    if ($('#bd-tax-detail')) $('#bd-tax-detail').textContent = r.salesTaxUnit ? 'remitted from a tax-inclusive price (' + pctPlain(state.taxPct) + ')' : '';
    if ($('#bd-profit')) $('#bd-profit').textContent = money(r.profitUnit);

    if ($('#m-breakeven')) $('#m-breakeven').textContent = r.breakevenPrice == null ? '—' : money(r.breakevenPrice);
    if ($('#m-target')) $('#m-target').textContent = r.targetPrice == null ? '—' : money(r.targetPrice);
    if ($('#m-order-profit')) $('#m-order-profit').textContent = money(r.orderProfit);
    if ($('#m-order-rev')) $('#m-order-rev').textContent = money(r.orderSubtotal);
    if ($('#m-order-fees')) $('#m-order-fees').textContent = money(r.orderFees);
    if ($('#m-order-cost')) $('#m-order-cost').textContent = money(r.orderCogs);
    if ($('#m-order-tax')) $('#m-order-tax').textContent = money(r.orderTax);

    if ($('#result-note')) {
      $('#result-note').textContent = state.taxIncluded
        ? 'List price is treated as tax-inclusive: ' + pctPlain(state.taxPct) + ' sales tax is carved out and remitted, and ' + r.channelName + ' fees are charged on the listed amount.'
        : 'Sales tax of ' + pctPlain(state.taxPct) + ' is added on top at checkout (buyer pays ' + money(r.buyerPaysUnit) + ' per unit) and is not counted as your revenue.';
    }

    /* Comparison table */
    var body = $('#compare-body');
    if (body) {
      body.innerHTML = res.tiers.map(function (t, i) {
        var cls = i === activeTier ? ' class="is-active"' : '';
        return '<tr' + cls + ' data-row="' + i + '" data-status="' + t.status.toLowerCase() + '">' +
          '<th scope="row"><span class="tier-dot" aria-hidden="true"></span>Tier ' + (i === 3 ? '250+' : i + 1) + '</th>' +
          '<td class="num">' + t.units + '</td>' +
          '<td class="num">' + money(t.price) + '</td>' +
          '<td class="num">' + money(t.cogsUnit) + '<small>incl. loss</small></td>' +
          '<td class="num">' + money(t.feeUnit) + '</td>' +
          '<td class="num"><strong>' + money(t.profitUnit) + '</strong></td>' +
          '<td class="num">' + pct2(t.margin) + '</td>' +
          '<td class="num">' + money(t.orderProfit) + '</td>' +
          '<td><span class="pill pill-' + t.status.toLowerCase() + '">' + t.status + '</span></td>' +
          '</tr>';
      }).join('');
    }

    saveLocal(state);
    return res;
  }

  /* ------------------------------------------------------------ persistence */
  function saveLocal(state) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch (e) { /* private mode */ }
  }
  function loadLocal() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      var s = JSON.parse(raw);
      if (!s || !Array.isArray(s.tiers) || s.tiers.length !== 4) return null;
      return s;
    } catch (e) { return null; }
  }

  function serializeQuery(state) {
    var q = [];
    q.push('ch=' + state.channel);
    q.push('tax=' + state.taxPct);
    q.push('inc=' + (state.taxIncluded ? 1 : 0));
    q.push('tm=' + state.targetMarginPct);
    q.push('tier=' + activeTier);
    q.push('t=' + state.tiers.map(function (t) {
      return [t.units, t.material, t.packaging, t.labor, t.lossPct, t.price].join(':');
    }).join(','));
    return q.join('&');
  }

  function applyQuery() {
    if (!window.URLSearchParams) return null;
    var p = new URLSearchParams(window.location.search);
    if (!p.has('t')) return null;
    var parts = String(p.get('t')).split(',');
    if (parts.length !== 4) return null;
    var st = cloneDefaults();
    st.channel = p.get('ch') === 'stripe' ? 'stripe' : 'etsy';
    st.taxPct = Math.min(100, nonNeg(p.get('tax')));
    st.taxIncluded = p.get('inc') === '1';
    st.targetMarginPct = Math.min(99, nonNeg(p.get('tm')));
    var ok = true;
    parts.forEach(function (seg, i) {
      var f = seg.split(':').map(Number);
      if (f.length !== 6 || f.some(function (x) { return !isFinite(x); })) { ok = false; return; }
      st.tiers[i] = {
        units: Math.max(1, Math.round(f[0])), material: Math.max(0, f[1]), packaging: Math.max(0, f[2]),
        labor: Math.max(0, f[3]), lossPct: Math.min(100, Math.max(0, f[4])), price: Math.max(0, f[5])
      };
    });
    if (!ok) return null;
    writeState(st);
    var ti = Number(p.get('tier'));
    setActiveTier(isFinite(ti) ? ti : 0);
    return st;
  }

  /* ------------------------------------------------------------------ toast */
  function toast(msg) {
    var el = $('#toast');
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.hidden = true; }, 2200);
  }

  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { toast(done); }, function () { fallbackCopy(text, done); });
    } else { fallbackCopy(text, done); }
  }
  function fallbackCopy(text, done) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); toast(done); } catch (e) { toast('Copy failed — select the text manually.'); }
    document.body.removeChild(ta);
  }

  function summaryText() {
    if (!lastResult) return '';
    var r = lastResult.active, st = lastResult.state;
    var lines = [];
    lines.push('FavorTier — Tier ' + (activeTier === 3 ? '250+' : activeTier + 1) + ' (' + r.units + ' units)');
    lines.push('Channel: ' + r.channelName + ' · Sales tax ' + pctPlain(st.taxPct) + (st.taxIncluded ? ' (included in price)' : ' (added on top)') + ' · Target margin ' + pctPlain(st.targetMarginPct));
    lines.push('List price per unit: ' + money(r.price));
    lines.push('Cost per unit (incl. ' + pct(r.lossPct) + ' loss): ' + money(r.cogsUnit));
    lines.push('Fees per unit: ' + money(r.feeUnit));
    lines.push('Profit per unit: ' + money(r.profitUnit) + ' (' + pct2(r.margin) + ' margin) — ' + r.status);
    lines.push('Breakeven price: ' + (r.breakevenPrice == null ? '—' : money(r.breakevenPrice)));
    lines.push('Price at target margin: ' + (r.targetPrice == null ? '—' : money(r.targetPrice)));
    lines.push('Profit per order: ' + money(r.orderProfit) + ' on ' + money(r.orderSubtotal));
    lines.push('Estimate only — not tax or financial advice. ' + (window.FAVORTIER_CONFIG && window.FAVORTIER_CONFIG.siteUrl || ''));
    return lines.join('\n');
  }

  /* ------------------------------------------------------------------ slots */
  function renderSlots() {
    var CFG = window.FAVORTIER_CONFIG || {};

    var promo = CFG.promoCard || {};
    var promoSlot = document.getElementById('promo-slot');
    if (promoSlot) {
      if (promo.enabled && promo.url) {
        promoSlot.hidden = false; promoSlot.setAttribute('data-slot-state', 'active');
        var bullets = Array.isArray(promo.bullets) && promo.bullets.length
          ? '<ul class="promo-bullets">' + promo.bullets.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : '';
        promoSlot.innerHTML =
          '<aside class="promo-card" id="promo-card" aria-label="' + esc(promo.title || 'Recommended product') + '">' +
            '<div class="promo-body">' +
              '<span class="promo-badge">' + esc(promo.kicker || 'Recommended') + '</span>' +
              '<h3 class="promo-title">' + esc(promo.title || '') + '</h3>' +
              '<p class="promo-desc">' + esc(promo.description || '') + '</p>' + bullets +
              (promo.note ? '<p class="promo-note">' + esc(promo.note) + '</p>' : '') +
            '</div>' +
            '<div class="promo-action"><a class="btn btn-primary" id="promo-cta" href="' + esc(promo.url) + '" target="_blank" rel="' + esc(promo.rel || 'noopener sponsored') + '">' + esc(promo.ctaLabel || 'Check it out') + '</a></div>' +
          '</aside>';
      } else { promoSlot.hidden = true; promoSlot.setAttribute('data-slot-state', 'off'); promoSlot.innerHTML = ''; }
    }

    var aff = CFG.affiliateCard || {};
    var affSlot = document.getElementById('affiliate-slot');
    if (affSlot) {
      if (aff.enabled && aff.url) {
        affSlot.hidden = false; affSlot.setAttribute('data-slot-state', 'active');
        affSlot.innerHTML =
          '<aside class="affiliate-inset" id="affiliate-card" aria-label="' + esc(aff.tag || "Editor's tip") + '">' +
            '<p class="affiliate-line">' +
              '<span class="affiliate-tag">' + esc(aff.tag || "Editor's tip") + '</span> ' +
              '<strong>' + esc(aff.question || '') + '</strong> ' +
              '<span>' + esc(aff.text || '') + '</span> ' +
              '<a class="affiliate-cta" id="affiliate-cta" href="' + esc(aff.url) + '" target="_blank" rel="' + esc(aff.rel || 'sponsored noopener') + '">' + esc(aff.ctaLabel || 'Try free →') + '</a>' +
            '</p>' +
            '<p class="affiliate-note" id="affiliate-disclosure">' + esc(aff.note || 'Affiliate link — we may earn a commission at no extra cost to you.') + '</p>' +
          '</aside>';
      } else { affSlot.hidden = true; affSlot.setAttribute('data-slot-state', 'off'); affSlot.innerHTML = ''; }
    }

    var ll = CFG.listingLink || {};
    var llSlot = document.getElementById('listing-link');
    if (llSlot) {
      if (ll.enabled && ll.url) {
        llSlot.hidden = false;
        llSlot.innerHTML = '<a id="listing-gumroad-link" href="' + esc(ll.url) + '" target="_blank" rel="' + esc(ll.rel || 'noopener sponsored') + '" data-goatcounter-click="cta:event-favor-pricing-calc:gumroad">' + esc(ll.label || '') + '</a>' +
          (ll.cwsUrl ? ' · <a id="listing-cws-link" href="' + esc(ll.cwsUrl) + '" target="_blank" rel="noopener" data-goatcounter-click="cta:event-favor-pricing-calc:cws">' + esc(ll.cwsLabel || 'Install free on Chrome Web Store →') + '</a>' : '');
      } else { llSlot.hidden = true; llSlot.innerHTML = ''; }
    }
  }

  /* ------------------------------------------------------------------- init */
  function init() {
    renderSlots();

    /* Tabs */
    $all('.tier-tab').forEach(function (btn) {
      btn.addEventListener('click', function () {
        setActiveTier(Number(btn.getAttribute('data-tier')));
        render();
      });
      btn.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          e.preventDefault();
          var next = activeTier + (e.key === 'ArrowRight' ? 1 : -1);
          next = (next + 4) % 4;
          setActiveTier(next);
          render();
          var nb = $('.tier-tab[data-tier="' + next + '"]');
          if (nb) nb.focus();
        }
      });
    });

    /* Live recalculation */
    var form = $('#favor-form');
    if (form) {
      form.addEventListener('input', function () { render(); });
      form.addEventListener('change', function () { render(); });
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        render();
        var rc = $('#result-card');
        if (rc && rc.scrollIntoView) rc.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    }
    $all('.global-settings input, .global-settings select').forEach(function (el) {
      el.addEventListener('input', function () { render(); });
      el.addEventListener('change', function () { render(); });
    });
    $all('input[name="channel"]').forEach(function (el) {
      el.addEventListener('change', function () { render(); });
    });

    var resetBtn = $('#reset-btn');
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        writeState(cloneDefaults());
        setActiveTier(DEFAULTS.activeTier);
        render();
        toast('Reset to the sample worksheet.');
      });
    }

    var copyLink = $('#copy-link');
    if (copyLink) {
      copyLink.addEventListener('click', function () {
        var st = readState();
        var url = (window.FAVORTIER_CONFIG && window.FAVORTIER_CONFIG.siteUrl ? window.FAVORTIER_CONFIG.siteUrl : window.location.origin + window.location.pathname) + '?' + serializeQuery(st);
        copyText(url, 'Share link copied.');
      });
    }
    var copyResult = $('#copy-result');
    if (copyResult) {
      copyResult.addEventListener('click', function () { copyText(summaryText(), 'Result copied.'); });
    }

    /* Share links in the footer */
    $all('.share-btn').forEach(function (b) { b.addEventListener('click', function () { copyText(summaryText(), 'Copied.'); }); });

    /* Initial state: URL query > localStorage > defaults */
    var applied = applyQuery();
    if (!applied) {
      var saved = loadLocal();
      if (saved) { writeState(saved); } else { writeState(cloneDefaults()); }
      setActiveTier(DEFAULTS.activeTier);
    }
    render();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
