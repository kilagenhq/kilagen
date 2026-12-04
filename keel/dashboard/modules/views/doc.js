import { mkClickable, mk, mkIcon, mkMetaRow, mkCopyBtn, mkSourcePanel, formatRoles } from '../dom.js';
import { state, isLiveException, supersededBy, statusOf } from '../state.js';
import { go, setActiveView, setBread, mainEl, rightEl, showRightPanel } from '../nav.js';
import { safeUrl } from '../security.js';
import { renderConnections } from '../connections.js';
import { idLink, objectiveLink, implementsOf, originLabel } from '../doclink.js';
import { renderStandardTabs } from './standard.js';
import { renderDocBody } from '../docbody.js';
import { renderReqText } from '../parsers.js';
import { typeColor, typeLabel, typePlural, statusColor, SEVERITY_COLORS, daysUntil } from '../constants.js';

/* One document, its metadata, its body, and what it relates to.
 *
 * `related` is a flat list of ids: the target's type comes from its prefix, so
 * the grouping you see here is computed at render time and cannot contradict
 * the data — which is exactly what the grouped mapping used to allow.
 */

function groupByPrefix(ids) {
  const groups = {};
  ids.forEach(function(id) {
    const info = (state.types || []).find(function(t) { return String(id).indexOf(t.prefix + '-') === 0; });
    const key = info ? info.name : 'other';
    (groups[key] = groups[key] || []).push(id);
  });
  return groups;
}

function relatedSection(container, title, ids) {
  if (!ids || !ids.length) return;
  container.appendChild(mk('h2', '', title));
  const groups = groupByPrefix(ids);
  Object.keys(groups).sort().forEach(function(type) {
    const block = mk('div', 'related-group');
    block.appendChild(mk('div', 'related-group-label', typePlural(type)));
    groups[type].forEach(function(id) { block.appendChild(idLink(id)); });
    container.appendChild(block);
  });
}

/* What policy objectives a standard implements: as a whole, and through its
   entries with a title (a heading, or a requirement with a title). The typed link between a policy and its standards, which
   `related` never was. */
function implementsSection(container, fm) {
  if (fm.type !== 'standard') return;
  const rows = implementsOf(fm.implements).map(function(key) { return { key: key, heading: null }; });
  (fm.requirements || []).forEach(function(entry) {
    if (!entry || !entry.title) return;
    implementsOf(entry.implements).forEach(function(key) { rows.push({ key: key, heading: entry }); });
  });
  if (!rows.length) return;
  container.appendChild(mk('h2', '', 'Implements'));
  rows.forEach(function(row) {
    const line = mk('div', 'implements-row');
    line.appendChild(objectiveLink(row.key));
    if (row.heading) line.appendChild(mk('span', 'implements-via', 'through ' + row.heading.ref + ' ' + row.heading.title));
    container.appendChild(line);
  });
}

/* A gap or an exception is defined by the requirement it contests. Showing
   that requirement's text here is what makes the document readable alone. */
function contestBlock(container, fm) {
  if (!fm.requirement) return;
  const req = state.requirements[fm.requirement];
  const block = mk('div', 'contest-block');
  const head = mk('div', 'contest-head');
  head.appendChild(mk('span', 'contest-label',
    fm.type === 'gap' ? 'Falls short of' : 'Deviates from'));
  head.appendChild(idLink(String(fm.requirement).split('#')[0]));
  head.appendChild(mk('code', 'req-ref', fm.requirement));
  block.appendChild(head);
  if (req && req.text) {
    const text = renderReqText(req.text, 'req-text', fm.requirement);
    if (req.title) text.insertBefore(mk('div', 'req-title', String(req.title)), text.firstChild);
    block.appendChild(text);
  }
  else block.appendChild(mk('div', 'req-text id-link-missing', 'This requirement does not resolve.'));

  const stateLine = mk('div', 'contest-state');
  if (fm.type === 'gap') {
    if (fm.remediated) stateLine.textContent = 'Closed: remediated on ' + fm.remediated + '.';
    else if (fm.excepted_by) stateLine.textContent = 'Closed: authorized after the fact by ' + fm.excepted_by + '.';
    else stateLine.textContent = 'Open. Nobody has approved this deviation.';
  } else {
    if (fm.revoked) stateLine.textContent = 'Revoked on ' + fm.revoked + '.';
    else {
      const days = daysUntil(fm.expires);
      stateLine.textContent = isLiveException(fm)
        ? 'Live until ' + fm.expires + (days !== null && days <= 60 ? ' — ' + days + ' days left.' : '.')
        : 'Expired on ' + fm.expires + '. This is an unapproved deviation again.';
    }
  }
  block.appendChild(stateLine);

  const trackerHref = safeUrl(fm.tracker);
  if (trackerHref) {
    const work = mk('div', 'contest-work');
    const link = mk('a', 'action-link', 'Open in tracker \u2197');
    link.href = trackerHref; link.target = '_blank'; link.rel = 'noopener noreferrer';
    work.appendChild(link);
    work.appendChild(mk('span', 'contest-work-note',
      'The tracker owns this work\u2019s lifecycle. Nothing here mirrors its state.'));
    block.appendChild(work);
  }

  container.appendChild(block);
}

