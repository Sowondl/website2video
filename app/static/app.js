const $ = id => document.getElementById(id);
const gen = $('gen'), urlInput = $('url'), prog = $('prog');
const step = $('step'), fill = $('fill'), result = $('result');
const vid = $('vid'), dls = $('dls'), cap = $('cap');
const status = $('status');

let evtSrc = null;

gen.addEventListener('click', start);
urlInput.addEventListener('keydown', e => e.key === 'Enter' && start());

async function start() {
  const url = urlInput.value.trim();
  if (!url) return;
  gen.disabled = true;
  status.querySelectorAll('.err').forEach(el => el.remove());
  prog.style.display = 'block';
  result.style.display = 'none';
  step.textContent = 'Submitting…';
  fill.style.width = '0%';

  try {
    const r = await fetch('/api/generate', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({url}),
    });
    if (!r.ok) throw new Error('Server error ' + r.status);
    const {job_id} = await r.json();
    listen(job_id);
  } catch (e) {
    showErr(e.message);
    gen.disabled = false;
  }
}

function listen(jobId) {
  if (evtSrc) evtSrc.close();
  evtSrc = new EventSource(`/api/progress/${jobId}`);
  evtSrc.onmessage = e => {
    const d = JSON.parse(e.data);
    step.textContent = d.step || '';
    fill.style.width = `${d.progress || 0}%`;
    if (d.status === 'done') { evtSrc.close(); fetchResult(jobId); }
    else if (d.status === 'failed') {
      evtSrc.close();
      showErr(d.step || 'Generation failed');
      gen.disabled = false;
    }
  };
  evtSrc.onerror = () => {
    evtSrc.close();
    showErr('Connection lost');
    gen.disabled = false;
  };
}

async function fetchResult(jobId) {
  const r = await fetch(`/api/result/${jobId}`);
  const d = await r.json();
  if (d.status !== 'done') {
    showErr(d.error || 'Unknown error');
    gen.disabled = false;
    return;
  }

  vid.src = d.video_url;
  vid.load();
  vid.play().catch(() => {});

  dls.innerHTML = [
    ['video.mp4',   d.video_url],
    ['poster.png',  d.poster_url],
    ['caption.txt', d.caption_url],
  ].map(([name, href]) =>
    `<a class="dl" href="${href}" download="${name}">⬇ ${name}</a>`
  ).join('');

  const capRes = await fetch(d.caption_url);
  cap.textContent = await capRes.text();

  prog.style.display = 'none';
  result.style.display = 'block';
  gen.disabled = false;
}

function showErr(msg) {
  prog.style.display = 'none';
  const el = document.createElement('div');
  el.className = 'err';
  el.textContent = '✕ ' + msg;
  status.appendChild(el);
}

function reset() {
  result.style.display = 'none';
  vid.src = '';
  dls.innerHTML = '';
  cap.textContent = '';
  urlInput.value = '';
  urlInput.focus();
  gen.disabled = false;
}
