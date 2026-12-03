import { mkClickable, mk, mkEmpty, mkIcon, th } from '../dom.js';
import { state, docById, coverageOf, scopeById, compareRefs } from '../state.js';
import { go, setActiveView, setBread, setParams, splitHash, getHash, mainEl, rightEl, showRightPanel, hideRightPanel } from '../nav.js';
import { frameworkWheel, frameworkBars, wheelCaption, barsCaption } from '../wheel.js';
import { chip, docChip } from '../doclink.js';
import { mkFacetPicker } from '../filters.js';
import { provenTally } from '../evidence.js';
import { fwLabel, BINDING_NOTE } from '../constants.js';

/* The auditor's lens: clause to requirement to what still stands against it.
 *
 * This is the only coverage the program computes, because it is the only one
 * with an external, finite denominator — the framework publishes its clause
 * list, and "which requirement covers clause 8" has a true answer in here.
 * What it never says is whether a clause is *met*.
 *
 * Two pages. The entry compares every framework in scope; the detail is one
 * framework, drawn in its own published structure.
 */

function frameworkSummary(fw) {
  const clauses = state.coverage[fw] || {};
  const refs = Object.keys(clauses);
  const cov = coverageOf(fw);
  return {
    total: cov.total,
    mapped: cov.mapped,
    gaps: refs.filter(function(r) { return (clauses[r].gaps || []).length; }).length,
    exceptions: refs.filter(function(r) { return (clauses[r].exceptions || []).length; }).length,
  };
}

function configEntry(fw) {
  return (state.config.frameworks || []).find(function(f) { return f && f.id === fw; }) || {};
}

function meta(fw) { return (state.frameworks && state.frameworks[fw]) || {}; }

/* Documents that declare this framework in their own frontmatter. This is how
   an instance says "why PCI applies to us and since when" without any new
   mechanism: the frameworks facet already exists on every type. Standards are
   excluded — they map at requirement level, which is the table below. */
function documentsTagged(fw) {
  return state.allDocs.map(function(d) { return state.fmCache[d.path]; })
    .filter(function(fm) {
      return fm && fm.type !== 'standard' && fm.frameworks
        && Object.prototype.hasOwnProperty.call(fm.frameworks, fw);
    })
    .sort(function(a, b) { return (a.id || '').localeCompare(b.id || ''); });
}

function bar(mapped, total) {
  const wrap = mk('div', 'fw-bar');
  const fill = mk('div', 'fw-bar-fill');
  fill.style.width = (total ? Math.round((mapped / total) * 100) : 0) + '%';
  wrap.appendChild(fill);
  return wrap;
}

/* ===== Entry: every framework in scope, side by side ===== */

function renderDashboard(frameworks) {
  mainEl.appendChild(mk('h1', '', 'Compliance'));

  const grid = mk('div', 'fw-card-grid');
  frameworks.forEach(function(fw) {
    const s = frameworkSummary(fw);
    const cfg = configEntry(fw);
    const m = meta(fw);

    const card = mk('div', 'fw-card');
    const head = mk('div', 'fw-card-head');
    head.appendChild(mk('span', 'fw-card-name', m.name || cfg.name || fwLabel(fw)));
    if (cfg.binding) {
      const badge = mk('span', 'fw-binding fw-binding-' + cfg.binding, cfg.binding);
      badge.title = BINDING_NOTE[cfg.binding] || '';
      head.appendChild(badge);
    }
    card.appendChild(head);

    const ratio = mk('div', 'fw-card-ratio');
    ratio.appendChild(mk('span', 'fw-card-ratio-value', s.mapped + ' / ' + s.total));
    ratio.appendChild(mk('span', 'fw-card-ratio-label', 'clauses mapped'));
    card.appendChild(ratio);
    card.appendChild(bar(s.mapped, s.total));

    const stats = mk('div', 'fw-card-stats');
    [['unmapped', s.total - s.mapped, s.total - s.mapped ? 'var(--fg2)' : null],
     ['with an open gap', s.gaps, s.gaps ? 'var(--sev-high)' : null],
     ['with a live exception', s.exceptions, s.exceptions ? 'var(--sev-medium)' : null]]
      .forEach(function(row) {
        const el = mk('div', 'fw-card-stat');
        const value = mk('span', 'fw-card-stat-value', String(row[1]));
        if (row[2]) value.style.color = row[2];
        el.appendChild(value);
        el.appendChild(mk('span', 'fw-card-stat-label', row[0]));
        stats.appendChild(el);
      });
    card.appendChild(stats);

    if (m.granularity) card.appendChild(mk('div', 'fw-card-granularity', m.granularity));

    mkClickable(card, function(e) { go('compliance/' + fw, e); });
    grid.appendChild(card);
  });
  mainEl.appendChild(grid);
}

