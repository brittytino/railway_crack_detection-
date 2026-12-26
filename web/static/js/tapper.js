// Tapper, the mascot: a rail cross-section (head, web, foot) with a
// wheel-tapper's hammer. One drawing, six moods, switched with data-mood.
// Pure strings only, so web/tools/export-tapper.mjs can reuse it in Node.

export const MOODS = ['idle', 'listen', 'happy', 'alarm', 'sleep', 'puzzled'];

const BODY =
  'M84 40H156Q180 40 180 64V96Q180 112 164 115L146 119Q137 122 137 134V186Q137 200 152 204' +
  'L178 211Q188 214 188 222V226Q188 232 182 232H58Q52 232 52 226V222Q52 214 62 211L88 204' +
  'Q103 200 103 186V134Q103 122 94 119L76 115Q60 112 60 96V64Q60 40 84 40Z';

export const TAPPER_CSS = `
.tapper{display:block;overflow:visible}
.tapper *{transform-box:view-box}
.tapper .ink{fill:none;stroke:#12181F;stroke-width:8;stroke-linecap:round;stroke-linejoin:round}
.tapper .mood{display:none}
.tapper[data-mood=idle] .m-idle,.tapper[data-mood=listen] .m-listen,.tapper[data-mood=happy] .m-happy,
.tapper[data-mood=alarm] .m-alarm,.tapper[data-mood=sleep] .m-sleep,.tapper[data-mood=puzzled] .m-puzzled{display:inline}
.tapper .bob{transform-origin:120px 232px;animation:t-breathe 3.6s ease-in-out infinite}
.tapper .lids{transform-origin:120px 76px;animation:t-blink 4.8s infinite}
.tapper .swing{transform-origin:168px 158px;transform:rotate(var(--swing,-62deg))}
.tapper[data-mood=listen] .bob{animation:t-lean 2.4s ease-in-out infinite}
.tapper[data-mood=happy] .bob{animation:t-hop .7s cubic-bezier(.3,0,.4,1) 3}
.tapper[data-mood=alarm] .bob{animation:t-shake .5s linear 2}
.tapper[data-mood=sleep] .bob{animation-duration:5.5s}
.tapper .wave{animation:t-wave 1.8s ease-out infinite;opacity:0}
.tapper .wave.b{animation-delay:.45s}.tapper .wave.c{animation-delay:.9s}
.tapper .zed{animation:t-zed 3.4s ease-in-out infinite;opacity:0}
.tapper .zed.b{animation-delay:1.1s}
@keyframes t-breathe{50%{transform:scale(1.012,.985)}}
@keyframes t-lean{0%,100%{transform:skewX(4deg)}50%{transform:skewX(7deg)}}
@keyframes t-hop{0%,100%{transform:none}12%{transform:scale(1.07,.92)}50%{transform:translateY(-20px) scale(.97,1.04)}88%{transform:scale(1.05,.95)}}
@keyframes t-shake{0%,100%{transform:none}25%{transform:translateX(-4px) rotate(-2deg)}75%{transform:translateX(4px) rotate(2deg)}}
@keyframes t-blink{0%,93%,100%{transform:none}96%{transform:scaleY(.08)}}
@keyframes t-wave{0%{opacity:0;transform:translateX(12px)}35%{opacity:1}100%{opacity:0;transform:translateX(-12px)}}
@keyframes t-zed{0%{opacity:0;transform:translate(-6px,8px)}40%{opacity:1}100%{opacity:0;transform:translate(10px,-14px)}}
@media (prefers-reduced-motion:reduce){.tapper *{animation:none!important}.tapper .wave,.tapper .zed{opacity:1}}
`;

const eye = (x) =>
  `<ellipse cx="${x}" cy="77" rx="9.5" ry="12"/><circle cx="${x + 3}" cy="72" r="3.4" fill="#fff"/>`;

let uid = 0;

