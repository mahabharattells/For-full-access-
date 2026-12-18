/**
 * turbo_pipeline/render_worker.mjs
 * =================================
 * Renders a 1/N shard of frames at 1080x1920 using Playwright + Headless Chromium
 * with direct WebGL PBR rendering and atomic canvas.toDataURL PNG capture.
 */

import fs from 'fs';
import http from 'http';
import path from 'path';
import { chromium } from 'playwright';

const WORKER_ID = parseInt(process.env.WORKER_ID || '0', 10);
const TOTAL_WORKERS = parseInt(process.env.TOTAL_WORKERS || '20', 10);
const LOCAL_TABS = Math.max(1, parseInt(process.env.LOCAL_TABS || '3', 10));
const WORK_DIR = path.resolve(process.env.WORK_DIR || 'build');
const OUT_DIR = path.resolve(process.env.OUT_DIR || 'chunk_frames');

fs.mkdirSync(OUT_DIR, { recursive: true });

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.png': 'image/png',
};

function startStaticServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = (req.url || '/').split('?')[0];
      const rel = cleanUrl === '/' ? 'renderer.html' : cleanUrl.replace(/^\/+/, '');
      const fullPath = path.join(rootDir, rel);
      if (!fs.existsSync(fullPath)) {
        res.writeHead(404);
        res.end('Not Found');
        return;
      }
      const ext = path.extname(fullPath).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      fs.createReadStream(fullPath).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => {
      resolve({ server, port: server.address().port });
    });
  });
}

async function main() {
  const trackPath = path.join(WORK_DIR, 'camera_track.json');
  const track = JSON.parse(fs.readFileSync(trackPath, 'utf-8'));
  const fStart = track.frame_start;
  const fEnd = track.frame_end;
  const totalFrames = fEnd - fStart + 1;

  const perWorker = Math.ceil(totalFrames / TOTAL_WORKERS);
  const myStart = fStart + WORKER_ID * perWorker;
  const myEnd = Math.min(fEnd, myStart + perWorker - 1);

  if (myStart > fEnd) {
    console.log(`[Worker ${WORKER_ID}] No frames assigned (${myStart} > ${fEnd}).`);
    return;
  }

  console.log(`[Worker ${WORKER_ID}/${TOTAL_WORKERS}] Rendering frames ${myStart}..${myEnd} (${myEnd - myStart + 1} frames) across ${LOCAL_TABS} parallel tabs...`);

  const { server, port } = await startStaticServer(WORK_DIR);
  const url = `http://127.0.0.1:${port}/renderer.html`;

  const browser = await chromium.launch({
    headless: true,
    args: [
      '--use-gl=angle',
      '--use-angle=swiftshader',
      '--enable-unsafe-swiftshader',
      '--ignore-gpu-blocklist',
      '--disable-dev-shm-usage',
      '--no-sandbox',
    ],
  });

  const allFrames = [];
  for (let f = myStart; f <= myEnd; f++) allFrames.push(f);
  let cursor = 0;
  let completed = 0;
  const renderStartMs = Date.now();

  async function runTab(tabIdx) {
    const context = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    page.setDefaultTimeout(120000);
    page.on('console', (msg) => {
      if (msg.type() === 'error') console.error(`[Tab ${tabIdx}] console.error:`, msg.text());
    });
    await page.goto(url, { waitUntil: 'networkidle', timeout: 120000 });
    await page.waitForFunction(() => window.__TURBO_READY__ === true || window.__TURBO_ERROR__, { timeout: 120000 });
    const err = await page.evaluate(() => window.__TURBO_ERROR__ || null);
    if (err) throw new Error(`Renderer init error: ${err}`);

    // Warm-up shader compile once per tab
    await page.evaluate((f0) => window.renderFrame(f0), myStart);

    let checkedFirst = false;
    while (cursor < allFrames.length) {
      const f = allFrames[cursor++];
      const doCheck = (tabIdx === 0 && !checkedFirst);
      const res = await page.evaluate(
        ({ frameNum, checkLuma }) => window.renderFrameToDataURL(frameNum, checkLuma),
        { frameNum: f, checkLuma: doCheck },
      );
      if (doCheck) {
        checkedFirst = true;
        console.log(`[Worker ${WORKER_ID}] Frame ${f} brightness check: meanRGB=(${res.meanR}, ${res.meanG}, ${res.meanB})`);
        if ((res.meanR + res.meanG + res.meanB) < 6.0) {
          throw new Error(`Rendered frame ${f} is completely black! meanRGB=(${res.meanR}, ${res.meanG}, ${res.meanB})`);
        }
      }
      const outPath = path.join(OUT_DIR, `frame_${String(f).padStart(4, '0')}.jpg`);
      const b64 = res.dataUrl.slice(res.dataUrl.indexOf(',') + 1);
      fs.writeFileSync(outPath, Buffer.from(b64, 'base64'));
      completed++;
      if (completed === 1 || completed % 10 === 0 || completed === allFrames.length) {
        const dtSec = Math.max(0.1, (Date.now() - renderStartMs) / 1000);
        const fpsNow = (completed / dtSec).toFixed(2);
        const remSec = Math.round((allFrames.length - completed) / Math.max(0.01, completed / dtSec));
        const pct = ((completed / allFrames.length) * 100).toFixed(1);
        const mm = Math.floor(remSec / 60);
        const ss = String(remSec % 60).padStart(2, '0');
        console.log(`[Worker ${String(WORKER_ID).padStart(2, '0')}] ${completed}/${allFrames.length} frames (${pct}%) | ${fpsNow} fps | ETA ${mm}m ${ss}s`);
      }
    }
    await context.close();
  }

  const t0 = Date.now();
  await Promise.all(Array.from({ length: LOCAL_TABS }, (_, idx) => runTab(idx)));
  const elapsed = ((Date.now() - t0) / 1000).toFixed(1);
  console.log(`[Worker ${WORKER_ID}] Rendered ${allFrames.length} frames in ${elapsed}s!`);

  await browser.close();
  server.close();
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
