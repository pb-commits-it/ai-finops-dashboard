import { execFileSync } from 'node:child_process';
import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import lighthouse from 'lighthouse';
import desktopConfig from 'lighthouse/core/config/desktop-config.js';
import puppeteer from 'puppeteer-core';
import { startUiTestServer } from './ui-server.mjs';

const rootDir = fileURLToPath(new URL('../..', import.meta.url));
const distDir = resolve(rootDir, 'dist');
const axeSource = readFileSync(
  resolve(rootDir, 'node_modules/axe-core/axe.min.js'),
  'utf8',
);
const ledgerDoc = JSON.parse(
  readFileSync(resolve(rootDir, 'projections/srh-run2.finops.v1.json'), 'utf8'),
);

function findChromeExecutable() {
  const candidates = [
    process.env.CHROME_PATH,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ].filter(Boolean);
  for (const p of candidates) {
    if (p && existsSync(p)) return p;
  }
  throw new Error('No local Chrome/Chromium binary found for verify-ui.mjs');
}

function readGitHeadSha() {
  try {
    return execFileSync('git', ['rev-parse', 'HEAD'], {
      cwd: rootDir,
      encoding: 'utf8',
    }).trim();
  } catch {
    return 'unknown';
  }
}

function expectedFactValue(factKey) {
  const [q8, nemo, q14] = ledgerDoc.models;
  const map = {
    hardware: ledgerDoc.hardware,
    'set.held_out': String(ledgerDoc.upstream_p10.held_out_tickets),
    'policy.threshold': ledgerDoc.policy.threshold_display,
    'model.0': q8.model_id,
    'model.1': nemo.model_id,
    'model.2': q14.model_id,
    'q8.tokens': q8.total_engine_tokens.toLocaleString('en-US'),
    'nemo.tokens': nemo.total_engine_tokens.toLocaleString('en-US'),
    'q14.tokens': q14.total_engine_tokens.toLocaleString('en-US'),
    'q14.prompt': q14.prompt_tokens.toLocaleString('en-US'),
    'q14.comp': q14.completion_tokens.toLocaleString('en-US'),
    'q14.resolved': String(q14.resolved_correctly),
    'q14.gated_desk': '$676.23',
    'q14.gated_per_res': '$2.99',
    'q14.gated_savings': '-53.0%',
  };
  return map[factKey] ?? null;
}

function shortTempBase() {
  return tmpdir().length <= 60 ? tmpdir() : existsSync('/tmp') ? '/tmp' : tmpdir();
}

function makeShortProfileDir(prefix) {
  return mkdtempSync(join(shortTempBase(), prefix));
}

function chromeLaunchEnv() {
  const base = shortTempBase();
  return base === tmpdir() ? process.env : { ...process.env, TMPDIR: base };
}

async function runIsolatedLighthouse(url, config) {
  const lhCategories = ['performance', 'accessibility', 'best-practices'];
  const profileDir = makeShortProfileDir('p09-lh-');
  const lhBrowser = await puppeteer.launch({
    executablePath: findChromeExecutable(),
    headless: true,
    userDataDir: profileDir,
    env: chromeLaunchEnv(),
    args: ['--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--hide-scrollbars'],
  });
  try {
    const port = Number(new URL(lhBrowser.wsEndpoint()).port);
    return await lighthouse(
      url,
      {
        port,
        output: 'json',
        logLevel: 'error',
        onlyCategories: lhCategories,
      },
      config,
    );
  } finally {
    await lhBrowser.close();
    rmSync(profileDir, { recursive: true, force: true });
  }
}

