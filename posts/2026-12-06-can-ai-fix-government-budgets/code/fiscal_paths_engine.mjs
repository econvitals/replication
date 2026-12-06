/* Fiscal Paths — the engine. Pure arithmetic on data/fiscal.json; no DOM. The comment here defines every number.

   One run = country × baseline × growth rule × assumption × settings.
     assumption A = { mode: 'delta' | 'level', g, rho }  — productivity-driven change in real GDP growth every year from
                    2027 (or a level of real growth, the gap to the baseline treated as productivity), and rho = the rise
                    in the market interest rate on new debt per point of extra growth (0 … 1).
     settings S   = { cons, lr, fb, fbRef, health, sfa, start, phase } — start = first year of the growth change (2027
                    or 2031), phase = years over which it phases in (0 = at once, 5, 10); central-bank holdings counted as short-term debt; market rates
                    after a baseline ends ('today' | 'converge'); debt-to-rate feedback (bp per point of debt, or 'ec');
                    what feedback is measured against ('base' = the no-change path, 'level' = 2026 debt); and how much of
                    health spending rises with productivity ('gdp' all of it, 'half', 'none').

   Labor supply is never varied: every growth change is productivity, so it raises wages and GDP per person.

   A BASELINE is a published projection (IMF WEO or Article IV, European Commission, CBO, OBR, a national ministry or
   fiscal council), carried annually from 2026 to its last year and extended to 2056 by this engine:
       after its end, real growth and inflation stay at their last values; the primary balance stays at its last value
       (rule 'flat') or falls by the further rise in age-related spending (every other rule); the effective interest
       rate stays at the source's last-year rate (S.lr 'hold', the default), moves in a straight line to 2% real plus
       the source's last inflation rate by 2056 ('converge'), or drifts toward today's 10-year yield as maturing debt
       is refinanced ('today'); and the
       source's other debt flows (its stock-flow adjustment, averaged over its last three years) continue, fade out
       over ten years, or stop (setting S.sfa).
   'Flat' is the source as published. Every other rule includes rising age-related spending throughout: for the few
   sources that leave ageing out (includes_ageing = false), it is added from their first year.

   Debt dynamics (shares of GDP in percent; rates and growth as decimals), t = 2027 … 2056:
       d_t   = d_{t-1} (1 + i_t) / (1 + n_t) − pb_t + sfa_t
       ni_t  = i_t d_{t-1} / (1 + n_t)                      net interest
       rni_t = ni_t − π_t d_{t-1} / (1 + n_t)               real net interest
   n = nominal GDP growth, pb = primary balance, sfa = the baseline's own stock-flow adjustment, defined so that a run
   with no change reproduces the baseline's debt path exactly (for 'flat', and for every rule when the source includes
   ageing). sfa holds flows outside the primary balance: interest income on government assets (where a source's
   interest is gross), policy lending, off-budget spending. After a baseline ends it follows the S.sfa setting.

   The effective rate:  i_t = i^base_t + Δi_t,   Δi_t = (1 − α) Δi_{t-1} + α φ Δm_t   (after a baseline ends i^base
   follows S.lr, above; under 'today' it moves as (1 − α_head) i^base_{t-1} + α_head φ y10, maturing debt refinanced at
   today's 10-year yield. The faster consolidated α applies only to CHANGES in rates, because central-bank reserves pay
   the policy rate, which moves with a shock but is not the 10-year yield). α = the share of the debt repriced each year (α_head without, α_cons with
   central-bank holdings counted as short-term debt); φ = net ÷ gross debt for the
   IMF gross-debt line, whose interest is net interest (1 for every other baseline). The change in the market
   rate on new debt is
       Δm_t = ρ Δg_t                                        the rate response to growth
            + β (d_{t-1} − ref_{t-1}) / 100                 debt feedback, β in basis points per point of debt
   or, for 'ec', 0.06 × max(0, D − 90) − 0.06 × max(0, D_ref − 90) points (the Commission's high-debt risk premium),
   where D is debt shifted to the gross general-government level for baselines that measure net or federal debt
   (gross_offset = IMF gross debt in 2026 minus the baseline's own 2026 debt). The growth-driven change reprices at α
   (consolidated if chosen, since policy rates move too); the debt premium reprices only as market debt rolls over
   (α_head). For the IMF debt sustainability tables, whose interest is gross but whose shocks should move net interest,
   the change is scaled by net ÷ gross debt (phi_shock).
   Spending shares used by the growth rules (pensions, near-term fixed spending, health) follow their baseline path
   year by year where one is published (CBO; the Ageing Report, OBR and IGR paths), otherwise a single level.

   Growth rules — how faster real growth moves the primary balance (revenue a constant share of GDP except 'drag'):
     flat   — no channel; after the baseline ends the primary balance stays flat.
     ageing — no channel; after the baseline ends the primary balance falls with further age-related spending.
     index  — ageing, plus: price-indexed pensions fall relative to GDP (window K: the long-run cut is about K/2 × the
              growth gap); spending fixed in cash or real terms for fixed_h years is not raised (and keeps its gain);
              and the part of health spending set by the health switch does not rise with productivity.
     drag   — index, plus revenue rising (1 + drag) for 1 with real income (bracket creep).
     upper  — index, but "other" spending (other_o, % of GDP) is held flat in real terms for all thirty years (the OBR's
              upper bound); any near-term fixed spending beyond it follows the index rule. The UK's other_o is calibrated
              so that the page reproduces the OBR's +0.4-point productivity scenario.
   U.S. option (S.nfhold): on the IMF's U.S. gross-debt baselines, state, local and other non-federal debt is held at its
   2026 share of GDP instead of rising as the IMF projects (the builder's us_nonfed_hold; IMF CR 26/76 Table 3).
   Defense add-on (S.defense, any rule): defense rises in a straight line from its 2026 share of GDP (NATO's 2026
   estimates; national figures for Japan, Australia and Korea) to 3.5% ('core') or 5% ('all', counting the 1.5% of
   related spending as entirely new) in 2035 and stays there, paid for by borrowing. It assumes the baseline holds
   defense at its 2026 share, so it double-counts any increase a baseline already includes.

   The fiscal gap is the permanent change in the primary balance from 2027 that brings debt in 2056 back to its 2026
   level; with debt feedback the dynamics are not linear, so it is solved by bisection.
*/

