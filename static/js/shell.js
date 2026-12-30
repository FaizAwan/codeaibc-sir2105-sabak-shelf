'use strict';
(() => {
  const btn = document.getElementById('menuBtn'), bar = document.getElementById('sidebar');
  if (!btn) return;
  const set = open => { bar.classList.toggle('open', open); btn.setAttribute('aria-expanded', String(open)); };
  btn.addEventListener('click', e => { e.stopPropagation(); set(!bar.classList.contains('open')); });
  document.addEventListener('click', e => { if (!bar.contains(e.target)) set(false); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') set(false); });
  document.addEventListener('submit', e => {
    const msg = e.target.dataset.confirm;
    if (msg && !window.confirm(msg)) e.preventDefault();
  });
})();
document.addEventListener('click', e => {
  const b = e.target.closest('[data-all]');
  if (b) b.closest('fieldset').querySelectorAll('input[type=checkbox]').forEach(c => { c.checked = true; });
});
// A second tap on a slow connection must not send the same form again.
document.addEventListener('submit', e => {
  const form = e.target;
  if (e.defaultPrevented || form.matches('[data-ajax]')) return;
  if (form.dataset.sent) { e.preventDefault(); return; }
  form.dataset.sent = '1';
});
window.addEventListener('pageshow', () => document.querySelectorAll('form[data-sent]').forEach(f => delete f.dataset.sent));
