import { mk, makeCollapsible, dropRepeatedTitle } from './dom.js';
import { state } from './state.js';
import { renderMd, safeHtmlNode } from './parsers.js';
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
 * Render a document body into its own card.
 *
 * @param {HTMLElement} container Where the card goes.
 * @param {string} path The site path of the document.
 * @param {string} [title] The title to drop from the body when it repeats it.
 * @returns {HTMLElement} The card, which fills in when the fetch resolves.
 */
export function renderDocBody(container, path, title) {
  const card = mk('div', 'doc-body');
  container.appendChild(card);

  function draw(text) {
    state.bodyCache[path] = text;
    const node = safeHtmlNode(renderMd(stripFrontmatter(text)));
    hookLinks(node, go, path);
    if (title) dropRepeatedTitle(node, title);
    const history = historySection(state.fmCache[path]);
    if (history) prependSection(node, history);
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
