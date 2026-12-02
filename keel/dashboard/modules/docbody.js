import { mk, mkClickable, makeCollapsible, dropRepeatedTitle } from './dom.js';
import { state } from './state.js';
import { renderMd, safeHtmlNode, renderReqText } from './parsers.js';
import { isHeading } from './state.js';
import { mkScopeTag } from './requirement.js';
import { safeFetch, hookLinks, safeUrl } from './security.js';
import { go } from './nav.js';
import { idLink } from './doclink.js';

/* The document's own words, fetched once.
 *
 * Three callers want this: a program document, the framework's own material,
 * and a standard's Content tab — and the tab can be left and come back to, so
 * without the cache every switch would refetch a file the browser already has.
 * `state.bodyCache` is that cache; it was written on every load and read by
 * nobody until the tabs arrived.
 */

export function stripFrontmatter(text) {
  return text.indexOf('---') === 0 ? text.substring(text.indexOf('---', 3) + 3) : text;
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
    requirementsSection(fm, opts || {}).forEach(function(el) { node.appendChild(el); });
    card.appendChild(node);
    makeCollapsible(node, card, history ? { closed: history[0] } : null);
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
 * is what a reader came for. The origins of a migrated document are its last
 * rows, because that is where its history goes on: in the original.
 */

function historyRows(fm) {
  const rows = [];
  (Array.isArray(fm.history) ? fm.history : []).forEach(function(entry) {
    if (!entry || typeof entry !== 'object') return;
    rows.push({ version: entry.version, date: entry.date, change: entry.change,
                approvedBy: entry.approved_by, origin: null });
  });
  (Array.isArray(fm.migrated_from) ? fm.migrated_from : []).forEach(function(origin) {
    if (!origin || typeof origin !== 'object') return;
    rows.push({ version: '', date: origin.date, change: '', approvedBy: null, origin: origin });
  });
  return rows;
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
    if (row.origin) {
      const href = safeUrl(row.origin.url);
      if (href) {
        const link = mk('a', 'source-link', 'Original document');
        link.href = href; link.target = '_blank'; link.rel = 'noopener noreferrer';
        link.title = String(row.origin.url);
        change.appendChild(link);
      } else {
        change.appendChild(mk('span', 'id-link-missing', 'Original document: ' + String(row.origin.url || '')));
      }
    } else {
      change.textContent = row.change == null ? '' : String(row.change);
    }
    tr.appendChild(change);
    const approvers = mk('td', 'doc-history-approvers');
    (Array.isArray(row.approvedBy) ? row.approvedBy : []).forEach(function(role, index) {
      if (index) approvers.appendChild(document.createTextNode(', '));
      approvers.appendChild(idLink(String(role)));
    });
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
  entries.forEach(function(req) {
    if (isHeading(req)) {
      const h = mk('h3', 'doc-req-heading');
      h.appendChild(mk('span', 'doc-req-ref', String(req.ref || '')));
      h.appendChild(document.createTextNode(' ' + String(req.title || '')));
      const headingScope = mkScopeTag(req.scope);
      if (headingScope) h.appendChild(headingScope);
      out.push(h);
      return;
    }
    const row = mk('div', 'doc-req');
    const ref = mk('span', 'doc-req-ref', String(req.ref || ''));
    if (opts && opts.onRef) {
      ref.classList.add('clickable');
      ref.title = 'Open ' + String(fm.id || '') + '#' + String(req.ref || '') + ' in Requirements';
      mkClickable(ref, function(e) { opts.onRef(String(req.ref || ''), e); });
    }
    row.appendChild(ref);
    const text = renderReqText(req.text, 'doc-req-text');
    /* Resolved by the build: a requirement under a scoped heading carries it. */
    const live = state.requirements[String(fm.id || '') + '#' + String(req.ref || '')];
    const scope = mkScopeTag(live && live.scope);
    if (scope) text.appendChild(scope);
    row.appendChild(text);
    out.push(row);
  });
  return out;
}