/* ===== Detail: one framework, in its own structure ===== */

/* Requirement keys grouped under the standard that states them.
 *
 * A clause answered by six requirements of one standard drew six chips each
 * repeating `std-secure-development`, which is the standard's name said six
 * times and the reference said once. Same shape as the mappings on a
 * requirement, read the other way round. */
function requirementCell(keys) {
  const cell = mk('td', 'clause-reqs');
  if (!keys.length) {
    cell.appendChild(mk('span', 'clause-none', 'unmapped'));
    return cell;
  }
  const byStandard = {};
  keys.forEach(function(key) {
    const id = String(key).split('#')[0];
    (byStandard[id] = byStandard[id] || []).push(key);
  });
  const wrap = mk('div', 'req-maps');
  Object.keys(byStandard).sort().forEach(function(id) {
    const fm = docById(id);
    const row = mk('div', 'req-map');
    const name = mk('span', 'req-map-fw', id);
    if (fm) {
      name.title = fm.title || '';
      name.classList.add('clickable');
      mkClickable(name, function(e) { go('doc/' + fm.path, e); });
    }
    row.appendChild(name);
    const list = mk('span', 'req-map-clauses');
    byStandard[id].sort(compareRefs).forEach(function(key) {
      const entry = state.requirements[key];
      const el = mk('span', 'req-clause', String(key).split('#')[1] || key);
      if (entry && entry.text) el.title = entry.text;
      if (fm) {
        el.classList.add('clickable');
        mkClickable(el, function(e) { go('doc/' + fm.path, e); });
      }
      list.appendChild(el);
    });
    row.appendChild(list);
    wrap.appendChild(row);
  });
  cell.appendChild(wrap);
  return cell;
}

/* Whether the requirements behind a clause can be shown to be true.
 *
 * The auditor's second question, and until now it lived on another page: this
 * table said which requirement answers a clause and went quiet about whether
 * anybody can prove it. Two numbers and, when it matters, one word. */
function evidenceCell(keys) {
  const cell = mk('td', 'clause-ev');
  if (!keys.length) return cell;

  const tally = provenTally(keys);
  const attached = tally.attached;
  const lapsed = tally.lapsed;

  const ratio = mk('span', 'clause-ev-ratio', attached + ' / ' + keys.length);
  if (!attached) ratio.classList.add('clause-ev-none');
  cell.appendChild(ratio);
  cell.appendChild(mk('span', 'clause-ev-label', 'proven'));
  if (lapsed) {
    cell.appendChild(mk('span', 'clause-ev-lapsed', lapsed + ' lapsed'));
  }
  return cell;
}

/* The sections beneath a clause, each marked by whether a requirement maps
   to it. The clause is mapped when any of them is, so this is what says which
   part of it is answered — the level an assessor asks for evidence by. */