async function run() {
  if (!existsSync(resolve(distDir, 'overview.html'))) {
    throw new Error('dist/overview.html missing; run `npm run build` first.');
  }
  const outArg = process.argv[2] ?? process.env.UI_EVIDENCE_DIR ?? null;
  const outDir = outArg ? resolve(outArg) : null;
  if (outDir) mkdirSync(outDir, { recursive: true });

  const { server, baseUrl, setUpstreamMode, setLedgerMode } =
    await startUiTestServer(distDir);
  const e2eProfileDir = makeShortProfileDir('p09-ui-');
  let browser = await puppeteer.launch({
    executablePath: findChromeExecutable(),
    headless: true,
    userDataDir: e2eProfileDir,
    env: chromeLaunchEnv(),
    args: ['--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--hide-scrollbars'],
  });

  const summary = {
    headSha: readGitHeadSha(),
    prerenderNoJs: {},
    pages: [],
    interactiveSimulator: null,
    cohostedFallbackE2E: null,
    lighthouseMobile: null,
    lighthouseDesktop: null,
    failures: [],
  };

  try {
    const htmlFiles = [
      'index.html',
      'overview.html',
      'tokens-latency.html',
      'simulator.html',
      'method.html',
    ];
    // 0. Prerender check with JavaScript disabled
    const noJsPage = await browser.newPage();
    await noJsPage.setJavaScriptEnabled(false);
    await noJsPage.setViewport({ width: 1440, height: 900 });
    for (const file of htmlFiles) {
      await noJsPage.goto(`${baseUrl}/${file}`, { waitUntil: 'networkidle0' });
      const info = await noJsPage.evaluate(() => ({
        hasMain: Boolean(document.querySelector('main#main')),
        h1: document.querySelector('h1')?.textContent?.trim() ?? '',
        plates: document.querySelectorAll('.plate').length,
      }));
      summary.prerenderNoJs[file] = info;
      if (!info.hasMain || !info.h1 || info.plates < 2) {
        summary.failures.push(`${file}: prerender no-JS check failed`);
      }
    }
    await noJsPage.close();

    // 1. All 4 screens at 1440x900 and 390x844
    const screens = ['overview', 'tokens-latency', 'simulator', 'method'];
    const sizes = [
      { label: '1440', w: 1440, h: 900, dpr: 1, mobile: false },
      { label: '390', w: 390, h: 844, dpr: 2, mobile: true },
    ];
    for (const screen of screens) {
      for (const s of sizes) {
        const page = await browser.newPage();
        const logs = [];
        const mutations = [];
        const externalRequests = [];
        page.on('console', (m) => {
          if (m.type() === 'error') logs.push(`console: ${m.text()}`);
        });
        page.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
        page.on('request', (req) => {
          const reqUrl = req.url();
          if (req.method() !== 'GET') mutations.push(`${req.method()} ${reqUrl}`);
          if (
            !reqUrl.startsWith('http://127.0.0.1:') &&
            !reqUrl.startsWith('data:') &&
            !reqUrl.startsWith('blob:') &&
            !reqUrl.startsWith('about:')
          ) {
            externalRequests.push(reqUrl);
          }
        });
        page.on('response', (res) => {
          if (res.status() >= 400 && !res.url().endsWith('/favicon.ico')) {
            logs.push(`http ${res.status()}: ${res.url()}`);
          }
        });

        await page.setViewport({
          width: s.w,
          height: s.h,
          deviceScaleFactor: s.dpr,
          isMobile: s.mobile,
          hasTouch: s.mobile,
        });
        await page.goto(`${baseUrl}/${screen}.html`, { waitUntil: 'networkidle0' });
        await page.evaluate(() => document.fonts.ready);

        const metrics = await page.evaluate(() => {
          const vw = document.documentElement.clientWidth;
          const over = [];
          for (const el of document.querySelectorAll('body *')) {
            const cs = getComputedStyle(el);
            if (cs.display === 'none' || cs.visibility === 'hidden') continue;
            const b = el.getBoundingClientRect();
            if (b.width === 0 || b.height === 0) continue;
            let p = el.parentElement;
            let scroller = false;
            while (p) {
              const o = getComputedStyle(p).overflowX;
              if (o === 'auto' || o === 'scroll' || o === 'hidden') {
                scroller = true;
                break;
              }
              p = p.parentElement;
            }
            if (!scroller && (b.right > vw + 0.5 || b.left < -0.5)) {
              over.push(`${el.tagName.toLowerCase()}.${[...el.classList].join('.')}`);
            }
          }
          const fontsBad = [...document.fonts]
            .map((f) => `${f.family} ${f.status}`)
            .filter((x) => !x.endsWith('loaded'));
          const facts = [...document.querySelectorAll('[data-fact]')].map((el) => ({
            key: el.dataset.fact,
            text: el.textContent?.trim() ?? '',
          }));
          const bodyText = document.body.innerText;
          return {
            overflowPx: Math.max(0, document.documentElement.scrollWidth - vw),
            over,
            fontsBad,
            facts,
            plates: document.querySelectorAll('.plate').length,
            demoVisible: /Demo\s*·\s*fictional client/i.test(bodyText),
            synthVisible: /Synthetic data/i.test(bodyText),
            storageKeys: window.localStorage.length + window.sessionStorage.length,
            cookies: document.cookie.length,
          };
        });

        const factErrors = metrics.facts
          .filter((f) => {
            const want = expectedFactValue(f.key);
            return want === null || !f.text.includes(want);
          })
          .map((f) => `${f.key}: "${f.text}" != "${expectedFactValue(f.key)}"`);

        await page.addScriptTag({ content: axeSource });
        const axeViolations = await page.evaluate(async () => {
          const res = await window.axe.run(document, { resultTypes: ['violations'] });
          return res.violations.map((v) => ({ id: v.id, impact: v.impact, n: v.nodes.length }));
        });

        if (outDir) {
          await page.screenshot({
            path: resolve(outDir, `${screen}-${s.label}.png`),
            fullPage: true,
          });
        }

        // 2. Simulator Steer CE-1 fallback honesty check on 1440
        if (screen === 'simulator' && s.w === 1440) {
          await page.click('#c-gate');
          const ungatedAnn = await page.$eval('#sim-q14-ann', (e) => e.textContent.trim());
          await page.click('#c-gate');
          const gatedAnn = await page.$eval('#sim-q14-ann', (e) => e.textContent.trim());

          await page.click('#btn-mode-smp');
          const smp = await page.evaluate(async () => {
            const axeRes = await window.axe.run(document, { resultTypes: ['violations'] });
            return {
              banner: document.querySelector('#fb-status')?.textContent?.trim() ?? '',
              provStrip: document.querySelector('.prov-strip')?.innerText?.replace(/\s+/g, ' ').trim() ?? '',
              provKind: document.querySelector('#prov-kind')?.textContent?.trim() ?? '',
              badge: document.querySelector('#prov-badge-primary')?.textContent?.trim() ?? '',
              bestLbl: document.querySelector('#sim-best-lbl')?.textContent?.trim() ?? '',
              bestAnn: document.querySelector('#sim-q14-ann')?.textContent?.trim() ?? '',
              overflowPx: Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth),
              axeCount: axeRes.violations.length,
              storageKeys: window.localStorage.length + window.sessionStorage.length,
            };
          });
          if (outDir) {
            await page.screenshot({
              path: resolve(outDir, 'simulator-fallback-1440.png'),
              fullPage: true,
            });
          }

          await page.click('#btn-mode-rec');
          const restored = await page.evaluate(() => ({
            provKind: document.querySelector('#prov-kind')?.textContent?.trim() ?? '',
            badge: document.querySelector('#prov-badge-primary')?.textContent?.trim() ?? '',
            bestLbl: document.querySelector('#sim-best-lbl')?.textContent?.trim() ?? '',
          }));

          const honestyOk =
            smp.provKind === 'Sample data · not a model run' &&
            smp.badge === 'Sample · example-run.v1' &&
            !/Recorded model run/i.test(smp.provStrip) &&
            !/Measured · #10 SHA/i.test(smp.provStrip) &&
            smp.bestLbl.includes('sample-large-14b (synthetic)') &&
            !smp.bestLbl.includes('Qwen3-14B') &&
            smp.bestAnn === '$82,585' &&
            restored.provKind === 'Recorded model run' &&
            restored.badge === 'Measured · #10 SHA' &&
            restored.bestLbl === 'Qwen3-14B + write gate (annual)' &&
            smp.overflowPx === 0 &&
            smp.axeCount === 0 &&
            smp.storageKeys === 0;

          summary.interactiveSimulator = {
            honestyContractPass: honestyOk,
            ungatedQ14Annual: ungatedAnn,
            gatedQ14Annual: gatedAnn,
            sample: smp,
            restored,
          };
          if (!honestyOk) {
            summary.failures.push('simulator Steer CE-1 fallback honesty check failed');
          }
        }

        const rec = {
          screen,
          viewport: `${s.w}x${s.h}`,
          overflowPx: metrics.overflowPx,
          overElems: metrics.over,
          fontsBad: metrics.fontsBad,
          logs,
          mutations,
          externalRequests,
          storageKeys: metrics.storageKeys,
          cookies: metrics.cookies,
          plates: metrics.plates,
          factsChecked: metrics.facts.length,
          factErrors,
          axeViolations,
        };
        summary.pages.push(rec);
        if (
          metrics.overflowPx > 0 ||
          metrics.over.length > 0 ||
          metrics.fontsBad.length > 0 ||
          logs.length > 0 ||
          mutations.length > 0 ||
          externalRequests.length > 0 ||
          metrics.storageKeys > 0 ||
          metrics.cookies > 0 ||
          !metrics.demoVisible ||
          !metrics.synthVisible ||
          factErrors.length > 0 ||
          axeViolations.length > 0
        ) {
          summary.failures.push(`${screen}@${s.w}x${s.h} failed UI gate: ${JSON.stringify(rec)}`);
        }
        await page.close();
      }
    }

    // 3. Co-hosted /support/ai-finops-dashboard/ blocked & tampered #10 E2E fallback + /api/ 404
    const e2ePage = await browser.newPage();
    await e2ePage.setViewport({ width: 1440, height: 900 });
    setUpstreamMode('503');
    await e2ePage.goto(`${baseUrl}/support/ai-finops-dashboard/overview.html`, {
      waitUntil: 'networkidle0',
    });
    const blocked503 = await e2ePage.evaluate(() => ({
      provKind: document.querySelector('#prov-kind')?.textContent?.trim() ?? '',
      badge: document.querySelector('#prov-badge-primary')?.textContent?.trim() ?? '',
      banner: document.querySelector('.fallback-banner.is-sample')?.textContent?.trim() ?? '',
    }));

    setUpstreamMode('tampered');
    await e2ePage.goto(`${baseUrl}/support/ai-finops-dashboard/overview.html`, {
      waitUntil: 'networkidle0',
    });
    const tampered200 = await e2ePage.evaluate(() => ({
      provKind: document.querySelector('#prov-kind')?.textContent?.trim() ?? '',
      badge: document.querySelector('#prov-badge-primary')?.textContent?.trim() ?? '',
    }));

    const apiStatus = await e2ePage.evaluate(async () => {
      const r = await fetch('/support/ai-finops-dashboard/api/v1/status');
      return r.status;
    });

    // M1 E2E regression: blocked recorded ledger + ?mode=recorded + clicking #btn-mode-rec
    setLedgerMode('404');
    await e2ePage.goto(`${baseUrl}/simulator.html?mode=recorded`, {
      waitUntil: 'networkidle0',
    });
    const m1BeforeClick = await e2ePage.evaluate(() => ({
      provKind: document.querySelector('#prov-kind')?.textContent?.trim() ?? '',
      badge: document.querySelector('#prov-badge-primary')?.textContent?.trim() ?? '',
      recBtnDisabled: Boolean(document.querySelector('#btn-mode-rec')?.disabled),
      bestLbl: document.querySelector('#sim-best-lbl')?.textContent?.trim() ?? '',
    }));
    await e2ePage.click('#btn-mode-rec').catch(() => {});
    const m1AfterClick = await e2ePage.evaluate(() => ({
      provKind: document.querySelector('#prov-kind')?.textContent?.trim() ?? '',
      badge: document.querySelector('#prov-badge-primary')?.textContent?.trim() ?? '',
      provStrip: document.querySelector('.prov-strip')?.innerText?.replace(/\s+/g, ' ').trim() ?? '',
    }));
    setLedgerMode('ok');
    await e2ePage.close();

    const m1Ok =
      m1BeforeClick.provKind === 'Sample data · not a model run' &&
      m1BeforeClick.badge === 'Sample · example-run.v1' &&
      m1BeforeClick.recBtnDisabled === true &&
      m1BeforeClick.bestLbl.includes('sample-large-14b (synthetic)') &&
      m1AfterClick.provKind === 'Sample data · not a model run' &&
      m1AfterClick.badge === 'Sample · example-run.v1' &&
      !/Recorded model run/i.test(m1AfterClick.provStrip) &&
      !/Measured · #10 SHA/i.test(m1AfterClick.provStrip);

    const e2eOk =
      blocked503.provKind === 'Sample data · not a model run' &&
      blocked503.badge === 'Sample · example-run.v1' &&
      blocked503.banner.includes('Sample data · standalone fallback') &&
      tampered200.provKind === 'Sample data · not a model run' &&
      apiStatus === 404 &&
      m1Ok;
    summary.cohostedFallbackE2E = {
      pass: e2eOk,
      blocked503,
      tampered200,
      apiStatus,
      missingLedgerForcedRecordedM1: { pass: m1Ok, beforeClick: m1BeforeClick, afterClick: m1AfterClick },
    };
    if (!e2eOk) {
      summary.failures.push(`Co-hosted #10 fallback E2E failed: ${JSON.stringify(summary.cohostedFallbackE2E)}`);
    }

    // Close the E2E/axe browser before Lighthouse so peak Chrome processes stays at 1
    // and Lighthouse runs with clean profiles and zero residual DevTools emulation state.
    await browser.close();
    browser = null;

    // 4. Sequential isolated Mobile & Desktop Lighthouse runs (fresh Chrome & profile per pass)
    const lhMob = await runIsolatedLighthouse(`${baseUrl}/overview.html`, undefined);
    const lhDesk = await runIsolatedLighthouse(`${baseUrl}/overview.html`, desktopConfig);

    const extractLh = (res) => ({
      performance: res?.lhr?.categories?.performance?.score ?? 0,
      accessibility: res?.lhr?.categories?.accessibility?.score ?? 0,
      bestPractices: res?.lhr?.categories?.['best-practices']?.score ?? 0,
      cls: res?.lhr?.audits?.['cumulative-layout-shift']?.numericValue ?? null,
      lcpMs: Math.round(res?.lhr?.audits?.['largest-contentful-paint']?.numericValue ?? 0),
      tbtMs: Math.round(res?.lhr?.audits?.['total-blocking-time']?.numericValue ?? 0),
    });
    summary.lighthouseMobile = extractLh(lhMob);
    summary.lighthouseDesktop = extractLh(lhDesk);

    for (const [label, sc] of [
      ['mobile', summary.lighthouseMobile],
      ['desktop', summary.lighthouseDesktop],
    ]) {
      if (sc.performance < 0.95 || sc.accessibility < 1.0 || sc.bestPractices < 1.0) {
        summary.failures.push(`Lighthouse ${label} below threshold: ${JSON.stringify(sc)}`);
      }
    }
  } finally {
    if (browser) {
      await browser.close();
    }
    rmSync(e2eProfileDir, { recursive: true, force: true });
    server.close();
  }

  if (outDir) {
    writeFileSync(
      resolve(outDir, 'verify-ui-receipt.json'),
      `${JSON.stringify(summary, null, 2)}\n`,
      'utf8',
    );
  }
  process.stdout.write(`${JSON.stringify(summary, null, 2)}\n`);
  if (summary.failures.length > 0) {
    process.exit(1);
  }
}

run().catch((err) => {
  process.stderr.write(`${String(err?.stack ?? err)}\n`);
  process.exit(1);
});
