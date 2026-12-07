// The other ten economies in Table 4, on the Global Fiscal Explorer's cross-country engine (code/fiscal_paths_engine.mjs,
// the page's engine.js with two additions: S.extra, a per-year change in the primary balance, and S.fixedH, an override of
// how long spending fixed in cash or real terms stays fixed). Data: data/fiscal_paths_data.json (the page's data, frozen).
// Good: rates do not rise (rho 0), fixed spending held through 2056 (fixedH 30). Base: rates rise one for one (rho 1),
// fixed spending held through 2031 (fixedH 5). Bad: base + the U.S. bad case's budget cost (output/us_bad_case_cost.json)
// with its U.S. Social Security part replaced by the country's own pension response to the lower wages (the engine's
// pensionShock; revised 2026-12-06). The engine is the page's engine.js as of that day, unchanged.
// Common: rule 'drag' (indexation + bracket creep), central-bank holdings as short-term debt, 2 bp debt feedback vs. the
// no-change path, health grows with GDP, the source's last interest rate held after it ends, other flows continue.
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import * as E from './fiscal_paths_engine.mjs';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const D = JSON.parse(fs.readFileSync(path.join(HERE, '../data/fiscal_paths_data.json')));
const COST = JSON.parse(fs.readFileSync(path.join(HERE, '../output/us_bad_case_cost.json')));
E.setData(D);
E.setAiCases(COST);
const S0 = { cons: true, lr: 'hold', fb: 2, fbRef: 'base', health: 'gdp', sfa: 'carry', start: 2027, phase: 0, defense: 'none', nfhold: false };
const at = (o, y) => o.debt[o.years.indexOf(y)];
const LIST = [['AUS','national'],['CAN','national'],['FRA','national'],['DEU','imf_net'],['ITA','national'],['JPN','national'],['KOR','national'],['NLD','national'],['ESP','national'],['GBR','national']];
const out = {};
for (const [iso, base] of LIST) {
  const nc = E.run(iso, base, 'drag', { mode: 'delta', g: 0, rho: 0 }, S0);
  const d26 = at(nc, 2026);
  const gs = nc.g.filter((v, i) => nc.years[i] >= 2027 && v != null);
  const r = { gap: nc.gap, d26, gavg: gs.reduce((a, b) => a + b, 0) / gs.length };
  for (const [nm, fixedH, rho, shock] of [['good', 30, 0, 0], ['base', 5, 1, 0], ['bad', 5, 1, 1]]) {
    const S = { ...S0, fixedH, shock };
    const end = g => at(E.run(iso, base, 'drag', { mode: 'delta', g, rho }, S), 2056);
    let lo = 0, hi = 5, need;
    if (end(lo) <= d26) need = 0;
    else if (end(hi) > d26) need = null;
    else { for (let k = 0; k < 50; k++) { const m = (lo + hi) / 2; if (end(m) > d26) lo = m; else hi = m; } need = (lo + hi) / 2; }
    r['need_' + nm] = need;
  }
  out[iso] = r;
}
fs.writeFileSync(path.join(HERE, '../output/countries.json'), JSON.stringify(out, null, 1));
for (const [iso, r] of Object.entries(out)) console.log(iso, r.gavg.toFixed(2), r.gap.toFixed(2), r.need_good.toFixed(2), r.need_base.toFixed(2), r.need_bad.toFixed(2));
