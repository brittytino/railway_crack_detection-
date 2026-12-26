import { $, clamp, fitCanvas } from './util.js';
import { playClip, stop } from './sound.js';

const ROWS = [
  ['healthy', 'Healthy rail', 'A steady roar that swells as each wheel goes by.', '#35BC86'],
  ['crack', 'Surface crack', 'Short, bright clicks as each wheel crosses the gap.', '#F0694A'],
  ['corrugation', 'Corrugation', 'A droning hum as wheels ride over ripples in the railhead.', '#FFC52E'],
  ['weld_failure', 'Weld failure', 'A heavy thump that returns with every wheel over the joint.', '#FFC52E'],
];
const PLAY = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M7 4.5v15l12-7.5z" fill="currentColor"/></svg>';
const HALT = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M6 5h4v14H6zM14 5h4v14h-4z" fill="currentColor"/></svg>';

export function initFaults(peaks) {
  const board = $('#board');
  for (const [kind, name, say, color] of ROWS) {
    const li = document.createElement('li');
    li.innerHTML = `<button type="button" aria-pressed="false"><span class="go-ic">${PLAY}</span><b>${name}</b><span class="say">${say}</span><canvas aria-hidden="true"></canvas></button>`;
    board.append(li);
    const button = li.firstElementChild, icon = $('.go-ic', li);
    let progress = null;
    const bars = peaks[kind];

    const view = fitCanvas($('canvas', li), draw);
    function draw(v = view) {
      if (!v?.w) return;
      const { ctx: c, w, h } = v, slot = w / bars.length, at = progress ? clamp(progress()) : 0;
      c.clearRect(0, 0, w, h);
      bars.forEach((b, i) => {
        const near = progress ? Math.max(0, 1 - Math.abs(i / bars.length - at) * 22) : 0;
        const s = Math.max(2, b * h * (.86 + near * .14));
        c.fillStyle = color;
        c.globalAlpha = !progress || i / bars.length <= at ? 1 : .35;
        c.beginPath(); c.roundRect(i * slot, h / 2 - s / 2, slot * .6, s, 2); c.fill();
      });
      c.globalAlpha = 1;
    }
    function ended() {
      progress = null;
      li.classList.remove('playing');
      icon.innerHTML = PLAY;
      button.setAttribute('aria-pressed', 'false');
      draw();
    }
    button.addEventListener('click', () => {
      if (progress) return stop();
      progress = playClip(`/static/audio/${kind}.ogg`, ended);
      li.classList.add('playing');
      icon.innerHTML = HALT;
      button.setAttribute('aria-pressed', 'true');
      (function loop() { if (progress) { draw(); requestAnimationFrame(loop); } })();
    });
  }
}
