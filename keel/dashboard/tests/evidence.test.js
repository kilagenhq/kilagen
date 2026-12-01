/* The rules that decide whether a piece of evidence still proves anything.
 *
 * They are stated twice on purpose — once in `check_evidence.py` for the
 * command line and once in `modules/evidence.js` for the page — so these
 * tests exist to pin the second copy to the first. Every case here is written
 * against an explicit `when` rather than today, because a rule about expiry
 * tested on a moving date is a rule that passes for the wrong reason.
 */
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, it, expect, beforeEach } from 'vitest';
import { state } from '../modules/state.js';
import {
  evidenceState, expiresOn, evidenceStateInfo, evidenceOf, proofRows, evidenceRows,
  evidenceSummary, collectorRows, requirementRowsOf, DUE_SOON_DAYS,
} from '../modules/evidence.js';

const TODAY = '2026-09-20';

function standard(requirements) {
  return {
    path: 'standards/std-x.md', id: 'std-x', type: 'standard', title: 'Standard X',
    requirements: requirements,
  };
}

/* Documents, then the catalog their requirements point into, then the day
   each entry of it was last collected. */
function load(documents, catalog, collected) {
  state.fmCache = {};
  state.idToPath = {};
  state.allDocs = [];
  state.collectors = {};
  state.model = {
    domains: [], capabilities: [], systems: [], risk_taxonomy: {},
    evidence: catalog || [], evidence_state: collected || {},
  };
  documents.forEach((fm) => {
    state.fmCache[fm.path] = fm;
    state.idToPath[fm.id] = fm.path;
    state.allDocs.push({ path: fm.path, name: fm.path.split('/').pop() });
  });
}

beforeEach(() => { load([]); });