/* A list of short strings the panel had no row for. */
function pillSection(title, values) {
  if (!values || !values.length) return;
  rightEl.appendChild(mk('h2', '', title));
  const wrap = mk('div', 'facet-list');
  values.forEach(function(value) { wrap.appendChild(mk('span', 'pill', String(value))); });
  rightEl.appendChild(wrap);
}

/* A claim about a third party, with the day somebody checked it. Undated, it
   is the weakest thing in the model, so the absence is shown rather than
   hidden. */
function certificationSection(certifications) {
  if (!certifications || !certifications.length) return;
  rightEl.appendChild(mk('h2', '', 'Certifications'));
  certifications.forEach(function(cert) {
    const row = mk('div', 'meta-row');
    const certHref = safeUrl(cert.url);
    if (certHref) {
      const link = mk('a', 'source-link', cert.name || '');
      link.href = certHref; link.target = '_blank'; link.rel = 'noopener noreferrer';
      row.appendChild(link);
    } else {
      row.appendChild(mk('span', 'meta-key', cert.name || ''));
    }
    const when = mk('span', 'meta-val', cert.verified ? 'verified ' + cert.verified : 'undated');
    if (!cert.verified) when.style.color = 'var(--sev-medium)';
    row.appendChild(when);
    rightEl.appendChild(row);
  });
}

function publishBlock(container, fm) {
  const defaults = (state.publish.defaults || {})[fm.type] || [];
  let targets = defaults;
  if (fm.publish === 'none') targets = [];
  else if (fm.publish === 'all') targets = Object.keys(state.publish.destinations || {});
  else if (Array.isArray(fm.publish)) targets = fm.publish;
  if (!targets.length && !fm.publish) return;
  container.appendChild(mk('h2', '', 'Publishing'));
  if (!targets.length) {
    container.appendChild(mk('div', 'right-note-sm', 'Not published.'));
    return;
  }
  container.appendChild(mkMetaRow('Destinations', targets.join(', ')));
  container.appendChild(mk('div', 'right-note-sm',
    'Published from git, one way. Edits belong here, not in the destination.'));
}

/* How long an incident ran, which is the number everybody looks for and the
   one the page never showed: it had the day it started and the day it ended
   and printed only the first. */
function incidentDuration(fm) {
  if (!fm.occurred || !fm.resolved) return '';
  const from = Date.parse(fm.occurred);
  const to = Date.parse(fm.resolved);
  if (isNaN(from) || isNaN(to) || to < from) return '';
  const days = Math.round((to - from) / 86400000);
  return days === 0 ? 'same day' : days + (days === 1 ? ' day' : ' days');
}

