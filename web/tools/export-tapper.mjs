// Writes standalone, self-animating SVGs of the mascot for the Streamlit app,
// the favicon and the README.  Run: node web/tools/export-tapper.mjs
import { writeFileSync } from 'node:fs';
import { MOODS, tapperSVG } from '../static/js/tapper.js';

const out = new URL('../static/img/', import.meta.url);
for (const mood of MOODS) {
  writeFileSync(new URL(`tapper-${mood}.svg`, out), tapperSVG(mood, { style: true, label: 'Tapper, the mascot' }));
}
