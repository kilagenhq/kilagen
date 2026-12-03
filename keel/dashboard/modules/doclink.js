import { mk, mkClickable } from './dom.js';
import { docById, state } from './state.js';
import { go } from './nav.js';

/* Ways to point at a document.
 *
 * Every lens draws these, and they used to be redefined in each one: the doc
 * panel had `idLink`, Compliance had `chip` and `docChip`, and the two
 * disagreed about what happens when an id resolves to nothing — one marked it
 * missing, the other rendered a pill that looked live and did nothing. There
 * is one answer to that, so there is one place for it.
 */

/* A bare id, in the panel's voice. An id nobody can resolve says so rather
   than pretending to be a link. `byTitle` shows the document's title instead,
   with the id on hover: for prose, where a reader wants the name. */
export function idLink(id, byTitle) {
  const fm = docById(id);
  const named = byTitle && fm && fm.title;
  const el = mk('span', 'id-link', named ? String(fm.title) : id);
  if (fm) {
    el.title = named ? id : (fm.title || '');
    mkClickable(el, function(e) { go('doc/' + fm.path, e); });
  } else {
    el.classList.add('id-link-missing');
    el.title = 'No document with this id';
  }
  return el;
}

/* An objective of a policy, `pol-x#3`: the reference as written, going to
   the policy, with the objective's text on hover. One that does not resolve
   says so, like an id. */
export function objectiveLink(key) {
  const objective = state.objectives && state.objectives[key];
  const fm = docById(String(key).split('#')[0]);
  const el = mk('span', 'id-link objective-link', String(key));
  if (fm && objective) {
    el.title = (fm.title || fm.id) + ' \u2014 ' + String(objective.text || '');
    mkClickable(el, function(e) { go('doc/' + fm.path, e); });
  } else {
    el.classList.add('id-link-missing');
    el.title = 'No policy objective with this reference';
  }
  return el;
}

/* `implements`, written as one reference or a list of them, as a list. */
export function implementsOf(value) {
  if (typeof value === 'string') return [value];
  return Array.isArray(value) ? value.filter(function(v) { return typeof v === 'string'; }) : [];
}

/* A pill, optionally one that goes somewhere. */
export function chip(text, color, route) {
  const el = mk('span', 'pill', text);
  if (color) { el.style.borderColor = color; el.style.color = color; }
  if (route) {
    el.classList.add('clickable');
    mkClickable(el, function(e) { e.stopPropagation(); go(route, e); });
  }
  return el;
}

/* A pill naming a document, which navigates when the document exists. */
export function docChip(id, color) {
  const fm = docById(id);
  const el = chip(id, color, fm ? 'doc/' + fm.path : null);
  if (fm && fm.title) el.title = fm.title;
  else if (!fm) { el.classList.add('id-link-missing'); el.title = 'No document with this id'; }
  return el;
}