describe('when a piece of evidence stops proving anything', () => {
  it('is fresh while it is well inside its own renewal period', () => {
    expect(evidenceState({ collected: '2026-09-01', freshness: 'quarterly' }, TODAY)).toBe('fresh');
  });

  it('is stale once collected plus freshness is behind us', () => {
    expect(evidenceState({ collected: '2025-09-01', freshness: 'annually' }, TODAY)).toBe('stale');
  });

  it('is due soon inside the last month of its period', () => {
    // Collected 2026-06-25, quarterly: good until 2026-09-25, five days away.
    expect(evidenceState({ collected: '2026-06-25', freshness: 'quarterly' }, TODAY)).toBe('due-soon');
  });

  it('is not yet stale on the day it expires, which is how the check reads it', () => {
    // check_evidence.py compares `expires < today`, so the day itself still counts.
    const item = { collected: '2026-06-20', freshness: 'quarterly' };
    expect(expiresOn(item)).toBe(TODAY);
    expect(evidenceState(item, TODAY)).toBe('due-soon');
  });

  it('is undated when nobody wrote down the day it was produced', () => {
    expect(evidenceState({ url: 'https://example.com/x.pdf' }, TODAY)).toBe('undated');
  });

  it('has no expiry when it carries a date but no renewal period', () => {
    expect(evidenceState({ collected: '2026-02-10' }, TODAY)).toBe('unscheduled');
  });

  it('refuses to compute an expiry it cannot know', () => {
    expect(expiresOn({ freshness: 'quarterly' })).toBe('');
    expect(expiresOn({ collected: '2026-01-01' })).toBe('');
    expect(expiresOn({ collected: 'not a date', freshness: 'annually' })).toBe('');
  });

  it('adds the renewal period to the day it was collected', () => {
    expect(expiresOn({ collected: '2026-01-01', freshness: 'monthly' })).toBe('2026-02-01');
    expect(expiresOn({ collected: '2026-01-01', freshness: 'annually' })).toBe('2027-01-02');
  });

  it('gives every state a word and a colour', () => {
    ['unproven', 'stale', 'undated', 'due-soon', 'unscheduled', 'fresh'].forEach((key) => {
      const info = evidenceStateInfo(key);
      expect(info.label).toBeTruthy();
      expect(info.color).toMatch(/^var\(--/);
    });
  });

  it('warns a month ahead, which the command line deliberately does not', () => {
    expect(DUE_SOON_DAYS).toBe(30);
  });
});

describe('what the program can and cannot prove', () => {
  beforeEach(() => {
    load([standard([
      { ref: '1.1', text: 'One', how_demonstrated: 'An export.', evidence: ['export'] },
      { ref: '1.2', text: 'Two' },
      { ref: '1.3', text: 'Three', evidence: ['one', 'two'] },
    ])], [
      { id: 'export', name: 'Export', url: 'https://example.com/export', freshness: 'quarterly', collector: 'manual' },
      { id: 'one', name: 'One', url: 'https://example.com/one', freshness: 'quarterly' },
      { id: 'two', name: 'Two', url: 'https://example.com/two', freshness: 'annually' },
    ], {
      export: { collected: '2026-09-01' },
      one: { collected: '2026-09-01' },
      two: { collected: '2020-01-01' },
    });
  });

  it('gives a requirement with nothing attached a row of its own', () => {
    const rows = proofRows(TODAY);
    const unproven = rows.filter((r) => r.state === 'unproven');
    expect(unproven).toHaveLength(1);
    expect(unproven[0].req.ref).toBe('1.2');
    expect(unproven[0].item).toBeNull();
  });

  it('gives each artefact its own row, so two proofs of one requirement both show', () => {
    expect(proofRows(TODAY)).toHaveLength(4);
    expect(evidenceRows(TODAY)).toHaveLength(3);
  });

  it('counts requirements with something attached, not requirements that are proven well', () => {
    const summary = evidenceSummary(TODAY);
    expect(summary.requirements).toBe(3);
    expect(summary.proven).toBe(2);
    expect(summary.unproven).toBe(1);
    expect(summary.artefacts).toBe(3);
    expect(summary.counts.stale).toBe(1);
    expect(summary.counts.unproven).toBe(1);
  });

  it('reads only the standard asked for', () => {
    expect(requirementRowsOf('std-x', TODAY)).toHaveLength(3);
    expect(requirementRowsOf('std-nothing', TODAY)).toHaveLength(0);
  });

  it('ignores a document that is not a standard', () => {
    load([standard([{ ref: '1.1', text: 'One' }]),
          { path: 'policies/pol-y.md', id: 'pol-y', type: 'policy', title: 'Policy Y',
            requirements: [{ ref: '9.9', text: 'Not a real requirement' }] }]);
    expect(proofRows(TODAY)).toHaveLength(1);
  });
});

describe('evidence declared once and pointed at by id', () => {
  const CATALOG = [
    { id: 'access-review', name: 'Quarterly user access review', freshness: 'quarterly',
      owner: 'role-it-manager', collector: 'manual', url: 'https://example.com/access-review' },
    { id: 'pentest-report', name: 'Annual penetration test', freshness: 'annually' },
  ];

  beforeEach(() => {
    load([standard([
      { ref: '1.1', text: 'One', evidence: ['access-review'] },
      { ref: '1.2', text: 'Two', evidence: ['access-review', 'pentest-report'] },
      { ref: '1.3', text: 'Three', evidence: ['no-such-thing'] },
      { ref: '1.4', text: 'Four' },
    ])], CATALOG, { 'access-review': { collected: '2026-09-01' } });
  });

  it('puts the declaration and the date back together', () => {
    expect(evidenceOf({ evidence: ['access-review'] })).toEqual([{
      id: 'access-review', name: 'Quarterly user access review', freshness: 'quarterly',
      owner: 'role-it-manager', collector: 'manual', url: 'https://example.com/access-review',
      collected: '2026-09-01',
    }]);
  });

  it('shows two requirements the same thing when they share an entry', () => {
    const rows = evidenceRows(TODAY).filter((r) => r.item.id === 'access-review');
    expect(rows.map((r) => r.req.ref)).toEqual(['1.1', '1.2']);
    expect(rows[0].item).toEqual(rows[1].item);
    expect(rows[0].state).toBe(rows[1].state);
  });

  it('calls declared evidence with no date undated, not missing', () => {
    const row = evidenceRows(TODAY).find((r) => r.item.id === 'pentest-report');
    expect(row.state).toBe('undated');
  });

  it('does not let an id the catalog does not declare prove anything', () => {
    expect(evidenceOf({ evidence: ['no-such-thing'] })).toEqual([]);
    const unproven = proofRows(TODAY).filter((r) => r.state === 'unproven').map((r) => r.req.ref);
    expect(unproven).toEqual(['1.3', '1.4']);
  });

  it('never hands a view the catalog entry itself to scribble on', () => {
    evidenceOf({ evidence: ['access-review'] })[0].name = 'changed';
    expect(CATALOG[0].name).toBe('Quarterly user access review');
  });

  it('reads a registry with no catalog as a program with no evidence', () => {
    state.model = { domains: [], capabilities: [], systems: [], risk_taxonomy: {} };
    expect(evidenceOf({ evidence: ['access-review'] })).toEqual([]);
    expect(evidenceSummary(TODAY).proven).toBe(0);
  });
});

describe('the collectors a program can run', () => {
  beforeEach(() => {
    load([standard([
      { ref: '1.1', text: 'One', evidence: ['a'] },
      { ref: '1.2', text: 'Two', evidence: ['b'] },
    ])], [
      { id: 'a', name: 'A', url: 'https://example.com/a', collector: 'manual' },
      { id: 'b', name: 'B', url: 'https://example.com/b', collector: 'nowhere' },
    ], { a: { collected: '2026-09-01' }, b: { collected: '2026-09-01' } });
    state.collectors = {
      manual: { source: 'framework', path: 'keel/collectors/manual.py', summary: 'A person did it.', template: false },
      spare: { source: 'program', path: 'collectors/spare.py', summary: 'Nothing names it yet.', template: false },
    };
  });

  it('lists a collector nothing has been wired to, which is the one worth finding', () => {
    const spare = collectorRows(TODAY).find((c) => c.name === 'spare');
    expect(spare).toBeDefined();
    expect(spare.uses).toHaveLength(0);
    expect(spare.source).toBe('program');
  });

  it('says which evidence entries each collector refreshes', () => {
    const manual = collectorRows(TODAY).find((c) => c.name === 'manual');
    expect(manual.uses).toHaveLength(1);
    expect(manual.uses[0].key).toBe('std-x#1.1');
  });

  it('still admits a collector the content names but the build never found', () => {
    const ghost = collectorRows(TODAY).find((c) => c.name === 'nowhere');
    expect(ghost).toBeDefined();
    expect(ghost.summary).toBe('');
    expect(ghost.uses).toHaveLength(1);
  });

  it('survives a registry built before collectors were indexed', () => {
    state.collectors = {};
    const rows = collectorRows(TODAY);
    expect(rows.map((c) => c.name).sort()).toEqual(['manual', 'nowhere']);
  });
});

/* The JavaScript half of the shared freshness contract.
 *
 * The same table `tests/test_evidence_rules.py` reads. The page and the check
 * are two implementations of one rule; when they drift, they drift silently —
 * the page calls an artefact good while the check calls it expired — so the
 * table is what stops them. The dashboard's extra `due soon` is a warning a
 * page can afford and a command cannot, and collapses to `current`.
 */
/* Resolved from the working directory rather than from `import.meta.url`:
   under the jsdom environment the module URL is not a file: URL, and
   `readFileSync` refuses it. vitest runs with this package as its root. */
const SPEC = JSON.parse(readFileSync(
  resolve(process.cwd(), '../../tests/fixtures/evidence-freshness.json'), 'utf8'));

const COLLAPSE = {
  fresh: 'current',
  'due-soon': 'current',
  stale: 'stale',
  undated: 'undated',
  unscheduled: 'no-window',
};

describe('the freshness rule, against the table the check also reads', () => {
  it('reads the shared table', () => {
    expect(SPEC.cases.length).toBeGreaterThan(50);
    expect(SPEC.today).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  SPEC.cases.forEach((c) => {
    const name = (c.collected || 'no date') + ' + ' + (c.freshness || 'no period')
      + ' \u2192 ' + c.verdict;
    it(name, () => {
      const item = { name: 'Artefact', url: 'https://example.com/a.pdf' };
      if (c.collected) item.collected = c.collected;
      if (c.freshness) item.freshness = c.freshness;
      expect(COLLAPSE[evidenceState(item, SPEC.today)]).toBe(c.verdict);
      expect(expiresOn(item)).toBe(c.expires || '');
    });
  });
});
