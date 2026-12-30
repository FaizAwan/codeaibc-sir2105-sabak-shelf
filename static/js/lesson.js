'use strict';
/* The YouTube player loads only when a student taps play, to save mobile data. */
(() => {
  let api;
  const loadApi = () => api ||= new Promise((ok, fail) => {
    if (window.YT && window.YT.Player) return ok();
    window.onYouTubeIframeAPIReady = ok;
    const s = document.createElement('script');
    s.src = 'https://www.youtube.com/iframe_api';
    s.onerror = () => { api = null; s.remove(); fail(new Error('YouTube blocked or offline')); };
    document.head.append(s);
  });
  const csrf = document.querySelector('[name=csrfmiddlewaretoken]');
  // The token goes in the body (no custom header), so this also works inside a sandboxed page.
  const done = () => fetch(location.pathname, {
    method: 'POST', credentials: 'include', body: new URLSearchParams({ action: 'video_done', csrfmiddlewaretoken: csrf ? csrf.value : '' }),
  }).catch(() => {});
  const problem = (box, text) => {
    const p = document.createElement('p');
    p.className = 'form-error'; p.setAttribute('role', 'alert'); p.textContent = text;
    box.replaceChildren(p); box.classList.add('broken');
  };
  document.querySelectorAll('[data-video]').forEach(box => {
    box.querySelector('button').addEventListener('click', async () => {
      // In a sandboxed page (CodeAIBC Studio) YouTube's player cannot run, so open the video on YouTube instead.
      if (window.origin === 'null') return void window.open('https://www.youtube.com/watch?v=' + encodeURIComponent(box.dataset.video), '_blank', 'noopener');
      const button = box.querySelector('button');
      button.disabled = true;
      try { await loadApi(); } catch { button.disabled = false; return problem(box, 'The video could not load. Please check your internet and open the lesson again.'); }
      const frame = document.createElement('div');
      box.replaceChildren(frame);
      new YT.Player(frame, {
        host: 'https://www.youtube-nocookie.com', videoId: box.dataset.video, width: '100%', height: '100%',
        playerVars: { autoplay: 1, rel: 0, playsinline: 1 },
        events: {
          onStateChange: e => { if (e.data === YT.PlayerState.ENDED) done(); },
          onError: () => problem(box, 'This video cannot play here. Use "Open on YouTube" below, or tell your teacher.'),
        },
      });
    });
  });
})();
