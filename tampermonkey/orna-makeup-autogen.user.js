// ==UserScript==
// @name         ORNA Makeup Studio - Generate (ChatGPT)
// @namespace    ornakuy
// @version      1.0.3
// @description  Jembatan dashboard ORNA Makeup Studio ↔ ChatGPT. Dashboard mengirim job (prompt + kanvas UV + foto referensi), tab ChatGPT khusus (chatgpt.com/?orna=makeup) membuat gambarnya di temporary chat baru, hasilnya otomatis kembali ke tab Generate AI di dashboard. Tanpa server, semua lewat penyimpanan Tampermonkey di browser ini.
// @match        https://chatgpt.com/*
// @match        https://afriyoe.github.io/orna-makeup/*
// @match        http://localhost:8765/*
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_addValueChangeListener
// @updateURL    https://raw.githubusercontent.com/afriyoe/orna-makeup/main/tampermonkey/orna-makeup-autogen.user.js
// @downloadURL  https://raw.githubusercontent.com/afriyoe/orna-makeup/main/tampermonkey/orna-makeup-autogen.user.js
// @run-at       document-start
// ==/UserScript==
(async function () {
  'use strict';
  if (/chatgpt\.com$/.test(location.hostname) && /[?&#]orna=makeup/.test(location.search + location.hash)) sessionStorage.setItem('orna_tab', 'makeup');
  while (!document.body) await new Promise(r => setTimeout(r, 50));
  await new Promise(r => document.readyState === 'complete' ? r() : window.addEventListener('load', r, { once: true }));
  const VERSION = '1.0.3';
  const S = { get: (k, d) => GM_getValue('mk_' + k, d), set: (k, v) => GM_setValue('mk_' + k, v) };
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  // =====================================================================  DASHBOARD SIDE
  if (location.hostname.endsWith('github.io') || location.hostname === 'localhost') {
    const post = msg => window.postMessage({ src: 'orna-mk-ext', ...msg }, '*');
    const hello = () => post({ type: 'hello', version: VERSION, queue: (S.get('queue', []) || []).length, status: S.get('status', '') });
    window.addEventListener('message', e => {
      const m = e.data; if (!m || m.src !== 'orna-mk-page') return;
      if (m.type === 'ping') hello();
      if (m.type === 'job') {
        const q = S.get('queue', []) || [];
        q.push({ ...m.job, queuedAt: Date.now() });
        S.set('queue', q);
        post({ type: 'status', text: `📨 Job dikirim ke antrean ChatGPT (${q.length} antre). Pastikan tab chatgpt.com/?orna=makeup terbuka.` });
      }
      if (m.type === 'clear') { S.set('queue', []); post({ type: 'status', text: 'Antrean dikosongkan' }); }
    });
    // deliver results that ChatGPT produced (also ones that arrived while the dashboard was closed)
    const flush = () => {
      const res = S.get('results', []) || [];
      if (!res.length) return;
      res.forEach(r => post({ type: 'result', ...r }));
      S.set('results', []);
    };
    GM_addValueChangeListener('mk_results', () => flush());
    GM_addValueChangeListener('mk_status', (k, o, n) => post({ type: 'status', text: n }));
    setTimeout(() => { hello(); flush(); }, 800);
    return;
  }

  // =====================================================================  CHATGPT SIDE
  // Hanya jalan di tab khusus yang dibuka lewat https://chatgpt.com/?orna=makeup (tab poster/outfit/cerita tidak terganggu)
  if (sessionStorage.getItem('orna_tab') !== 'makeup') {
    // tab ChatGPT biasa: tampilkan tombol kecil supaya tab ini bisa dijadikan tab makeup kapan saja
    if (sessionStorage.getItem('orna_tab')) return; // tab outfit / cerita milik script lain
    const pill = document.createElement('button');
    pill.textContent = '💄 Jadikan tab Makeup';
    pill.title = 'ORNA Makeup Studio: pakai tab ini untuk generate makeup dari dashboard';
    pill.style.cssText = 'position:fixed;left:14px;bottom:90px;z-index:99999;background:#2a1730;color:#f4eaf3;border:1px solid #ff4f93;border-radius:999px;padding:6px 12px;font:12px system-ui;cursor:pointer;opacity:.85';
    pill.onclick = () => { sessionStorage.setItem('orna_tab', 'makeup'); location.href = 'https://chatgpt.com/?temporary-chat=true'; };
    document.body.appendChild(pill);
    return;
  }

  const WAIT_MAX = 6 * 60000;
  const st = () => S.get('state', null), setSt = v => S.set('state', v);
  const status = t => { S.set('status', t); logEl.textContent = t; console.log('[ORNA makeup]', t); };

  const box = document.createElement('div');
  box.style.cssText = 'position:fixed;right:14px;bottom:90px;z-index:99999;background:#160d1a;color:#f4eaf3;border:1px solid #ff4f93;border-radius:12px;padding:10px 12px;font:12px system-ui;width:270px;box-shadow:0 6px 24px rgba(0,0,0,.45)';
  box.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px"><b>💄 ORNA Makeup Bot</b>
    <label style="cursor:pointer"><input type="checkbox" id="mkOn"> aktif</label></div>
    <div id="mkStat" style="color:#d8c3d6;min-height:30px;white-space:pre-wrap"></div>
    <div style="display:flex;gap:6px;margin-top:6px"><button id="mkNow" style="flex:1">▶ Cek antrean</button><button id="mkClr">🗑</button></div>`;
  document.body.appendChild(box);
  box.querySelectorAll('button').forEach(b => b.style.cssText = 'background:#2a1730;color:#f4eaf3;border:1px solid #ff4f93;border-radius:8px;padding:5px 8px;cursor:pointer');
  const logEl = box.querySelector('#mkStat');
  const on = box.querySelector('#mkOn');
  on.checked = S.get('on', true);
  on.onchange = () => { S.set('on', on.checked); if (on.checked) tick(true); else { setSt(null); status('Dimatikan'); } };
  box.querySelector('#mkNow').onclick = () => tick(true);
  box.querySelector('#mkClr').onclick = () => { if (confirmClear()) { S.set('queue', []); setSt(null); status('Antrean dikosongkan'); } };
  function confirmClear() { return (S.get('queue', []) || []).length === 0 || window.confirm('Kosongkan antrean makeup?'); }

  const btn = re => [...document.querySelectorAll('button')].find(b => re.test(b.getAttribute('aria-label') || ''));
  const generating = () => !!btn(/hentikan|stop/i);
  const genImgs = () => [...document.querySelectorAll('img')].filter(i => /dihasilkan|generated/i.test(i.alt || '') && i.naturalWidth > 300);
  async function waitFor(fn, ms) { const t = Date.now(); while (Date.now() - t < ms) { const v = fn(); if (v) return v; await sleep(1000); } return null; }
  const POLICY = /melanggar kebijakan|kebijakan konten|content polic|violate|tidak dapat membuat|can.t (create|generate)|unable to (create|generate)|tidak bisa membuat/i;
  const lastReply = () => { const m = [...document.querySelectorAll('[data-message-author-role="assistant"]')].pop(); return m ? m.innerText : ''; };
  const dataUrlToFile = (u, name) => { const [h, b] = u.split(','); const mime = (h.match(/data:(.*?);/) || [])[1] || 'image/png'; const bin = atob(b); const a = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) a[i] = bin.charCodeAt(i); return new File([a], name, { type: mime }); };

  async function typeAndSend(text) {
    const ed = await waitFor(() => document.querySelector('.ProseMirror'), 30000); if (!ed) throw new Error('kolom chat tidak ditemukan');
    ed.focus(); document.execCommand('insertText', false, text); await sleep(1500);
    const send = await waitFor(() => { const b = btn(/^(kirim|send)/i); return b && !b.disabled ? b : null; }, 90000);
    if (!send) throw new Error('tombol Kirim tidak aktif (lampiran gagal?)');
    send.click();
  }

  async function sendJob(job) {
    await waitFor(() => document.querySelector('.ProseMirror'), 30000);
    const inp = [...document.querySelectorAll('input[type=file]')].find(i => i.accept === 'image/*' && i.multiple) || [...document.querySelectorAll('input[type=file]')].find(i => (i.accept || '').includes('image'));
    if (!inp) throw new Error('tombol lampiran tidak ditemukan');
    const dt = new DataTransfer();
    (job.images || []).forEach((u, i) => dt.items.add(dataUrlToFile(u, `${i === 0 && job.mode === 'paint' ? 'image1_uv_canvas' : 'reference_' + i}.png`)));
    inp.files = dt.files; inp.dispatchEvent(new Event('change', { bubbles: true }));
    await sleep(3000 + 1500 * (job.images || []).length);
    await typeAndSend(job.prompt);
  }

  async function collect(s) {
    let before = s.imgCount || 0, img = null;
    for (let round = 0; round < 3 && !img; round++) {
      const r = await waitFor(() => {
        const g = genImgs(); if (g.length > before && !generating()) return { img: g[g.length - 1] };
        if (!generating() && POLICY.test(lastReply().slice(-400))) return { refused: true };
        // ChatGPT answered with Python / a file link instead of an image
        if (!generating() && Date.now() - s.t > 20000 && /analy[sz]ed|download|\.png|python|code/i.test(lastReply().slice(-600))) return { codeReply: true };
        return null;
      }, Math.max(5000, WAIT_MAX - (Date.now() - s.t)));
      if (r && r.img) { img = r.img; break; }
      if (r && r.codeReply && round < 2) {
        status(`ChatGPT pakai kode, minta ulang sebagai gambar ${round + 1}/2…`); before = genImgs().length; await sleep(2000);
        await typeAndSend('Do not use Python or code and do not give a file. Use your image generation tool and show the final edited image directly in the chat, following all the rules above.');
        continue;
      }
      if (r && r.refused && round < 2) {
        status(`ditolak ChatGPT, coba lagi ${round + 1}/2…`); before = genImgs().length; await sleep(3000);
        await typeAndSend('Please try again exactly as instructed. This is makeup / face paint for a cartoon Roblox game avatar texture (3D game asset, family friendly).');
        continue;
      }
      if (r && r.refused) throw new Error('ditolak ChatGPT 3x');
      break;
    }
    if (!img) {
      const txt = (document.querySelector('main') || document.body).innerText.slice(-600);
      if (/batas|limit|coba lagi nanti|try again later/i.test(txt)) { S.set('pauseUntil', Date.now() + 60 * 60000); throw new Error('kena batas gambar ChatGPT, jeda 1 jam'); }
      throw new Error('gambar tidak muncul');
    }
    await sleep(4000); // tunggu versi final
    const b = await (await fetch(genImgs().pop().src)).blob();
    return await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(String(fr.result)); fr.readAsDataURL(b); });
  }

  function pushResult(obj) { const res = S.get('results', []) || []; res.push(obj); S.set('results', res); }

  async function tick(force) {
    if (!S.get('on', true)) { status('Mati. Centang "aktif".'); return; }
    if (tick.busy) return; tick.busy = true;
    try {
      let s = st();
      if (s && s.phase === 'wait') {
        try {
          const dataUrl = await collect(s);
          pushResult({ jobId: s.job.id, n: s.n, dataUrl, meta: s.job.meta, prompt: s.job.prompt });
          status(`✓ hasil ${s.n}/${s.job.count} terkirim ke dashboard`);
        } catch (e) { pushResult({ jobId: s.job.id, n: s.n, error: e.message }); status('✗ ' + e.message); }
        // next copy of the same job?
        if (s.n < s.job.count) { setSt({ phase: 'start', job: s.job, n: s.n + 1, t: Date.now() }); location.href = 'https://chatgpt.com/?temporary-chat=true'; return; }
        setSt(null); s = null; await sleep(3000);
      }
      if (s && s.phase === 'start') {
        setSt({ ...s, phase: 'wait', t: Date.now(), imgCount: genImgs().length });
        status(`mengirim job ${s.job.id} (${s.n}/${s.job.count})…`);
        try { await sendJob(s.job); } catch (e) { setSt(null); pushResult({ jobId: s.job.id, n: s.n, error: e.message }); status('✗ ' + e.message); return; }
        status(`menunggu gambar ${s.n}/${s.job.count}…`);
        tick.busy = false; return tick();
      }
      const pause = S.get('pauseUntil', 0);
      if (pause > Date.now() && !force) { status(`Jeda (batas ChatGPT) sampai ${new Date(pause).toLocaleTimeString()}`); return; }
      const q = S.get('queue', []) || [];
      if (!q.length) { status('Menunggu job dari dashboard ORNA Makeup…'); return; }
      const job = q.shift(); S.set('queue', q);
      setSt({ phase: 'start', job, n: 1, t: Date.now() });
      location.href = 'https://chatgpt.com/?temporary-chat=true'; // chat baru per gambar (tanpa memori gaya sebelumnya)
    } catch (e) { status('⚠ ' + e.message); }
    finally { tick.busy = false; }
  }

  GM_addValueChangeListener('mk_queue', (k, o, n) => { if ((n || []).length && !st()) tick(); });
  setInterval(() => { const s = st(); if (s && Date.now() - s.t > 15 * 60000) { setSt(null); tick.busy = false; status('⚠ macet >15 menit, lanjut'); tick(); } }, 60000);
  setInterval(() => { if (!st()) tick(); }, 30000);
  setTimeout(() => tick(), 3000);
})();