const META_FIELDS = [
  ['Status', function(fm) { return statusOf(fm); }],
  ['Owner', function(fm) { return formatRoles(fm.owner); }],
  ['Approved by', function(fm) { return formatRoles(fm.approved_by); }],
  ['Version', function(fm) { return fm.version; }],
  ['Last reviewed', function(fm) { return fm.last_reviewed; }],
  ['Next review', function(fm) { return fm.next_review; }],
  ['Decided', function(fm) { return fm.decided; }],
  ['Occurred', function(fm) { return fm.occurred; }],
  ['Resolved', function(fm) { return fm.resolved; }],
  ['Duration', incidentDuration],
  ['Found', function(fm) { return fm.found; }],
  ['Source', function(fm) { return fm.source; }],
  ['Expires', function(fm) { return fm.expires; }],
  ['Severity', function(fm) { return fm.severity; }],
  /* A risk's treatment is the decision itself — mitigate, accept, transfer,
     avoid — and the written record of who chose to live with it. It had a
     value in every risk and appeared on no page. */
  ['Treatment', function(fm) { return fm.treatment; }],
  ['Likelihood', function(fm) { return fm.likelihood; }],
  ['Impact', function(fm) { return fm.impact; }],
  ['Residual risk', function(fm) { return fm.risk_severity; }],
  ['Vendor', function(fm) { return fm.vendor_name; }],
  ['Tier', function(fm) { return fm.tier; }],
  ['Criticality', function(fm) { return fm.criticality; }],
  ['RTO', function(fm) { return fm.rto; }],
  ['RPO', function(fm) { return fm.rpo; }],
  ['Classification', function(fm) { return fm.classification; }],
  ['Priority', function(fm) { return fm.priority != null ? String(fm.priority) : ''; }],
];

export function navigateDoc(path) {
  setActiveView('');
  state.currentDoc = path;
  mainEl.textContent = ''; rightEl.textContent = ''; showRightPanel();

  const fm = state.fmCache[path];

  /* Framework material (keel/…) has no registry entry — it is prose, not a
     program document — so it renders as a plain page. */
  if (!fm) {
    renderDocBody(mainEl, path);
    mkSourcePanel(rightEl, path);
    return;
  }

  setBread([
    { label: typePlural(fm.type), action: function(e) { go('program/' + fm.type, e); } },
    { label: fm.id },
  ]);

  const header = mk('div', 'doc-header');
  const icon = mkIcon(fm.type, 'doc-header-icon');
  icon.style.color = typeColor(fm.type);
  header.appendChild(icon);
  const titles = mk('div', 'doc-header-titles');
  titles.appendChild(mk('h1', '', fm.title || fm.id));
  header.appendChild(titles);
  const actions = mk('div', 'doc-header-actions');
  actions.appendChild(mkCopyBtn());
  header.appendChild(actions);
  mainEl.appendChild(header);

  if (fm.description) mainEl.appendChild(mk('p', 'doc-description', String(fm.description).trim()));

  const replacedBy = supersededBy(fm);
  if (replacedBy) {
    const banner = mk('div', 'doc-banner');
    banner.appendChild(mk('span', '', 'Superseded by '));
    banner.appendChild(idLink(replacedBy));
    mainEl.appendChild(banner);
  }

  /* The original lives elsewhere, so say so before the reader trusts this copy. */
  if (fm.source_of_truth) {
    const banner = mk('div', 'doc-banner doc-banner-source');
    banner.appendChild(mk('span', '', 'This document is a record. The original lives at '));
    /* Where it points still gets said even when it is not a link anybody
       should follow: the reader needs to know this copy is not the original. */
    const origin = safeUrl(fm.source_of_truth);
    if (origin) {
      const link = mk('a', 'source-link', fm.source_of_truth);
      link.href = origin; link.target = '_blank'; link.rel = 'noopener noreferrer';
      banner.appendChild(link);
    } else {
      banner.appendChild(mk('span', 'id-link-missing', String(fm.source_of_truth)));
    }
    mainEl.appendChild(banner);
  }

  contestBlock(mainEl, fm);
  if (fm.retention_justification) {
    const block = mk('div', 'doc-note');
    block.appendChild(mk('span', 'doc-note-label', 'Why this retention period'));
    block.appendChild(mk('div', '', String(fm.retention_justification).trim()));
    mainEl.appendChild(block);
  }
  /* A standard is the one type whose substance is split in two — prose in the
     body, requirements in the frontmatter — so its own view owns both, and
     Connections with them. Everything else reads top to bottom. */
  if (fm.type === 'standard') {
    renderStandardTabs(mainEl, fm, path);
  } else {
    renderDocBody(mainEl, path, fm.title);
    /* Last in the document, after the body. It went to the panel for a while
       and came back: at panel width the ids are too small to read, and a
       diagram whose labels you cannot read is decoration. */
    renderConnections(mainEl, fm);
  }

  /* ===== Right panel ===== */
  rightEl.appendChild(mk('h2', '', typeLabel(fm.type)));
  META_FIELDS.forEach(function(field) {
    const value = field[1](fm);
    if (!value) return;
    const row = mkMetaRow(field[0], String(value));
    // statusOf, not fm.status: the row prints the derived status, and a
    // document superseded by another would read "superseded" in the colour
    // this palette uses for active.
    if (field[0] === 'Status') row.querySelector('.meta-val').style.color = statusColor(statusOf(fm));
    if (field[0] === 'Severity') row.querySelector('.meta-val').style.color = SEVERITY_COLORS[fm.severity] || '';
    rightEl.appendChild(row);
  });

  /* A risk's tracker has nowhere else to go: it has no requirement, so it has
     no contest block. For a gap or an exception the link is already in the
     document, beside the sentence that says what state it is in. */
  const panelTracker = safeUrl(fm.tracker);
  if (panelTracker && !fm.requirement) {
    const link = mk('a', 'action-link', 'Open in tracker \u2197');
    link.href = panelTracker; link.target = '_blank'; link.rel = 'noopener noreferrer';
    rightEl.appendChild(link);
    rightEl.appendChild(mk('div', 'right-note-sm',
      'The tracker owns this work\u2019s lifecycle. Nothing here mirrors its state.'));
  }

  ['domains', 'capabilities', 'systems'].forEach(function(facet) {
    const values = fm[facet] || [];
    if (!values.length) return;
    rightEl.appendChild(mk('h2', '', facet.charAt(0).toUpperCase() + facet.slice(1)));
    const wrap = mk('div', 'facet-list');
    values.forEach(function(value) {
      const pill = mk('span', 'pill clickable', value);
      if (facet === 'domains') mkClickable(pill, function(e) { go('domain/' + value, e); });
      if (facet === 'capabilities') {
        const domain = String(value).split('.')[0];
        mkClickable(pill, function(e) { go('domain/' + domain, e); });
      }
      wrap.appendChild(pill);
    });
    rightEl.appendChild(wrap);
  });

  if (fm.risk_category) {
    const c = fm.risk_category;
    rightEl.appendChild(mkMetaRow('Category',
      [c.principle, c.category1, c.category2].filter(Boolean).join(' \u203A ')));
  }
  pillSection('Root causes', fm.root_causes);
  pillSection('Data scope', fm.data_scope);
  pillSection('Compensating controls', fm.compensating_controls);
  certificationSection(fm.certifications);

  implementsSection(rightEl, fm);
  relatedSection(rightEl, 'Related', fm.related);
  relatedSection(rightEl, 'Supersedes', fm.supersedes);
  publishBlock(rightEl, fm);
  mkSourcePanel(rightEl, path);
  migratedFromRows(rightEl, fm.migrated_from);
}