export function tapperSVG(mood = 'idle', { hammer = true, style = false, label = '' } = {}) {
  const id = `tp${uid++}`;
  const a11y = label ? `role="img" aria-label="${label}"` : 'aria-hidden="true"';
  return `<svg xmlns="http://www.w3.org/2000/svg" class="tapper" data-mood="${mood}" viewBox="0 0 260 240" ${a11y}>
${style ? `<style>${TAPPER_CSS}</style>` : ''}
<defs><clipPath id="${id}"><path d="${BODY}"/></clipPath></defs>
<g class="bob">
  <g class="mood m-idle m-puzzled"><path class="ink" d="M106 152Q82 156 74 180"/></g>
  <g class="mood m-sleep"><path class="ink" d="M106 154Q90 164 88 188"/></g>
  <g class="mood m-listen"><path class="ink" d="M106 152Q58 160 47 104"/></g>
  <g class="mood m-happy"><path class="ink" d="M106 152Q70 150 52 124"/></g>
  <g class="mood m-alarm"><path class="ink" d="M106 152Q62 158 36 134"/></g>
  <path d="${BODY}" fill="#FFC52E"/>
  <g clip-path="url(#${id})">
    <path d="M160 30H200V240H137V120Q160 116 160 96Z" fill="#EFA91A"/>
    <path d="M72 46H150" stroke="#FFE08A" stroke-width="7" stroke-linecap="round"/>
    <path d="M96 158H144" stroke="#F4F7F8" stroke-width="13"/><path d="M137 158H144" stroke="#CBD6DB" stroke-width="13"/>
  </g>
  <path class="ink" d="M58 62Q58 20 120 20T182 62" style="stroke-width:9"/>
  <rect x="44" y="56" width="22" height="42" rx="10" fill="#12181F"/>
  <rect x="174" y="56" width="22" height="42" rx="10" fill="#12181F"/>
  <rect x="49" y="64" width="5" height="26" rx="2.5" fill="#4A5763"/>
  <g class="face">
    <g class="mood m-idle"><g class="lids"><g class="look" fill="#12181F">${eye(98)}${eye(142)}</g></g>
      <path class="ink" d="M111 97Q120 104 129 97" style="stroke-width:5"/></g>
    <g class="mood m-listen"><path class="ink" d="M88 78Q98 85 108 78M132 78Q142 85 152 78" style="stroke-width:5.5"/>
      <path class="ink" d="M113 98H125" style="stroke-width:5"/></g>
    <g class="mood m-happy"><path class="ink" d="M88 80Q98 66 108 80M132 80Q142 66 152 80" style="stroke-width:5.5"/>
      <path d="M106 91H134Q132 108 120 108T106 91Z" fill="#12181F"/></g>
    <g class="mood m-alarm"><g fill="#12181F"><circle cx="98" cy="75" r="13"/><circle cx="142" cy="75" r="13"/></g>
      <g fill="#fff"><circle cx="102" cy="70" r="4.4"/><circle cx="146" cy="70" r="4.4"/></g>
      <ellipse cx="120" cy="101" rx="6" ry="7.5" fill="#12181F"/></g>
    <g class="mood m-sleep"><path class="ink" d="M88 80Q98 87 108 80M132 80Q142 87 152 80" style="stroke-width:5"/>
      <ellipse cx="120" cy="99" rx="4.5" ry="3.5" fill="#12181F"/></g>
    <g class="mood m-puzzled"><g fill="#12181F">${eye(98)}${eye(142)}</g>
      <path class="ink" d="M88 58L106 60M134 54L152 50M112 100Q118 95 128 99" style="stroke-width:5"/></g>
  </g>
  ${hammer ? `<g class="swing">
    <path d="M160 158H254" stroke="#A86B32" stroke-width="7" stroke-linecap="round"/>
    <rect x="241" y="141" width="15" height="34" rx="4" fill="#4A5763"/><rect x="241" y="141" width="15" height="9" rx="4" fill="#7C8B97"/>
  </g>
  <path class="ink" d="M134 152Q152 150 168 158"/><circle cx="168" cy="158" r="7.5" fill="#12181F"/>`
    : '<path class="ink" d="M134 152Q158 158 166 180"/>'}
</g>
<g class="mood m-listen" fill="none" stroke="#12181F" stroke-width="5" stroke-linecap="round">
  <path class="wave" d="M28 64Q20 77 28 90"/><path class="wave b" d="M14 56Q2 77 14 98"/></g>
<g class="mood m-sleep" fill="none" stroke="#4A5763" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">
  <path class="zed" d="M192 32H206L192 48H206"/><path class="zed b" d="M214 8H224L214 20H224"/></g>
<g class="mood m-alarm" stroke="#C8321F" stroke-width="7" stroke-linecap="round"><path d="M96 4L90 -10M120 2V-14M144 4L150 -10"/></g>
</svg>`;
}

/** Fills an element with Tapper and returns a small remote control. */
export function mountTapper(el, mood = el.dataset.tapper || 'idle', options = {}) {
  el.innerHTML = tapperSVG(mood, { label: el.dataset.label || '', ...options });
  const svg = el.firstElementChild;
  return {
    el, svg,
    swing: svg.querySelector('.swing'),
    look: svg.querySelector('.look'),
    get mood() { return svg.dataset.mood; },
    set mood(next) {
      if (svg.dataset.mood === next) return;
      svg.dataset.mood = next;
    },
  };
}