export const BASELINES = [
  { id: 'imf_net', label: 'IMF, net debt', short: 'IMF net' },
  { id: 'imf_gross', label: 'IMF, gross debt', short: 'IMF gross' },
  { id: 'ec_dsm', label: 'European Commission', short: 'EC' },
  { id: 'bruegel_rules', label: 'EU fiscal rules path (Bruegel)', short: 'EU rules path' },
  { id: 'national', label: 'National official', short: 'National' },
  { id: 'national_alt', label: 'National, alternative case', short: 'National alt.' },
  { id: 'national_alt2', label: 'National, second alternative', short: 'National alt. 2' },
];
export const RULES = [
  { id: 'flat', label: 'Primary balance flat', short: 'Flat' },
  { id: 'ageing', label: 'Flat + ageing costs', short: 'Ageing' },
  { id: 'index', label: 'Indexation rules', short: 'Indexation' },
  { id: 'drag', label: 'Indexation + bracket creep', short: 'Index + drag' },
  { id: 'upper', label: 'Upper bound (other spending fixed real)', short: 'Upper bound' },
];
export const DELTAS = [-1, -0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2];
export const LEVELS = [0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3];
export const RHOS = [0, 0.25, 0.5, 0.75, 1];
export const FBS = [
  { id: 0, label: 'None' }, { id: 1, label: '1 bp' }, { id: 2, label: '2 bp' }, { id: 2.5, label: '2.5 bp' }, { id: 4, label: '4 bp' },
  { id: 'ec', label: '6 bp above 90% (EC stress test)' },
];
export const SFAS = [
  { id: 'carry', label: 'Continue' }, { id: 'fade', label: 'Fade out over 10 years' }, { id: 'stop', label: 'Stop' },
];
export const STARTS = [{ id: 2027, label: '2027' }, { id: 2031, label: '2031' }];
export const PHASES = [{ id: 0, label: 'At once' }, { id: 5, label: 'Over 5 years' }, { id: 10, label: 'Over 10 years' }];
export const DEFENSES = [
  { id: 'none', label: 'As in the baseline' }, { id: 'core', label: 'NATO core 3.5% by 2035' }, { id: 'all', label: 'NATO 5% by 2035 (all new)' },
];
export const HEALTHS = [
  { id: 'gdp', label: 'Grows with GDP' }, { id: 'half', label: 'Half does not' }, { id: 'none', label: 'Does not rise with productivity' },
];

