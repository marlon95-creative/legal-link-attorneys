// Builds one self-contained HTML file (dist/index.html) plus a fragment for pasting into hosts that add their own <html>/<head> (dist/artifact.html).
// Usage: node build-single.mjs   (needs esbuild; `npm i -D esbuild` if you are not using Vite)
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
let esb; try { esb = require('esbuild'); } catch { esb = createRequire('/opt/npm-tools/node_modules/')('esbuild'); }
const { build } = esb;
import { mkdirSync, writeFileSync } from 'node:fs';
const viteEnv = Object.fromEntries(Object.entries(process.env).filter(([k]) => k.startsWith('VITE_')));
const r = await build({
  entryPoints: ['src/main.jsx'], bundle: true, minify: true, write: false, format: 'iife', target: 'es2020', jsx: 'automatic', outdir: 'out',
  loader: { '.jpg': 'dataurl' }, define: { 'process.env.NODE_ENV': '"production"', 'import.meta.env': JSON.stringify(viteEnv) }, nodePaths: ['/opt/npm-tools/node_modules'], logLevel: 'info',
});
const js = r.outputFiles.find((f) => f.path.endsWith('.js')).text.replace(/<\/script/gi, '<\\/script');
const css = r.outputFiles.find((f) => f.path.endsWith('.css')).text;
const head = `<title>Legal Link Attorneys</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&display=swap">
<style>${css}</style>
`;
const frag = `${head}<div id="root"></div>\n<script>${js}</script>\n`;
mkdirSync('dist', { recursive: true });
writeFileSync('dist/artifact.html', frag);
writeFileSync('dist/index.html', `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">${head}</head><body>${frag.slice(head.length)}</body></html>`);
console.log('bytes', frag.length);