function sectionLine(sections, clauseNames) {
  const refs = Object.keys(sections || {});
  if (!refs.length) return null;
  refs.sort(function(a, b) { return a.localeCompare(b, undefined, { numeric: true }); });
  const reached = refs.filter(function(ref) { return sections[ref].coverage === 'mapped'; }).length;
  const line = mk('div', 'clause-sections');
  /* Only when a requirement maps to a section: "0 of 7" beside a clause that
     requirements answer as a whole reads as a contradiction. */
  if (reached) {
    const count = mk('span', 'clause-sections-count', reached + ' of ' + refs.length + ' sections mapped');
    count.title = 'Sections of this clause that a requirement maps to directly, highlighted below';
    line.appendChild(count);
  }
  refs.forEach(function(ref) {
    const mapped = sections[ref].coverage === 'mapped';
    const tag = mk('span', 'clause-section' + (mapped ? ' clause-section-mapped' : ''), ref);
    const named = clauseNames[ref];
    const keys = sections[ref].requirements || [];
    tag.title = ref + (named && named.name ? ' ' + named.name : '')
      + (mapped ? ' \u2014 ' + keys.join(', ') : ' \u2014 nothing mapped to this section');
    line.appendChild(tag);
  });
  return line;
}

function clauseTable(container, refs, clauseNames) {
  const table = mk('table', 'compliance-table');
  const head = mk('tr');
  ['Clause', 'Requirement', 'Evidence', 'Open gaps', 'Live exceptions'].forEach(function(h) {
    head.appendChild(th(h));
  });
  table.appendChild(head);

  refs.forEach(function(item) {
    const entry = item.entry;
    const row = mk('tr', entry.coverage === 'unmapped' ? 'clause-unmapped' : '');

    const clauseCell = mk('td', 'clause-ref');
    clauseCell.appendChild(mk('code', '', item.ref));
    const named = clauseNames[item.ref];
    if (named && named.name) clauseCell.appendChild(mk('span', 'clause-name', named.name));
    if (named && named.description) clauseCell.title = named.description;
    const parts = sectionLine(entry.sections, clauseNames);
    if (parts) clauseCell.appendChild(parts);
    row.appendChild(clauseCell);

    row.appendChild(requirementCell(entry.requirements || []));
    row.appendChild(evidenceCell(entry.requirements || []));

    const gapCell = mk('td', 'clause-contest');
    (entry.gaps || []).forEach(function(id) { gapCell.appendChild(docChip(id, 'var(--sev-high)')); });
    row.appendChild(gapCell);

    const excCell = mk('td', 'clause-contest');
    (entry.exceptions || []).forEach(function(id) { excCell.appendChild(docChip(id, 'var(--sev-medium)')); });
    row.appendChild(excCell);

    table.appendChild(row);
  });
  const scroller = mk('div', 'table-scroll');
  scroller.appendChild(table);
  container.appendChild(scroller);
}

/* Which standards map anything into this framework, and how many clauses each
   one reaches. The denominator an auditor asks for when the question is "show
   me what Access Control covers of PCI". */
function standardsMapping(fw) {
  const clauses = state.coverage[fw] || {};
  const tally = {};
  Object.keys(clauses).forEach(function(ref) {
    (clauses[ref].requirements || []).forEach(function(key) {
      const id = String(key).split('#')[0];
      if (!tally[id]) tally[id] = {};
      tally[id][ref] = true;
    });
  });
  return Object.keys(tally).sort().map(function(id) {
    const fm = docById(id);
    return {
      value: id,
      label: (fm && fm.title) ? fm.title : id,
      count: Object.keys(tally[id]).length,
    };
  });
}

/* Whether a requirement applies in one of the scopes picked. A requirement
   with no scope applies everywhere, so in every scope too: "what applies in
   the cardholder data environment" is the general requirements plus the ones
   written for it alone. */
function appliesIn(key, scopes) {
  const scope = (state.requirements[key] || {}).scope;
  return !scope || scopes.indexOf(scope) !== -1;
}

/* The scopes the requirements mapped to this framework apply to, each with
   how many clauses apply in it. Offered only when two or more are in use:
   with one, every requirement applies in it and the filter would change
   nothing. */
