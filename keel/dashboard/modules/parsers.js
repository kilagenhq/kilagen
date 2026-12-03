import { state } from './state.js';
import { hookLinks } from './security.js';
import { go } from './nav.js';

const marked = window.marked;
const DOMPurify = window.DOMPurify;
const jsyaml = window.jsyaml;

/* The three vendored libraries are the dashboard's only dependencies and they
   are read here at import time. A botched vendor-libs.sh run that 404s one of
   them used to throw during module evaluation, which takes the whole graph
   down to a blank page with nothing but a console error — while a missing
   registry.json gets a helpful message. Name them instead and let main.js say
   so on the page. */
export const missingLibraries = [['marked', marked], ['DOMPurify', DOMPurify], ['js-yaml', jsyaml]]
  .filter(function(pair) { return !pair[1]; }).map(function(pair) { return pair[0]; });

if (!missingLibraries.length) marked.use({ breaks: false, gfm: true });

const TAGS = ['p', 'br', 'hr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'strong', 'em', 'code', 'pre', 'blockquote', 'ul', 'ol', 'li', 'a', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'img', 'del'];
export const purCfg = { ALLOWED_TAGS: TAGS, ALLOWED_ATTR: ['href', 'title', 'src', 'alt'], ALLOW_DATA_ATTR: false };

if (!missingLibraries.length) DOMPurify.addHook('afterSanitizeAttributes', function(n) {
  if (n.tagName === 'A') { const h = n.getAttribute('href') || ''; if (/^https?:\/\//.test(h) || /^mailto:/.test(h)) { n.setAttribute('target', '_blank'); n.setAttribute('rel', 'noopener noreferrer'); } }
  // Block all external/dangerous image sources — documents are local markdown;
  // allowing remote images would enable tracking pixels and unreviewed content.
  if (n.tagName === 'IMG') { const s = n.getAttribute('src') || ''; if (/^javascript:/i.test(s) || /^https?:\/\//i.test(s) || /^data:/i.test(s)) { n.removeAttribute('src'); n.setAttribute('alt', '[blocked]'); } }
});

export function renderMd(md) { return DOMPurify.sanitize(marked.parse(md), purCfg); }

/* Where the frontmatter's closing `---` starts: a line of its own. A bare
   `---` anywhere would also match the rule of a markdown table (`|---|`) in a
   requirement's text, and cut the frontmatter there. -1 when there is none. */
export function frontmatterEnd(text) {
  const m = /\n---[ \t]*(\r?\n|$)/.exec(text.substring(3));
  return m ? m.index + 4 : -1;
}

export function parseFM(text) {
  if (text.substring(0, 3) !== '---') return { fm: null, body: text };
  const e = frontmatterEnd(text);
  if (e === -1) return { fm: null, body: text };
  // FAILSAFE_SCHEMA: all values stay as strings — prevents type coercion of dates, booleans, etc.
  try { return { fm: jsyaml.load(text.substring(3, e), { schema: jsyaml.FAILSAFE_SCHEMA }), body: text.substring(e + 3) }; } catch (x) { console.warn('YAML frontmatter parse error:', x.message); return { fm: null, body: text.substring(e + 3), parseError: x.message }; }
}

export function parseYml(t) { try { return jsyaml.load(t, { schema: jsyaml.FAILSAFE_SCHEMA }); } catch (x) { console.warn('YAML parse error:', x.message); return { ok: false, error: x.message }; } }

/* A requirement's text, drawn as markdown: a clause such as "only with: a
   documented need, an approval, encrypted media" is one requirement with a
   list in it, and drawn as one paragraph the list runs together. Sanitised
   like every other body. A link in it is relative to the document that
   states it, named by `key` (`std-x#1.2`), wherever the text is drawn. */
export function renderReqText(text, cls, key) {
  const node = safeHtmlNode(renderMd(String(text == null ? '' : text).trim()));
  node.className = (cls || 'req-text') + ' req-md';
  const path = key ? state.idToPath[String(key).split('#')[0]] : null;
  if (path) hookLinks(node, go, path);
  return node;
}

/* The short form a table cell has room for: the first line, which for a
   requirement with a list is the sentence that introduces it. */
export function firstLine(text) {
  const s = String(text == null ? '' : text).trim();
  const at = s.indexOf('\n');
  return at === -1 ? s : s.substring(0, at).trim();
}

export function safeHtmlNode(sanitizedHtml) { const wrapper = document.createElement('div'); wrapper.innerHTML = sanitizedHtml; return wrapper; }
