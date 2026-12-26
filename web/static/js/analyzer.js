// The live demo. Every number shown comes from POST /api/analyze.
import { $, $$, bytes, calm, clamp, fitCanvas } from './util.js';
import { mountTapper } from './tapper.js';
import { SIGNS } from './signs.js';

const LIMIT = 50 * 1024 * 1024;
const TYPES = /\.(wav|mp3|flac|ogg)$/i;
const pct = (v) => `${Math.round(v * 100)}%`;
const sentence = (s) => s.charAt(0) + s.slice(1).toLowerCase();
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const noEmoji = (s) => s.replace(/^[^\p{L}]+/u, '');

export function initAnalyzer() {
  const panel = $('#result'), body = $('#result-body'), input = $('#file'), drop = $('#drop');
  const waiting = mountTapper($('#wait-tapper'), 'idle');
  let player = null;
  let request = null;

  function wait(mood, title, text, busy = false) {
    panel.dataset.state = busy ? 'busy' : 'message';
    panel.setAttribute('aria-busy', busy);
    waiting.mood = mood;
    $('#wait-title').textContent = title;
    $('#wait-text').textContent = text;
    $('#wait-bar').hidden = !busy;
  }

  async function run(form, source, name) {
    request?.abort();
    const mine = (request = new AbortController());
    closePlayer();
    $$('[data-sample]').forEach((b) => b.setAttribute('aria-pressed', b.dataset.sample === form.get('sample')));
    wait('listen', 'Listening', `Filtering and measuring ${name}`, true);
    if (panel.getBoundingClientRect().top > innerHeight * .7) panel.scrollIntoView({ block: 'center', behavior: calm ? 'auto' : 'smooth' });
    try {
      const res = await fetch('/api/analyze', { method: 'POST', body: form, signal: mine.signal });
      const data = await res.json();
      if (!res.ok) throw Object.assign(new Error(data.error), { known: true });
      if (mine !== request) return;
      show(data, source);
    } catch (err) {
      if (err.name === 'AbortError' || mine !== request) return;
      wait('puzzled', 'Tapper couldn’t hear that', err.known ? err.message : 'The analysis server didn’t answer. Check that it is running, then try again.');
    }
  }

  function takeFile(file) {
    if (!file) return;
    if (!TYPES.test(file.name)) return wait('puzzled', 'Not a format Tapper knows', 'Use a WAV, MP3, FLAC or OGG file.');
    if (file.size > LIMIT) return wait('puzzled', 'That file is too large', 'Keep it under 50 MB. Two to ten seconds of audio is plenty.');
    const form = new FormData();
    form.append('file', file);
    run(form, file, file.name);
  }

  input.addEventListener('change', () => { takeFile(input.files[0]); input.value = ''; });
  let depth = 0;
  drop.addEventListener('dragenter', () => { depth++; drop.classList.add('over'); });
  drop.addEventListener('dragleave', () => { if (!--depth) drop.classList.remove('over'); });
  drop.addEventListener('dragover', (e) => e.preventDefault());
  drop.addEventListener('drop', (e) => { e.preventDefault(); depth = 0; drop.classList.remove('over'); takeFile(e.dataTransfer.files[0]); });
  $$('[data-sample]').forEach((b) => b.addEventListener('click', () => {
    const form = new FormData();
    form.append('sample', b.dataset.sample);
    run(form, `/samples/${b.dataset.sample}`, b.dataset.sample);
  }));

  function closePlayer() {
    if (!player) return;
    player.audio.pause();
    if (player.url) URL.revokeObjectURL(player.url);
    player = null;
  }

  function show(d, source) {
    const r = d.named, s = d.sound_only;
    const clash = r.is_crack !== s.is_crack;
    const hinted = d.name_hint !== 'unknown';
    const base = { crack: 85, normal: 15 }[d.name_hint];
    const title = r.is_crack ? (r.defect_type === 'General Defect' ? 'Likely defect' : `Likely ${r.defect_type.toLowerCase()}`) : 'No defect reported';
    const hint = d.name_hint === 'crack' ? 'damage' : 'a healthy rail';
    const read = s.is_crack ? `a likely defect, at ${pct(s.probability)}` : `no defect, at ${pct(s.probability)}`;
    const alone = `On sound alone it reads as ${read}.`;

    body.innerHTML = `
      <div class="verdict">
        <div><p class="verdict-file">${esc(d.file)}</p>
          <h3>${title}</h3>
          <p><span class="pill ${r.is_crack ? 'stop' : clash ? '' : 'go'}">${pct(r.confidence)} confidence</span>
          ${r.is_crack ? `<span class="pill stop">${sentence(r.severity)} severity</span>` : ''}</p>
        </div>
        <div class="verdict-tapper"></div>
        <p class="rec">${esc(noEmoji(r.recommendation))}</p>
      </div>
      ${hinted ? `<div class="conflict"><strong>${clash ? 'The file name decided this, not the sound' : 'The file name raised this score'}</strong>
        The detector took “${esc(d.file)}” as a hint of ${hint}. ${alone}</div>` : ''}
      <div class="wave-box">
        <canvas role="img" aria-label="Waveform of the filtered recording"></canvas>
        <div class="wave-bar">
          <button type="button" class="chip play">Play</button>
          <button type="button" class="chip tab" data-view="wave" aria-pressed="true">Waveform</button>
          <button type="button" class="chip tab" data-view="spec" aria-pressed="false">Spectrogram</button>
          <span class="time">0.0 / ${d.duration.toFixed(1)} s</span>
        </div>
      </div>
      <div class="why">
        <h4>How the sound scored</h4>
        <p>${d.signs.filter((x) => x.tripped).length} of 6 limits crossed. On sound alone the score starts at 10% and each one adds points, for a total of ${pct(s.probability)}.${hinted ? ` The file name then moved the starting point to ${base}%, which gave the result above.` : ''}</p>
        <ul>${d.signs.map((x, i) => `<li class="${x.tripped ? 'hit' : ''}"><span>${SIGNS[i].name}</span>
          <span class="num">${SIGNS[i].show(x.value)}, limit ${SIGNS[i].show(x.limit).replace(' impacts', '')}</span>
          <span class="add">${x.tripped ? `+${Math.round(x.weight * 100)}` : '0'}</span></li>`).join('')}</ul>
        <details><summary>All measurements</summary><dl class="facts">${facts(d)}</dl></details>
      </div>`;

    panel.dataset.state = 'done';
    panel.setAttribute('aria-busy', 'false');
    $('#wait-title').textContent = `${title}, ${pct(r.confidence)} confidence. ${clash ? alone : ''}`;
    mountTapper($('.verdict-tapper', body), clash ? 'puzzled' : r.is_crack ? 'alarm' : 'happy');
    drawBox(d, source);
    body.focus({ preventScroll: true });
    if (!calm) {
      gsap.from([...body.children], { y: 22, opacity: 0, duration: .55, stagger: .07, ease: 'power3.out', clearProps: 'all' });
    }
    document.dispatchEvent(new CustomEvent('rail:analysed', { detail: d }));
    ScrollTrigger.refresh();
  }

  function facts(d) {
    const f = d.features;
    return Object.entries({
      'Sample rate': `${d.sample_rate.toLocaleString('en')} Hz`, Samples: d.samples.toLocaleString('en'), 'RMS level': d.rms.toFixed(3),
      'Spectral centroid': `${Math.round(f.spectral_centroid_mean).toLocaleString('en')} Hz`,
      'Centroid spread': `${Math.round(f.spectral_centroid_std)} Hz`,
      'Spectral rolloff': `${Math.round(f.spectral_rolloff_mean).toLocaleString('en')} Hz`,
      'Spectral bandwidth': `${Math.round(f.spectral_bandwidth_mean).toLocaleString('en')} Hz`,
      'Zero crossing rate': f.zero_crossing_rate_mean.toFixed(3), 'Crossing spread': f.zero_crossing_rate_std.toFixed(3),
      'RMS energy': f.rms_energy_mean.toFixed(3), 'Energy variance': f.rms_energy_std.toFixed(3),
      'High-frequency energy': f.high_freq_energy.toFixed(4), 'Onset irregularity': f.onset_strength_std.toFixed(3), 'Impact events': f.num_peaks,
      ...d.details,
    }).map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('');
  }

  function drawBox(d, source) {
    const canvas = $('.wave-box canvas', body), play = $('.play', body), time = $('.time', body);
    const wave = bytes(d.waveform), spec = bytes(d.spectrogram.data);
    const url = source instanceof File ? URL.createObjectURL(source) : null;
    const audio = new Audio(url || source);
    audio.preload = 'none';
    const me = (player = { audio, url });
    let mode = 'wave', grow = calm ? 1 : 0;
    const image = specImage(d.spectrogram, spec);
    const at = () => clamp(audio.currentTime / d.duration);

    const view = fitCanvas(canvas, paint);
    function paint(v = view) {
      if (!v?.w) return;
      const { ctx: c, w, h } = v, p = at();
      c.clearRect(0, 0, w, h);
      if (mode === 'spec') {
        c.imageSmoothingEnabled = true;
        c.drawImage(image, 0, 0, w * grow, h);
      } else {
        const n = Math.min(wave.length, Math.floor(w / 4)), slot = w / n;
        for (let i = 0; i < n; i++) {
          const k = Math.floor(i / n * wave.length), e = Math.max(k + 1, Math.floor((i + 1) / n * wave.length));
          let peak = 0;
          for (let j = k; j < e; j++) peak = Math.max(peak, wave[j]);
          const s = Math.max(2, peak / 255 * h * .82 * clamp(grow * 2 - i / n));
          c.fillStyle = i / n <= p && p > 0 ? '#FFC52E' : '#8FA0AD';
          c.beginPath(); c.roundRect(i * slot, h / 2 - s / 2, slot * .62, s, 1.5); c.fill();
        }
      }
      if (p > 0) { c.fillStyle = '#fff'; c.fillRect(p * w - 1, 0, 2, h); }
    }
    if (!calm) { const g = { v: 0 }; gsap.to(g, { v: 1, duration: 1, delay: .25, ease: 'power2.out', onUpdate: () => { grow = g.v; paint(); } }); }

    const sync = () => { play.textContent = audio.paused ? 'Play' : 'Pause'; paint(); };
    const loop = () => {
      if (audio.paused || player !== me) return;
      time.textContent = `${audio.currentTime.toFixed(1)} / ${d.duration.toFixed(1)} s`;
      paint(); requestAnimationFrame(loop);
    };
    audio.addEventListener('play', () => { sync(); loop(); });
    audio.addEventListener('pause', sync);
    audio.addEventListener('ended', () => { audio.currentTime = 0; sync(); });
    const start = () => audio.play().catch(() => { time.textContent = 'This browser can’t play the file'; });
    play.addEventListener('click', () => (audio.paused ? start() : audio.pause()));
    canvas.addEventListener('click', (e) => {
      const to = e.offsetX / view.w * d.duration;
      if (audio.readyState) audio.currentTime = to;
      else audio.addEventListener('loadedmetadata', () => { audio.currentTime = to; }, { once: true });
      start();
    });
    $$('.tab', body).forEach((b) => b.addEventListener('click', () => {
      mode = b.dataset.view;
      $$('.tab', body).forEach((o) => o.setAttribute('aria-pressed', o === b));
      canvas.setAttribute('aria-label', mode === 'spec' ? 'Spectrogram of the filtered recording, low tones at the bottom' : 'Waveform of the filtered recording');
      paint();
    }));
  }

  function specImage({ rows, columns }, data) {
    const c = Object.assign(document.createElement('canvas'), { width: columns, height: rows });
    const ctx = c.getContext('2d'), img = ctx.createImageData(columns, rows);
    const ramp = [[16, 22, 29], [44, 66, 86], [106, 126, 140], [239, 169, 26], [255, 236, 178]];
    for (let y = 0; y < rows; y++) for (let x = 0; x < columns; x++) {
      const v = data[(rows - 1 - y) * columns + x] / 255 * (ramp.length - 1), i = Math.min(ramp.length - 2, Math.floor(v));
      const o = (y * columns + x) * 4;
      for (let k = 0; k < 3; k++) img.data[o + k] = ramp[i][k] + (ramp[i + 1][k] - ramp[i][k]) * (v - i);
      img.data[o + 3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    return c;
  }
}
