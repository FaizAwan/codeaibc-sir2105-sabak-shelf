'use strict';
// A refresh must not send the form again and make new students or PINs.
try { history.replaceState(null, '', document.body.dataset.done); } catch { /* not allowed in a sandbox */ }
document.getElementById('print').addEventListener('click', () => window.print());
