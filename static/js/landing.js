'use strict';
document.querySelectorAll('[data-shelf]').forEach(btn => btn.addEventListener('click', () => {
  document.querySelectorAll('[data-shelf]').forEach(b => { b.classList.toggle('active', b === btn); b.setAttribute('aria-pressed', String(b === btn)); });
  document.querySelectorAll('[data-panel]').forEach(p => { p.hidden = p.dataset.panel !== btn.dataset.shelf; });
}));