/* Where a migrated document came from, under Source: it is part of where this
   file comes from, not a warning about it. No banner, unlike
   `source_of_truth` — after a migration the copy here is the one that rules,
   and a banner saying otherwise would be wrong. */
export function migratedFromRows(container, origins) {
  if (!Array.isArray(origins)) return;
  const list = origins.filter(function(origin) { return origin && typeof origin === 'object'; });
  if (!list.length) return;
  /* One heading for every origin. The day goes once when they were all
     brought over together, and beside each when they were not. */
  const days = list.map(function(origin) { return origin.date == null ? '' : String(origin.date); });
  const oneDay = days.every(function(day) { return day === days[0]; });
  const row = mk('div', 'meta-row migrated-from');
  row.appendChild(mk('span', 'meta-key', 'Migrated from'));
  const value = mk('div', 'meta-val');
  const ul = mk('ul', 'migrated-from-list');
  list.forEach(function(origin, index) {
    const li = mk('li');
    const href = safeUrl(origin.url);
    if (href) {
      const link = mk('a', 'migrated-from-link', originLabel(origin));
      link.href = href; link.target = '_blank'; link.rel = 'noopener noreferrer';
      link.title = String(origin.url);
      li.appendChild(link);
    } else {
      li.appendChild(mk('span', 'id-link-missing', String(origin.url || '')));
    }
    if (!oneDay && days[index]) li.appendChild(mk('span', 'migrated-from-date', ' ' + days[index]));
    ul.appendChild(li);
  });
  value.appendChild(ul);
  if (oneDay && days[0]) value.appendChild(mk('span', 'migrated-from-date', days[0]));
  row.appendChild(value);
  container.appendChild(row);
}