const Y0 = 2026, YEND = 2056, HIST0 = 2020;
export const YEARS = Array.from({ length: YEND - HIST0 + 1 }, (_, k) => HIST0 + k);

let DATA = null;
export function setData(d) { DATA = d; CACHE.clear(); }
export const country = iso => DATA.countries.find(c => c.iso === iso);
const source = (iso, base, S) => {
  const all = country(iso).sources || [];
  if (S && S.nfhold) { const h = all.find(s => s.id === base + '__nfhold'); if (h) return h; }   // U.S. option
  return all.find(s => s.id === base);
};

export const concept = (iso, base) => { const s = source(iso, base); return s ? s.concept : ''; };
export const sourceInfo = (iso, base) => source(iso, base) || null;
export const available = (iso, base) => !!source(iso, base);
export function unavailableWhy(iso, base) {
  if (base === 'imf_net') return 'Net debt is near zero here (large public pension and other fund assets), so a net-debt interest rate means nothing: use IMF, gross debt';
  if (base === 'ec_dsm' || base === 'bruegel_rules') return 'European Commission projections cover EU members only';
  if (base === 'national_alt' || base === 'national_alt2') return 'No alternative national case loaded';
  if (base === 'national') return 'No national long-term projection loaded';
  return 'Not available for this country';
}

/* ------------------------------------------------------------------ the baseline, extended to 2056 */
function ageingAt(c, y) {             // cumulative rise in age-related spending since 2026, % of GDP
  const A = c.ageing;
  if (!A || !A.years.length) return 0;
  if (y <= A.years[0]) return A.change[0];
  for (let k = 0; k < A.years.length - 1; k++) {
    if (y <= A.years[k + 1]) { const f = (y - A.years[k]) / (A.years[k + 1] - A.years[k]); return A.change[k] + f * (A.change[k + 1] - A.change[k]); }
  }
  return A.change[A.change.length - 1];
}

function baseline(c, src, rule, S) {
  const p = c.params, T = YEND - Y0;
  const alpha = S.cons ? p.alpha_cons : p.alpha_head;
  const phi = src.phi === 'netgross' ? c.phi_netgross : 1;
  const phiShock = (src.phi_shock || src.phi) === 'netgross' ? c.phi_netgross : 1;
  const B = { d0: src.debt[0], pb: [], g: [], infl: [], i: [], sfa: [], alpha, alphaHead: p.alpha_head, phi, phiShock };
  const end = src.years[src.years.length - 1];
  let dPrev = src.debt[0], iPrev = null, sfaAfter = null, iEnd = null;
  const k = y => y - src.years[0];
  const pbEnd = src.pb[k(end)], gEnd = src.g[k(end)], piEnd = src.infl[k(end)];
  for (let t = 1; t <= T; t++) {
    const y = Y0 + t;
    let g, pi, pb, i, sfa = 0;
    if (y <= end) {
      g = src.g[k(y)]; pi = src.infl[k(y)]; pb = src.pb[k(y)];
      if (src.includes_ageing === false && rule !== 'flat') pb -= ageingAt(c, y) - ageingAt(c, src.years[0]);
      const n = (1 + g / 100) * (1 + pi / 100) - 1, ni = src.ni[k(y)], d = src.debt[k(y)];
      i = ni * (1 + n) / dPrev;
      sfa = d - dPrev / (1 + n) - ni + pb;
      dPrev = d;
    } else {
      const mode = S.sfa || 'carry';
      if (sfaAfter === null) { const w = B.sfa.slice(-3); sfaAfter = mode !== 'stop' && w.length ? w.reduce((x, y) => x + y, 0) / w.length : 0; }
      sfa = mode === 'fade' ? sfaAfter * Math.max(0, 1 - (y - end) / 10) : sfaAfter;
      g = gEnd; pi = piEnd;
      pb = pbEnd - (rule === 'flat' ? 0 : ageingAt(c, y) - ageingAt(c, src.includes_ageing === false ? src.years[0] : end));
      if (iEnd === null) iEnd = iPrev;                                  // the source's own rate in its last year
      const lr = S.lr || 'hold';
      if (lr === 'today') i = (1 - p.alpha_head) * iPrev + p.alpha_head * phi * (c.y10.y10 / 100);   // maturing debt refinanced at today's 10-year yield
      else if (lr === 'converge') i = iEnd + (phi * (0.02 + pi / 100) - iEnd) * (y - end) / Math.max(1, YEND - end);   // straight line to 2% real + inflation in 2056
      else i = iEnd;                                                    // hold the source's last rate
    }
    iPrev = i;
    B.g.push(g); B.infl.push(pi); B.pb.push(pb); B.i.push(i); B.sfa.push(sfa);
  }
  return B;
}