function scopesMapping(fw) {
  const clauses = state.coverage[fw] || {};
  const inUse = {};
  Object.keys(clauses).forEach(function(ref) {
    (clauses[ref].requirements || []).forEach(function(key) {
      const scope = (state.requirements[key] || {}).scope;
      if (scope) inUse[scope] = true;
    });
  });
  const ids = Object.keys(inUse).sort();
  if (ids.length < 2) return [];
  return ids.map(function(id) {
    const reached = Object.keys(clauses).filter(function(ref) {
      return (clauses[ref].requirements || []).some(function(key) { return appliesIn(key, [id]); });
    });
    return { value: id, label: scopeById(id).name || id, count: reached.length };
  });
}

/* Rewrite the slice and redraw. A filtered framework is a link, which is the
   point: it goes in a ticket, an email, an audit request. */
function reroute(fw, standards, scopes) {
  const next = splitHash(getHash()).params;
  if (standards.length) next.standard = standards.join(',');
  else delete next.standard;
  if (scopes && scopes.length) next.scope = scopes.join(',');
  else delete next.scope;
  setParams('compliance/' + fw, next);
  renderCompliance(fw);
}

function renderDetail(fw) {
  const clauses = state.coverage[fw];
  const m = meta(fw);
  const cfg = configEntry(fw);
  const s = frameworkSummary(fw);

  setBread([{ label: 'Compliance', action: function(e) { go('compliance', e); } },
            { label: fwLabel(fw) }]);

  rightEl.textContent = '';
  showRightPanel();

  const title = mk('h1', 'fw-title');
  title.appendChild(mk('span', '', m.name || cfg.name || fwLabel(fw)));
  if (cfg.binding) {
    const badge = mk('span', 'fw-binding fw-binding-' + cfg.binding, cfg.binding);
    badge.title = BINDING_NOTE[cfg.binding] || '';
    title.appendChild(badge);
  }
  const pack = mk('button', 'audit-open-btn', 'Audit pack');
  pack.title = 'Every clause, its requirement, what stands against it — on one printable page';
  mkClickable(pack, function(e) { go('audit/' + fw, e); });
  title.appendChild(pack);
  mainEl.appendChild(title);

  /* Slice the framework by the standard that answers it. The question this
     exists for — "show me what Access Control covers of PCI" — had no answer
     anywhere in the product: the mapping was visible per requirement on the
     standard and per clause here, and never from one to the other. */
  const params = splitHash(getHash()).params;
  const selected = (params.standard || '').split(',').filter(Boolean);
  /* And by where the requirements apply: "what of PCI applies in the
     cardholder data environment" is the scoped half of the same question. */
  const scopes = (params.scope || '').split(',').filter(Boolean);
  const filtered = selected.length > 0 || scopes.length > 0;
  /* A clause is in scope when a requirement mapped to it passes every filter:
     from a selected standard, and applying in a selected scope. With nothing
     selected every clause is, which is the unfiltered view. */
  const passes = function(key) {
    if (selected.length && selected.indexOf(String(key).split('#')[0]) === -1) return false;
    if (scopes.length && !appliesIn(key, scopes)) return false;
    return true;
  };
  const inScope = function(ref) {
    if (!clauses[ref]) return false;
    if (!filtered) return true;
    return (clauses[ref].requirements || []).some(passes);
  };
  const mappers = standardsMapping(fw);
  const scopers = scopesMapping(fw);
  if (mappers.length || scopers.length) {
    const filterBar = mk('div', 'filter-bar filter-bar-inline');
    const toggle = function(list, value, checked) {
      const next = list.filter(function(v) { return v !== value; });
      if (checked) next.push(value);
      return next;
    };
    if (mappers.length) {
      mkFacetPicker(filterBar, {
        name: 'Standard',
        entries: mappers,
        selected: selected,
        onToggle: function(value, checked) { reroute(fw, toggle(selected, value, checked), scopes); },
        onClear: function() { reroute(fw, [], scopes); },
      });
    }
    if (scopers.length) {
      mkFacetPicker(filterBar, {
        name: 'Scope',
        entries: scopers,
        selected: scopes,
        onToggle: function(value, checked) { reroute(fw, selected, toggle(scopes, value, checked)); },
        onClear: function() { reroute(fw, selected, []); },
      });
    }
    if (filtered) {
      const tokens = mk('div', 'filter-tokens');
      const addToken = function(key, label, onRemove) {
        const token = mk('span', 'filter-token');
        token.appendChild(mk('span', 'filter-token-key', key));
        token.appendChild(mk('span', 'filter-token-value', label));
        const x = mk('button', 'filter-token-x', '\u00d7');
        x.type = 'button';
        x.title = 'Remove this filter';
        x.addEventListener('click', onRemove);
        token.appendChild(x);
        tokens.appendChild(token);
      };
      selected.forEach(function(id) {
        const fm = docById(id);
        addToken('Standard', (fm && fm.title) ? fm.title : id, function() {
          reroute(fw, selected.filter(function(v) { return v !== id; }), scopes);
        });
      });
      scopes.forEach(function(id) {
        addToken('Scope', scopeById(id).name || id, function() {
          reroute(fw, selected, scopes.filter(function(v) { return v !== id; }));
        });
      });
      filterBar.appendChild(tokens);
    }
    mainEl.appendChild(filterBar);
  }

  /* The centre column is the clauses. Everything that describes the framework
     rather than listing it — what it is, what the denominator means, what
     coverage does not claim, and where the real text lives — is metadata about
     the thing you are looking at, and that is the panel. */
  rightEl.appendChild(mk('h2', '', 'Framework'));
  if (m.description) rightEl.appendChild(mk('p', 'fw-intro', m.description));
  rightEl.appendChild(mk('h2', '', 'Coverage'));
  rightEl.appendChild(mk('p', 'section-note',
    s.mapped + ' of ' + s.total + ' clauses have a requirement mapped to them.'
    + (m.granularity ? ' ' + m.granularity : '')));
  rightEl.appendChild(mk('p', 'section-note',
    'Coverage records whether a clause is addressed by a written requirement — '
    + 'never whether it is met. Sufficiency is a human judgement, and this view '
    + 'refuses to fake it.'));

  /* Where to read the normative text. This is the other half of
     reference-not-copy: we hold the references, the publisher holds the words. */
  const resources = (m.resources || []).filter(function(r) { return r && r.url && /^https:\/\//.test(r.url); });
  if (resources.length) {
    rightEl.appendChild(mk('h2', '', 'The text'));
    const box = mk('div', 'fw-resources');
    resources.forEach(function(r) {
      const a = mk('a', 'fw-resource-link', r.name || r.url);
      a.href = r.url;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      box.appendChild(a);
    });
    rightEl.appendChild(box);
  }

  /* The instance's own prose about this framework — scope, applicability,
     the AOC — is a normal document that tagged itself. No new mechanism. */
  const tagged = documentsTagged(fw);
  if (tagged.length) {
    const box = mk('div', 'fw-tagged');
    box.appendChild(mk('span', 'fw-tagged-label', 'In this program'));
    tagged.forEach(function(fm) {
      const row = mk('span', 'fw-tagged-doc');
      const icon = mkIcon(fm.type, 'doc-type-icon');
      row.appendChild(icon);
      row.appendChild(mk('span', '', fm.title || fm.id));
      mkClickable(row, function(e) { go('doc/' + fm.path, e); });
      box.appendChild(row);
    });
    mainEl.appendChild(box);
  }

  if (filtered) {
    const reached = Object.keys(clauses).filter(inScope).length;
    const by = selected.length && !scopes.length
      ? 'the selected standard' + (selected.length === 1 ? '' : 's')
      : 'the selected requirements';
    mainEl.appendChild(mk('p', 'section-note',
      reached + ' of ' + s.total + ' clauses are reached by ' + by + '. The rest of the '
      + 'framework is still in scope — it is answered somewhere else, or nowhere.'));
  }

  const clauseNames = {};
  const groups = m.groups || [];
  const nameClause = function(c) {
    clauseNames[c.ref] = c;
    (c.sections || []).forEach(function(s) { clauseNames[s.ref] = s; });
  };
  groups.forEach(function(g) { (g.clauses || []).forEach(nameClause); });
  (m.clauses || []).forEach(nameClause);

  const entriesFor = function(refs) {
    return refs.filter(inScope).map(function(ref) { return { ref: ref, entry: clauses[ref] }; });
  };

  if (groups.length) {
    const statsOf = function(group) {
      const refs = (group.clauses || []).map(function(c) { return c.ref; });
      const present = refs.filter(function(r) { return clauses[r]; });
      return {
        total: present.length,
        mapped: present.filter(function(r) { return clauses[r].coverage === 'mapped'; }).length,
      };
    };
    /* The wheel only where the framework publishes a radial figure — a group
       marked center: true. Everywhere else, bars: a list is a list. */
    const radial = groups.some(function(g) { return g.center; });
    const jump = function(groupId) {
      const target = document.getElementById('fw-group-' + groupId);
      if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    };
    const figure = radial
      ? frameworkWheel(groups, statsOf, jump)
      : frameworkBars(groups, statsOf, jump);
    /* The figure counts the whole framework. Beside a filtered table it would
       be two different denominators on one screen, so it stands down. */
    if (figure && !filtered) {
      const wrap = mk('div', radial ? 'fw-wheel-wrap' : 'fw-bars-wrap');
      wrap.appendChild(figure);
      mainEl.appendChild(wrap);
      mainEl.appendChild(radial ? wheelCaption() : barsCaption());
    }

    groups.forEach(function(group) {
      const refs = (group.clauses || []).map(function(c) { return c.ref; });
      const rows = entriesFor(refs);
      if (!rows.length) return;
      const gs = statsOf(group);
      const section = mk('div', 'fw-group');
      section.id = 'fw-group-' + group.id;
      const head = mk('h2', 'fw-group-head');
      const swatch = mk('span', 'fw-group-swatch');
      if (group.color) swatch.style.background = group.color;
      head.appendChild(swatch);
      head.appendChild(mk('span', '', group.name));
      head.appendChild(mk('span', 'fw-group-count', gs.mapped + ' / ' + gs.total + ' mapped'));
      section.appendChild(head);
      if (group.description) section.appendChild(mk('p', 'section-note', group.description));
      clauseTable(section, rows, clauseNames);
      mainEl.appendChild(section);
    });
  } else {
    /* No published structure, so none is invented: the flat list it is. */
    clauseTable(mainEl, entriesFor(Object.keys(clauses)), clauseNames);
  }
}

export function renderCompliance(framework) {
  setActiveView('compliance');
  mainEl.textContent = ''; hideRightPanel();

  const frameworks = Object.keys(state.coverage);
  if (!frameworks.length) {
    mainEl.appendChild(mk('h1', '', 'Compliance'));
    mainEl.appendChild(mkEmpty('standard', 'No framework coverage',
      'A framework is measured when it is declared in program/config.yml. '
      + 'Kilagen ships the clause vocabularies, so the id is all it needs.'));
    return;
  }

  /* A framework declared in config.yml with no coverage computed for it has a
     vocabulary that did not resolve. This page iterates coverage, so without
     this it would simply not be on it — and "absent" reads as "not in scope",
     which is the one thing it is not. */
  const missing = (state.config.frameworks || [])
    .map(function(fw) { return fw && fw.id; })
    .filter(function(id) { return id && frameworks.indexOf(id) === -1; });
  if (missing.length) {
    const warn = mk('div', 'empty-state');
    warn.appendChild(mk('div', 'empty-state-title',
      missing.length + ' framework(s) in scope with no clause vocabulary'));
    warn.appendChild(mk('div', 'empty-state-desc',
      missing.join(', ') + ' — declared in config.yml but nothing resolved for them, '
      + 'so no coverage is computed and none is claimed. Run kilagen check.'));
    mainEl.appendChild(warn);
  }

  if (framework && state.coverage[framework]) renderDetail(framework);
  else renderDashboard(frameworks);
}
