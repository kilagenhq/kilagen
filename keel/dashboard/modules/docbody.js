import { mk, mkClickable, makeCollapsible, dropRepeatedTitle } from './dom.js';
import { state } from './state.js';
import { renderMd, safeHtmlNode, renderReqText, frontmatterEnd } from './parsers.js';
import { isHeading, docById } from './state.js';
import { mkScopeTag, mkImplementsTag } from './requirement.js';
import { safeFetch, hookLinks, safeUrl } from './security.js';
import { go } from './nav.js';
import { idLink, originLabel } from './doclink.js';

/* The document's own words, fetched once.
 *
 * Three callers want this: a program document, the framework's own material,
 * and a standard's Content tab — and the tab can be left and come back to, so
 * without the cache every switch would refetch a file the browser already has.
 * `state.bodyCache` is that cache; it was written on every load and read by
 * nobody until the tabs arrived.
 */

export function stripFrontmatter(text) {
  if (text.indexOf('---') !== 0) return text;
  const end = frontmatterEnd(text);
  return end === -1 ? text : text.substring(end + 3);
}

/**
 * Render a document into its own card: the whole of it, in one fixed order.
 *
 * History first and closed, then the body, then — for a standard — its
 * requirements as numbered text under their headings. No placement logic: a
 * reader, a printer and an auditor all get the same document in the same
 * order, and none of it needs an index or a link to a tab written by hand.
 *
 * @param {HTMLElement} container Where the card goes.
 * @param {string} path The site path of the document.
 * @param {string} [title] The title to drop from the body when it repeats it.
 * @param {{onRef?: function(string, Event)}} [opts] What a requirement's number
 *   does when clicked; without it the number is plain text.
 * @returns {HTMLElement} The card, which fills in when the fetch resolves.
 */
export function renderDocBody(container, path, title, opts) {
  const card = mk('div', 'doc-body');
  container.appendChild(card);

  function draw(text) {
    state.bodyCache[path] = text;
    const node = safeHtmlNode(renderMd(stripFrontmatter(text)));
    hookLinks(node, go, path);
    if (title) dropRepeatedTitle(node, title);
    const fm = state.fmCache[path];
    const history = historySection(fm);
    if (history) prependSection(node, history);
    const requirements = requirementsSection(fm, opts || {});
    requirements.forEach(function(el) { node.appendChild(el); });
    const objectives = objectivesSection(fm);
    objectives.forEach(function(el) { node.appendChild(el); });
    card.appendChild(node);
    /* In a standard the requirements are the document, and in a policy the
       objectives are what it intends: they start open, like the first section
       of the text, and a document with no body opens on them. */
    const folding = { open: [requirements[0], objectives[0]].filter(Boolean) };
    if (history) { folding.closed = history[0]; folding.closedTakes = history.slice(1); }
    makeCollapsible(node, card, folding);
  }

  if (typeof state.bodyCache[path] === 'string') {
    draw(state.bodyCache[path]);
    return card;
  }
  safeFetch(path).then(draw).catch(function(err) {
    card.appendChild(mk('p', 'right-empty', 'Body unavailable: ' + err.message));
  });
  return card;
}

/* ===== History =====
 *
 * The revision and approval table an auditor asks for inside the document.
 * It is frontmatter (`history`), not prose: an approval is not a commit, and
 * a table kept by hand in the body could not be checked. It is the first
 * section of the document, under the title, and it starts closed — the text
 * is what a reader came for. The originals of a migrated document are named
 * in the row of the migration, the entry dated on the day they were brought
 * over: "Migrated from: Version 2.0, Version 1" after its change.
 */

function historyRows(fm) {
  const rows = [];
  (Array.isArray(fm.history) ? fm.history : []).forEach(function(entry) {
    if (!entry || typeof entry !== 'object') return;
    rows.push({ version: entry.version, date: entry.date, change: entry.change,
                approvedBy: entry.approved_by, origins: [], migration: false });
  });
  (Array.isArray(fm.migrated_from) ? fm.migrated_from : []).forEach(function(origin) {
    if (!origin || typeof origin !== 'object') return;
    const day = origin.date == null ? '' : String(origin.date);
    let row = rows.find(function(r) { return day && r.date != null && String(r.date) === day; });
    /* No entry records the migration: one row of its own for that day, in
       date order, so the table still reads newest first. */
    if (!row) {
      row = { version: '', date: day, change: '', approvedBy: null, origins: [], migration: true };
      const at = rows.findIndex(function(r) { return r.date != null && String(r.date) < day; });
      if (at === -1) rows.push(row);
      else rows.splice(at, 0, row);
    }
    row.origins.push(origin);
  });
  return rows;
}