/* ------------------------------------------------------------------ the core recursion */
const ecPrem = d => 0.06 * Math.max(0, d - 90);           // points

function core(c, src, B, rule, A, S, ref, extraPb) {
  const p = c.params, T = YEND - Y0;
  const P = src.pension ?? (c.paths && c.paths.pension) ?? p.pension;
  const Q = src.fixed_q ?? p.fixed_q;
  const H = src.health ?? (c.paths && c.paths.health) ?? p.health;
  const at = (v, t) => Array.isArray(v) ? v[Math.min(t, v.length - 1)] : v;     // shares by year from 2026
  const rev = src.rev ?? p.rev;
  const gOff = src.gross_offset || 0;                                          // net or federal debt -> gross general government
  const hShare = S.health === 'none' ? 1 : S.health === 'half' ? 0.5 : 0;
  const W = [1];
  const out = { debt: [B.d0], deficit: [], pd: [], ni: [], rni: [], rg: [], g: [], i: [] };
  let d = B.d0, di = 0, dif = 0;
  const fb = S.fb;
  for (let t = 1; t <= T; t++) {
    const gb = B.g[t - 1], pi = B.infl[t - 1];
    const y = Y0 + t, st = S.start || 2027, ph = S.phase || 0;
    const ramp = y < st ? 0 : ph ? Math.min(1, (y - st + 1) / ph) : 1;     // when the change starts, and its phase-in
    const dg = ramp * (A.mode === 'level' ? A.g - gb : A.g);
    W.push(W[t - 1] * (1 + (gb + dg) / 100) / (1 + gb / 100));
    const n = (1 + (gb + dg) / 100) * (1 + pi / 100) - 1;
    const dm = A.rho * dg / 100;                                 // decimal: the growth-driven change in rates
    let dmf = 0;                                                  // the debt-driven premium on new market debt
    if (fb && ref) {
      const r = ref[t - 1];
      dmf = fb === 'ec' ? (ecPrem(d + gOff) - ecPrem(r + gOff)) / 100 : fb * (d - r) / 10000;
    }
    di = (1 - B.alpha) * di + B.alpha * B.phiShock * dm;          // reprices with policy rates too (consolidated α)
    dif = (1 - B.alphaHead) * dif + B.alphaHead * B.phiShock * dmf;  // a risk premium reaches only new market debt
    const i = B.i[t - 1] + di + dif;
    let dpb = Array.isArray(extraPb) ? (extraPb[t-1]||0) : (extraPb || 0); if (S.extra) dpb += S.extra[t-1]||0;
    if (rule === 'index' || rule === 'drag' || rule === 'upper') {
      const Wt = W[t];
      const priceK = K => { let s = 0; for (let k = 0; k <= K; k++) s += (t - k >= 0 ? W[t - k] : 1); return s / (K + 1) / Wt; };
      let Rp = 1;
      const ptype = src.ptype || p.ptype, fullShare = src.full_share ?? p.full_share;
      if (ptype === 'price') Rp = priceK(p.K);
      else if (ptype === 'price_full') Rp = 1 / Wt;
      else if (ptype === 'mixed_can') Rp = fullShare / Wt + (1 - fullShare) * priceK(p.K);
      dpb += at(P, t) * (1 - Rp);
      if (rule === 'upper') dpb += p.other_o * (1 - 1 / Wt) + Math.max(0, at(Q, t) - p.other_o) * (1 - 1 / W[Math.min(t, S.fixedH ?? p.fixed_h)]);
      else dpb += at(Q, t) * (1 - 1 / W[Math.min(t, S.fixedH ?? p.fixed_h)]);
      dpb += at(H, t) * hShare * (1 - 1 / Wt);
      if (rule === 'drag') dpb += rev * (Math.pow(Wt, p.drag) - 1);
    }
    if (S.defense && S.defense !== 'none') {                    // defense rises linearly from its 2026 share to the target in 2035
      const target = S.defense === 'all' ? 5 : 3.5;
      dpb -= Math.max(0, target - p.defense) * Math.min(1, (y - Y0) / (2035 - Y0));
    }
    const pb = B.pb[t - 1] + dpb;
    const ni = i * d / (1 + n);
    const rni = ni - (pi / 100) * d / (1 + n);
    const dNew = d * (1 + i) / (1 + n) - pb + B.sfa[t - 1];
    out.debt.push(dNew); out.ni.push(ni); out.rni.push(rni); out.pd.push(-pb); out.deficit.push(ni - pb);
    out.rg.push((i - n) * 100); out.g.push(gb + dg); out.i.push(i * 100);
    d = dNew;
  }
  return out;
}

