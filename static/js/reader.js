const box = document.getElementById('pages'), status = document.getElementById('status');
let zoom = 1, doc = null, run = 0;

async function draw() {
  const mine = ++run;
  const width = Math.min(box.clientWidth - 24, 900) * zoom;
  box.querySelectorAll('.page').forEach(p => p.remove());
  const first = (await doc.getPage(1)).getViewport({ scale: 1 });
  const seen = new IntersectionObserver(entries => entries.forEach(async e => {
    if (!e.isIntersecting || mine !== run) return;
    seen.unobserve(e.target);
    const page = await doc.getPage(+e.target.dataset.n);
    const base = page.getViewport({ scale: 1 });
    const view = page.getViewport({ scale: width / base.width * Math.min(window.devicePixelRatio || 1, 2) });
    const canvas = document.createElement('canvas');
    canvas.width = view.width; canvas.height = view.height;
    e.target.style.height = 'auto';
    e.target.append(canvas);
    await page.render({ canvasContext: canvas.getContext('2d'), viewport: view }).promise;
  }), { rootMargin: '600px' });
  for (let n = 1; n <= doc.numPages; n++) {
    const d = document.createElement('div');
    d.className = 'page'; d.dataset.n = n;
    d.style.width = width + 'px'; d.style.height = width * first.height / first.width + 'px';
    d.setAttribute('role', 'img'); d.setAttribute('aria-label', `Page ${n} of ${doc.numPages}`);
    box.append(d); seen.observe(d);
  }
}
const setZoom = z => { if (doc) { zoom = Math.min(3, Math.max(.5, z)); draw(); } };
document.getElementById('in').onclick = () => setZoom(zoom + .25);
document.getElementById('out').onclick = () => setZoom(zoom - .25);
try {
  const base = new URL(box.dataset.base, location.href).href;
  const pdfjs = await import(box.dataset.lib);
  pdfjs.GlobalWorkerOptions.workerSrc = box.dataset.worker;
  doc = await pdfjs.getDocument({
    url: box.dataset.url, withCredentials: true,
    // Scanned pages (JPEG 2000, JBIG2) and some fonts need these extra files.
    wasmUrl: base + 'wasm/', iccUrl: base + 'iccs/',
    cMapUrl: base + 'cmaps/', cMapPacked: true, standardFontDataUrl: base + 'standard_fonts/',
  }).promise;
  status.remove();
  await draw();
} catch (err) {
  console.error(err);
  status.textContent = 'This PDF could not be opened. Please check your internet and try again.';
}
