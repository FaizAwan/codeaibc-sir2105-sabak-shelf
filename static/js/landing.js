'use strict';
document.querySelectorAll('[data-shelf]').forEach(btn => btn.addEventListener('click', () => {
  document.querySelectorAll('[data-shelf]').forEach(b => { b.classList.toggle('active', b === btn); b.setAttribute('aria-pressed', String(b === btn)); });
  document.querySelectorAll('[data-panel]').forEach(p => { p.hidden = p.dataset.panel !== btn.dataset.shelf; });
}));


/* Public shelf: Step 1 pick a school, Step 2 pick a class,
   Step 3 pick a subject, then that subject's book and chapters.
   Data comes step by step from the server (shelf/), which filters
   by the selected school, so one school's books never show under
   another school. */
(function () {
  const heading = [...document.querySelectorAll('h1,h2,h3')]
    .find(e => /Pick a class/.test(e.textContent));
  if (!heading) return;
  const section = heading.closest('section') || heading.parentElement;
  heading.textContent = 'Pick a school, then a class, then a subject.';
  const intro = heading.parentElement && heading.parentElement.querySelector('p');
  if (intro) intro.textContent = 'First choose your school. You will then see only that school\'s classes, subjects, books and chapters.';
  document.querySelectorAll('[data-panel]').forEach(p => p.remove());
  document.querySelectorAll('[data-shelf]').forEach(b => {
    const wrap = b.parentElement;
    b.remove();
    if (wrap && !wrap.children.length) wrap.remove();
  });
  const base = (location.pathname.endsWith('/') ? location.pathname : location.pathname + '/') + 'shelf/';
  const box = document.createElement('div');
  box.id = 'school-shelf';
  section.appendChild(box);
  const state = {};
  const el = (tag, text, style) => {
    const n = document.createElement(tag);
    if (text) n.textContent = text;
    if (style) n.setAttribute('style', style);
    return n;
  };
  const btnStyle = 'display:block;width:100%;text-align:left;padding:14px 16px;margin:0 0 10px;border:1px solid rgba(127,127,127,.45);border-radius:14px;background:rgba(127,127,127,.08);color:inherit;font:inherit;cursor:pointer';
  function searchBox() {
    const input = el('input', '', 'display:block;width:100%;box-sizing:border-box;padding:12px 14px;margin:0 0 16px;border:1px solid rgba(127,127,127,.45);border-radius:12px;background:transparent;color:inherit;font:inherit');
    input.type = 'search';
    input.placeholder = 'Search this list';
    input.setAttribute('aria-label', 'Search this list');
    input.addEventListener('input', () => {
      const q = input.value.trim().toLowerCase();
      box.querySelectorAll('.shelf-choice, .shelf-book').forEach(n => {
        n.style.display = !q || n.textContent.toLowerCase().includes(q) ? '' : 'none';
      });
    });
    return input;
  }
  function crumbs() {
    const row = el('p', '', 'margin:0 0 14px');
    const parts = [['Step 1: Pick a school', () => load({})]];
    if (state.school) parts.push([state.school.name, () => load({school: state.school.id})]);
    if (state.class) parts.push([state.class.label, () => load({school: state.school.id, class: state.class.id})]);
    if (state.subject) parts.push([state.subject.name, null]);
    parts.forEach(([label, go], i) => {
      if (i) row.appendChild(el('span', '  \u203a  '));
      if (go && i < parts.length - 1) {
        const b = el('button', label, 'background:none;border:0;color:inherit;font:inherit;font-weight:700;cursor:pointer;padding:0;text-decoration:underline');
        b.type = 'button';
        b.addEventListener('click', go);
        row.appendChild(b);
      } else row.appendChild(el('strong', label));
    });
    return row;
  }
  function choices(title, items, emptyText, onPick) {
    box.replaceChildren(crumbs(), el('h3', title), searchBox());
    if (!items.length) { box.appendChild(el('p', emptyText)); return; }
    items.forEach(item => {
      const b = el('button', '', btnStyle);
      b.type = 'button';
      b.className = 'shelf-choice';
      b.appendChild(el('strong', item.label));
      if (item.detail) b.appendChild(el('div', item.detail));
      b.addEventListener('click', () => onPick(item));
      box.appendChild(b);
    });
  }
  function showBooks(data) {
    state.school = data.school; state.class = data.class; state.subject = data.subject;
    box.replaceChildren(crumbs(),
      el('h3', data.subject.name + ' book and chapters'), searchBox());
    if (!data.books.length) {
      box.appendChild(el('p', data.message || 'No book has been added yet for this school, class and subject.'));
      return;
    }
    data.books.forEach(book => {
      const card = el('article', '', 'padding:16px;margin:0 0 14px;border:1px solid rgba(127,127,127,.45);border-radius:14px;background:rgba(127,127,127,.08)');
      card.className = 'shelf-book';
      card.appendChild(el('h4', book.title));
      const meta = [book.series, book.edition, book.publisher].filter(Boolean).join(' \u00b7 ');
      if (meta) card.appendChild(el('p', meta));
      card.appendChild(el('p', book.chapters.length + (book.chapters.length === 1 ? ' chapter' : ' chapters')));
      if (!book.chapters.length) {
        card.appendChild(el('p', 'No chapters have been added yet for this book.'));
      } else {
        const list = document.createElement('ol');
        book.chapters.forEach(ch => list.appendChild(el('li', ch)));
        card.appendChild(list);
      }
      box.appendChild(card);
    });
  }
  async function load(params) {
    box.replaceChildren(el('p', 'Loading\u2026'));
    try {
      const res = await fetch(base + '?' + new URLSearchParams(params));
      if (!res.ok) throw new Error(res.status);
      const data = await res.json();
      if (data.schools) {
        state.school = state.class = state.subject = null;
        choices('Step 1: Pick a school',
          data.schools.map(s => ({id: s.id, label: s.name, detail: s.city})),
          data.message || 'No school has been added yet.',
          s => load({school: s.id}));
      } else if (data.classes) {
        state.school = data.school; state.class = state.subject = null;
        choices('Step 2: Pick a class',
          data.classes.map(c => ({id: c.id, label: c.label})),
          'No class or book has been added yet for this school.',
          c => load({school: data.school.id, class: c.id}));
      } else if (data.subjects) {
        state.school = data.school; state.class = data.class; state.subject = null;
        choices('Step 3: Pick a subject',
          data.subjects.map(s => ({id: s.id, label: s.name,
            detail: s.book_count + (s.book_count === 1 ? ' book' : ' books')})),
          data.message || 'No book has been added yet for this school and class.',
          s => load({school: data.school.id, class: data.class.id, subject: s.id}));
      } else if (data.books) {
        showBooks(data);
      } else {
        box.replaceChildren(el('p', data.message || 'No book has been added yet.'));
      }
    } catch (e) {
      box.replaceChildren(el('p', 'The shelf could not be loaded. Please refresh the page.'));
    }
  }
  load({});
})();

/* Keep the picker aligned with the rest of the landing page. */
(function () {
  const box = document.getElementById('school-shelf');
  if (box) box.setAttribute('style', 'max-width:920px;margin:24px auto 0;padding:0 20px;box-sizing:border-box;text-align:left');
})();