/* ------------------------------------------------------------------ one run, with a small cache */
const CACHE = new Map();
export function run(iso, base, rule, A, S) {
  const key = JSON.stringify([iso, base, rule, A, S]);
  if (CACHE.has(key)) return CACHE.get(key);
  const r = runUncached(iso, base, rule, A, S);
  if (CACHE.size > 5000) CACHE.clear();
  CACHE.set(key, r);
  return r;
}

function runUncached(iso, base, rule, A, S) {
  const c = country(iso), src = source(iso, base, S);
  if (!src) return { ok: false, why: unavailableWhy(iso, base), iso, base, rule, A };
  const B = baseline(c, src, rule, S);
  let ref = null;
  if (S.fb) {
    if (S.fbRef === 'level') ref = Array(YEND - Y0).fill(B.d0);
    else ref = core(c, src, B, rule, { mode: 'delta', g: 0, rho: 0 }, { ...S, fb: 0 }, null, 0).debt.slice(0, YEND - Y0);
  }
  const o = core(c, src, B, rule, A, S, ref, 0);
  // the fiscal gap: bisection on a permanent change in the primary balance
  let lo = -15, hi = 15;
  const endDebt = x => core(c, src, B, rule, A, S, ref, x).debt[YEND - Y0];
  if (endDebt(lo) < B.d0 || endDebt(hi) > B.d0) { /* outside ±15: leave unbounded */ lo = hi = NaN; }
  else for (let it = 0; it < 50; it++) { const mid = (lo + hi) / 2; if (endDebt(mid) > B.d0) lo = mid; else hi = mid; }
  const gap = (lo + hi) / 2;

  const out = { ok: true, iso, base, rule, A, concept: src.concept, label: src.label, years: [], debt: [], deficit: [], pd: [], ni: [], rni: [], rg: [], g: [], i: [] };
  const H = src.hist || {};
  for (let y = HIST0; y <= Y0; y++) {
    const k = H.years ? H.years.indexOf(y) : -1;
    const v = key => (k >= 0 && H[key] ? H[key][k] : null);
    const at0 = y === Y0;                                          // 2026 = the source's own first year
    out.years.push(y); out.debt.push(at0 ? B.d0 : v('debt'));
    out.deficit.push(at0 && src.ni[0] != null ? src.ni[0] - src.pb[0] : v('deficit'));
    out.pd.push(at0 ? -src.pb[0] : v('pd'));
    out.ni.push(at0 ? src.ni[0] : v('ni')); out.rni.push(v('rni')); out.rg.push(v('rg')); out.g.push(null); out.i.push(null);
  }
  for (let t = 1; t <= YEND - Y0; t++) {
    out.years.push(Y0 + t);
    for (const key of ['debt']) out[key].push(o[key][t]);
    for (const key of ['deficit', 'pd', 'ni', 'rni', 'rg', 'g', 'i']) out[key].push(o[key][t - 1]);
  }
  out.gap = gap;
  out.srcEnd = src.years[src.years.length - 1];
  out.metrics = metrics(out);
  return out;
}