/* "Migrated from: " and one plain link per original, by its label. */
function appendOrigins(cell, origins) {
  if (!origins.length) return;
  const line = mk('span', 'doc-history-origins');
  if (cell.textContent) cell.appendChild(document.createTextNode(' '));
  line.appendChild(document.createTextNode('Migrated from: '));
  origins.forEach(function(origin, index) {
    if (index) line.appendChild(document.createTextNode(', '));
    const name = originLabel(origin);
    const href = safeUrl(origin.url);
    if (href) {
      const link = mk('a', 'doc-history-origin', name);
      link.href = href; link.target = '_blank'; link.rel = 'noopener noreferrer';
      link.title = String(origin.url);
      line.appendChild(link);
    } else {
      line.appendChild(mk('span', 'id-link-missing', name + ': ' + String(origin.url || '')));
    }
  });
  cell.appendChild(line);
}

/**
 * The History heading and its table, or null when the document has neither a
 * `history` nor a `migrated_from`.
 *
 * @param {object} [fm] The document's frontmatter.
 * @returns {Array<HTMLElement>|null} [heading, table], in that order.
 */
export function historySection(fm) {
  if (!fm) return null;
  const rows = historyRows(fm);
  if (!rows.length) return null;
  const heading = mk('h2', 'doc-history-head', 'History');
  const table = mk('table', 'doc-history');
  const head = mk('tr');
  ['Version', 'Date', 'Change', 'Approved by'].forEach(function(label) {
    const cell = mk('th', '', label);
    cell.setAttribute('scope', 'col');
    head.appendChild(cell);
  });
  const thead = mk('thead');
  thead.appendChild(head);
  table.appendChild(thead);
  const tbody = mk('tbody');
  rows.forEach(function(row) {
    const tr = mk('tr');
    tr.appendChild(mk('td', 'doc-history-version', row.version == null ? '' : String(row.version)));
    tr.appendChild(mk('td', 'doc-history-date', row.date == null ? '' : String(row.date)));
    const change = mk('td', 'doc-history-change');
    change.textContent = row.change == null ? '' : String(row.change);
    appendOrigins(change, row.origins);
    tr.appendChild(change);
    const approvers = mk('td', 'doc-history-approvers');
    const roles = Array.isArray(row.approvedBy) ? row.approvedBy : [];
    roles.forEach(function(role, index) {
      if (index) approvers.appendChild(document.createTextNode(', '));
      approvers.appendChild(idLink(String(role), true));
    });
    /* An empty cell reads like a gap in the table; say what it means. */
    if (!roles.length && !row.migration) approvers.appendChild(mk('span', 'doc-history-unapproved', 'Not approved'));
    tr.appendChild(approvers);
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  return [heading, table];
}

/* Under the title: before the first element that is not the body's own h1. */
function prependSection(node, elements) {
  let anchor = node.firstChild;
  while (anchor && anchor.nodeType === 1 && anchor.tagName === 'H1') anchor = anchor.nextSibling;
  while (anchor && anchor.nodeType === 3 && !anchor.textContent.trim()) anchor = anchor.nextSibling;
  elements.forEach(function(el) { node.insertBefore(el, anchor); });
}

/* ===== The requirements, as text =====
 *
 * A standard's requirements live in its frontmatter, so its body alone is
 * half the document. Here they follow the body as the original wrote them:
 * numbered, under their headings, and nothing else — no evidence, no
 * mappings. That is the Requirements tab's job; each number goes there.
 */
export function requirementsSection(fm, opts) {
  if (!fm || fm.type !== 'standard' || !Array.isArray(fm.requirements)) return [];
  const entries = fm.requirements.filter(function(req) { return req && typeof req === 'object'; });
  if (!entries.length) return [];
  const out = [mk('h2', 'doc-reqs-head', 'Requirements')];
  /* What a title holds goes by number, as in keel_lib.heading_above: a
     titled entry (heading or requirement) and everything numbered under it
     share one group, so its fold ends with its last descendant rather than
     at the next title, and 5.7 after 5.6.2 is not folded inside 5.6. */
  const open = [];
  function place(el) {
    if (open.length) open[open.length - 1].el.appendChild(el);
    else out.push(el);
  }
  function enter(req) {
    const ref = String(req.ref || '');
    while (open.length && ref.indexOf(open[open.length - 1].ref + '.') !== 0) open.pop();
    if (!req.title) return;
    const group = mk('div', 'doc-req-group');
    place(group);
    open.push({ ref: ref, el: group });
  }
  entries.forEach(function(req) {
    enter(req);
    if (isHeading(req)) {
      const h = mk('h3', 'doc-req-heading');
      h.appendChild(mk('span', 'doc-req-ref', String(req.ref || '')));
      h.appendChild(document.createTextNode(' ' + String(req.title || '')));
      const headingScope = mkScopeTag(req.scope);
      if (headingScope) h.appendChild(headingScope);
      const headingImpl = mkImplementsTag(req.implements);
      if (headingImpl) h.appendChild(headingImpl);
      place(h);
      return;
    }
    const row = mk('div', 'doc-req');
    const ref = mk('span', 'doc-req-ref', String(req.ref || ''));
    if (opts && opts.onRef) {
      ref.classList.add('clickable');
      ref.title = 'Open ' + String(fm.id || '') + '#' + String(req.ref || '') + ' in Requirements';
      /* Not to the heading it may sit in: that heading folds on a click. */
      mkClickable(ref, function(e) { e.stopPropagation(); opts.onRef(String(req.ref || ''), e); });
    }
    /* Resolved by the build: a requirement under a scoped heading carries it. */
    const live = state.requirements[String(fm.id || '') + '#' + String(req.ref || '')];
    const scope = mkScopeTag(live && live.scope);
    const text = renderReqText(req.text, 'doc-req-text', fm.id);
    if (req.title) {
      /* A requirement whose clause has a title: drawn as a heading, the
         number on it, and its own text under it like the entries that
         follow. Its scope goes on the heading, which is what covers them. */
      const h = mk('h3', 'doc-req-heading doc-req-titled');
      h.appendChild(ref);
      h.appendChild(document.createTextNode(' ' + String(req.title)));
      if (scope) h.appendChild(scope);
      const titledImpl = mkImplementsTag(req.implements);
      if (titledImpl) h.appendChild(titledImpl);
      place(h);
      row.appendChild(mk('span', 'doc-req-ref'));
    } else {
      row.appendChild(ref);
      if (scope) text.appendChild(scope);
    }
    row.appendChild(text);
    place(row);
  });
  return out;
}

/* ===== A policy's objectives, and who implements them =====
 *
 * The policy states what it intends, numbered; a standard implements an
 * objective as a whole or through one of its headings. Each objective lists
 * what answers it, with enough to judge how much — requirements, how many of
 * them have evidence, the gaps still open — and an objective nothing answers
 * says so, because that is the finding.
 */
export function objectivesSection(fm) {
  if (!fm || fm.type !== 'policy' || !Array.isArray(fm.objectives)) return [];
  const entries = fm.objectives.filter(function(o) { return o && typeof o === 'object'; });
  if (!entries.length) return [];
  const out = [mk('h2', 'doc-objs-head', 'Objectives')];
  entries.forEach(function(obj) {
    const key = String(fm.id || '') + '#' + String(obj.ref || '');
    const row = mk('div', 'doc-req doc-obj');
    row.appendChild(mk('span', 'doc-req-ref', String(obj.ref || '')));
    const text = renderReqText(obj.text, 'doc-req-text', key);
    const by = ((state.objectives[key] || {}).implemented_by) || [];
    const list = mk('div', 'doc-obj-impl');
    if (!by.length) {
      list.appendChild(mk('span', 'doc-obj-none', 'No standard implements this objective.'));
    }
    by.forEach(function(impl) { list.appendChild(implementerRow(impl)); });
    text.appendChild(list);
    row.appendChild(text);
    out.push(row);
  });
  return out;
}

/* One standard, or one heading of it, and what it brings to the objective. */
function implementerRow(impl) {
  const std = docById(impl.standard);
  const row = mk('div', 'doc-obj-std');
  const name = mk('span', 'doc-obj-std-name',
    (std && std.title ? std.title : impl.standard));
  if (impl.heading) {
    const heading = std && (std.requirements || []).find(function(r) {
      return r && r.title && String(r.ref) === String(impl.heading);
    });
    name.textContent += ' \u2014 ' + impl.heading + (heading && heading.title ? ' ' + heading.title : '');
  }
  if (std) {
    name.classList.add('clickable');
    name.title = impl.standard + (impl.heading ? '#' + impl.heading : '');
    /* Through a heading, the standard opens on it, the way a requirement's
       number opens on its record; otherwise at the top. */
    const route = 'doc/' + std.path
      + (impl.heading ? '?tab=requirements&req=' + encodeURIComponent(String(impl.heading)) : '');
    mkClickable(name, function(e) { go(route, e); });
  } else {
    name.classList.add('id-link-missing');
  }
  row.appendChild(name);
  const keys = impl.requirements || [];
  const catalog = {};
  (state.model.evidence || []).forEach(function(ev) { if (ev && ev.id) catalog[ev.id] = true; });
  const reqs = (std && std.requirements) || [];
  const proven = keys.filter(function(key) {
    const ref = String(key).split('#')[1];
    const req = reqs.find(function(r) { return !isHeading(r) && String(r.ref) === ref; });
    return req && (req.evidence || []).some(function(id) { return catalog[id]; });
  }).length;
  const gaps = keys.reduce(function(n, key) {
    return n + (((state.requirements[key] || {}).gaps) || []).length;
  }, 0);
  const counts = keys.length + ' requirement' + (keys.length === 1 ? '' : 's')
    + ' \u00b7 ' + proven + ' with evidence'
    + ' \u00b7 ' + gaps + ' open gap' + (gaps === 1 ? '' : 's');
  row.appendChild(mk('span', 'doc-obj-counts', counts));
  return row;
}
