'use strict';
/* Saves editor forms without a page reload. Without JavaScript the same forms post normally. */
document.addEventListener('submit', async e => {
  const form = e.target;
  if (!form.matches('form[data-ajax]') || e.defaultPrevented) return;
  e.preventDefault();
  const btn = e.submitter, label = btn.textContent;
  const data = new FormData(form);
  data.set(btn.name, btn.value);
  btn.disabled = true;
  btn.textContent = form.enctype === 'multipart/form-data' ? 'Uploading...' : 'Saving...';
  try {
    const res = await fetch(location.pathname, { method: 'POST', body: data, credentials: 'include' });
    if (!res.ok) throw new Error(res.status);
    const page = new DOMParser().parseFromString(await res.text(), 'text/html');
    const main = page.getElementById('main');
    if (!main) { location.reload(); return; }
    document.getElementById('main').replaceWith(main);
    try { if (location.search) history.replaceState(null, '', location.pathname); } catch { /* not allowed in a sandbox */ }
    const note = main.querySelector('[role=alert], .errorlist, .flash');
    if (note) note.scrollIntoView({ block: 'center' });
  } catch (err) {
    btn.disabled = false;
    btn.textContent = label;
    let p = form.querySelector('.form-error');
    if (!p) { p = document.createElement('p'); p.className = 'form-error'; p.setAttribute('role', 'alert'); form.prepend(p); }
    p.textContent = 'Not saved. Please check your internet and try again.';
  }
});
