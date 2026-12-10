/* The AI Monitor's industry figures as the PAGE computes them: the site's own engine, industries-engine.js,
   run on the same data file, with the settings the Jobs tab's industryFacts() uses (lab/ai-monitor/tab-jobs.js
   on econvitals.org). Writes output/site_ind_groups.csv, site_ind_sectors.csv and site_ind_booms.csv, which
   check.json compares with industries.py's numbers.

     node site_ind.mjs <industries.json> <booms-sic.json> <output folder>

   industries.py calls this. The engine is fetched from https://econvitals.org/tools/trend-gaps/industries-engine.js
   (Node 18+, which has fetch); set ECONVITALS_ENGINE to a local copy's path to use that instead (in the site's
   repository: tools/trend-gaps/industries-engine.js). The page rounds Figure 1's points to two decimals and the
   older-classification counts to two; this writes the engine's numbers unrounded. */
import { readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [dataPath, sicPath, outDir] = process.argv.slice(2);
if (!outDir) { console.error('usage: node site_ind.mjs <industries.json> <booms-sic.json> <output folder>'); process.exit(2); }

const ENGINE_URL = 'https://econvitals.org/tools/trend-gaps/industries-engine.js';
let E, from;
if (process.env.ECONVITALS_ENGINE) {
  from = resolve(process.env.ECONVITALS_ENGINE);
  E = await import(pathToFileURL(from).href);
} else {
  const r = await fetch(ENGINE_URL, { headers: { 'User-Agent': 'econvitals-replication (feedback@econvitals.org)' } });
  if (!r.ok) throw new Error(`${ENGINE_URL}: HTTP ${r.status}`);
  const src = await r.text();
  E = await import('data:text/javascript;charset=utf-8,' + encodeURIComponent(src));
  from = ENGINE_URL;
}

const D = JSON.parse(readFileSync(dataPath, 'utf8'));
let sic = null;
try { sic = JSON.parse(readFileSync(sicPath, 'utf8')); } catch (e) { sic = null; }

/* ---- industryFacts(), its arithmetic only ---------------------------------------------------------- */
const FIG_GROUPS = ['gpt10', 'gpt5', 'fel10', 'goldman', 'tech', 'rest'];
const SECTORS = [
  [['5132', '5415', '518', '51929', '3341'], 'Computer and software'], [['521', '522', '523'], 'Banking, credit and investment'],
  [['524'], 'Insurance'], [['5412'], 'Accounting, tax and payroll'], [['561'], 'Office support and call centers'],
  [['5131', '5161', '5162'], 'Publishing and media']];

const P = E.makePanel(D);
const a = P.idx(P.last), N = P.N;
const model = E.fitWindow(P, P.idx('2015-03'), P.idx('2020-02'));
const tab = E.gapTable(P, model, true), w = E.weights(P, a);
const mem = Object.fromEntries(D.groups.map(g => [g.id, g.members.map(c => P.col.get(c)).filter(j => j != null)]));
const paths = {};
for (const id of FIG_GROUPS) if (mem[id]) paths[id] = E.groupPath(tab, mem[id], w, P.T);

const csv = (file, head, rows) => writeFileSync(join(outDir, file),
  [head.join(','), ...rows.map(r => r.map(v => (v == null || (typeof v === 'number' && !isFinite(v)) ? '' : typeof v === 'number' ? String(+v.toFixed(8)) : /[",]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v)).join(','))].join('\n') + '\n');

/* Figure 1 */
const ids = Object.keys(paths), rows1 = [];
for (let i = P.idx('2016-01'); i <= a; i++) rows1.push([P.iso(i) + '-01', ...ids.map(id => { const v = paths[id][i]; return v === v ? E.pct(v) : null; })]);
csv('site_ind_groups.csv', ['date', ...ids], rows1);

/* Figure 2 */
const avg = js => { let n = 0, d = 0; for (const j of js) { const v = tab[j][a]; if (v === v) { n += w[j] * v; d += w[j]; } } return d ? E.pct(n / d) : NaN; };
const secOf = j => { const k = String(P.ind[j].k); const s = SECTORS.find(([pre]) => pre.some(p => k.startsWith(p))); return s ? s[1] : null; };
const g55 = mem.gpt10 || [], rest = mem.rest || [];
const jobs = js => js.reduce((t, j) => t + w[j], 0);
const bySec = SECTORS.map(([, name]) => { const js = g55.filter(j => secOf(j) === name); return { label: name, v: avg(js), n: js.length, jobs: jobs(js) }; })
  .filter(r => r.n).sort((x, y) => x.v - y.v);
const none = g55.filter(j => !secOf(j));
csv('site_ind_sectors.csv', ['group', 'pct', 'n', 'jobs_thousands'], [
  ['all', avg(g55), g55.length, jobs(g55)], ['other', avg(rest), rest.length, jobs(rest)],
  ...bySec.map(r => [r.label, r.v, r.n, r.jobs]), ['in no sector', null, none.length, jobs(none)]]);

/* Figure 6 */
const roll = E.rollingTable(P, true, 60, 81), all = P.ind.map(x => x.j);
const cnt = E.countPath(roll, all, 25, P.T);
const rows6 = new Map();
if (sic && Array.isArray(sic.rows)) for (const [m, up, dn] of sic.rows) rows6.set(m, { date: m + '-01', booms_sic: up * N / 100, busts_sic: dn * N / 100 });
for (let i = 0; i <= a; i++) if (cnt.n[i] > 0) {
  const m = P.iso(i);
  rows6.set(m, Object.assign(rows6.get(m) || { date: m + '-01' }, { booms: cnt.above[i], busts: cnt.below[i], industries: cnt.n[i] }));
}
const rows6s = [...rows6.values()].sort((x, y) => x.date.localeCompare(y.date));
csv('site_ind_booms.csv', ['date', 'booms', 'busts', 'industries', 'booms_sic', 'busts_sic'],
  rows6s.map(r => [r.date, r.booms, r.busts, r.industries, r.booms_sic, r.busts_sic]));

console.log(`site engine (${from}): data through ${P.last}, ${N} industries; latest booms ${cnt.above[a]}, busts ${cnt.below[a]}`);