const at = (o, y, k = 'debt') => o[k][o.years.indexOf(y)];
function metrics(o) {
  const slope = (a, b) => (at(o, b) - at(o, a)) / (b - a);
  return {
    debt10: at(o, 2036), debt25: at(o, 2051), debt30: at(o, 2056),
    chg10: at(o, 2036) - at(o, 2026), chg30: at(o, 2056) - at(o, 2026),
    slope10: slope(2034, 2038), slope25: slope(2049, 2053), slope30: slope(2052, 2056),
    gap: o.gap,
    def10: at(o, 2036, 'deficit'), def30: at(o, 2056, 'deficit'), pd10: at(o, 2036, 'pd'), pd30: at(o, 2056, 'pd'),
    ni10: at(o, 2036, 'ni'), ni30: at(o, 2056, 'ni'), rni10: at(o, 2036, 'rni'), rni30: at(o, 2056, 'rni'),
    i30: at(o, 2056, 'i'), rg30: at(o, 2056, 'rg'),
  };
}

export const METRICS = [
  { id: 'debt10', label: 'Debt in 2036 (year 10)', unit: '% of GDP' },
  { id: 'debt25', label: 'Debt in 2051 (year 25)', unit: '% of GDP' },
  { id: 'debt30', label: 'Debt in 2056 (year 30)', unit: '% of GDP' },
  { id: 'chg10', label: 'Change in debt, 2026–2036', unit: 'points of GDP' },
  { id: 'chg30', label: 'Change in debt, 2026–2056', unit: 'points of GDP' },
  { id: 'slope10', label: 'Debt change per year around year 10 (2034–2038)', unit: 'points of GDP a year' },
  { id: 'slope25', label: 'Debt change per year around year 25 (2049–2053)', unit: 'points of GDP a year' },
  { id: 'slope30', label: 'Debt change per year at year 30 (2052–2056)', unit: 'points of GDP a year' },
  { id: 'gap', label: 'Fiscal gap (30 years)', unit: '% of GDP, every year from 2027' },
  { id: 'vsbase10', label: 'Debt in 2036 vs. no change in growth', unit: 'points of GDP' },
  { id: 'vsbase30', label: 'Debt in 2056 vs. no change in growth', unit: 'points of GDP' },
  { id: 'def10', label: 'Deficit in 2036', unit: '% of GDP' },
  { id: 'def30', label: 'Deficit in 2056', unit: '% of GDP' },
  { id: 'pd10', label: 'Primary deficit in 2036', unit: '% of GDP' },
  { id: 'pd30', label: 'Primary deficit in 2056', unit: '% of GDP' },
  { id: 'ni10', label: 'Net interest in 2036', unit: '% of GDP' },
  { id: 'ni30', label: 'Net interest in 2056', unit: '% of GDP' },
  { id: 'rni10', label: 'Real net interest in 2036', unit: '% of GDP' },
  { id: 'rni30', label: 'Real net interest in 2056', unit: '% of GDP' },
  { id: 'i30', label: 'Effective interest rate in 2056', unit: 'percent' },
  { id: 'rg30', label: 'Interest rate minus growth in 2056', unit: 'points' },
];

export function metricValue(o, id, S) {
  if (!o.ok) return null;
  if (id === 'vsbase30' || id === 'vsbase10') {
    const b = run(o.iso, o.base, o.rule, { mode: 'delta', g: 0, rho: 0 }, S);
    return id === 'vsbase30' ? o.metrics.debt30 - b.metrics.debt30 : o.metrics.debt10 - b.metrics.debt10;
  }
  return o.metrics[id];
}
