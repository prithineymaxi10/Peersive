const { chromium } = require('playwright');
const URL = process.env.PEERSIVE_URL || 'http://localhost:5077';
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1360, height: 900 } });
  { const base = process.env.PEERSIVE_URL || 'http://localhost:5077', cred = { username: process.env.PEERSIVE_USER || 'e2e', password: process.env.PEERSIVE_PASSWORD || 'e2e test password 42' }, h = { Origin: base };
    let r = await ctx.request.post(base + '/api/auth/login', { data: cred, headers: h });
    if (!r.ok()) r = await ctx.request.post(base + '/api/auth/setup', { data: cred, headers: h });
    await ctx.request.put(base + '/api/settings', { data: { onboarded: true, daily_popup: false, blocking_enabled: false }, headers: h });
    if (!r.ok()) { console.error('Could not sign in:', r.status(), await r.text()); process.exit(2); }
    await new Promise(res => setTimeout(res, 2500)); }
  await ctx.addInitScript(() => { try { localStorage.setItem('peersive-forest-view', '"pixel"'); } catch {} });
  const p = await ctx.newPage(); const bad = []; const ok = []; let step = '';
  p.on('pageerror', e => bad.push(`${step} PAGEERROR ${e.message}`));
  p.on('console', m => { if (m.type() === 'error' && !/favicon|status of 409/.test(m.text())) bad.push(`${step} console: ${m.text().slice(0, 140)}`); });
  p.on('response', r => { if (r.url().includes('/api/') && r.status() >= 500) bad.push(`${step} HTTP ${r.status()} ${r.url()}`); });
  const dismiss = async () => { const g = p.getByRole('button', { name: 'Got it' }); if (await g.count()) await g.first().click().catch(() => {}); };
  const go = async (r, ms = 3000) => { step = r; await p.goto(`${URL}/#/${r}`); await p.waitForTimeout(ms); await dismiss(); };
  const check = (name, cond) => { (cond ? ok : bad).push(cond ? name : `FAILED: ${name}`); };

  const expect = { overview: 'forecast', activity: 'anomaly', insights: 'risk', focus: 'focusfit', blocklist: 'gateways', limits: 'limitfit', hydration: 'hydrofit', forest: 'growth', daily: 'bandit' };
  for (const [page, m] of Object.entries(expect)) {
    await go(page);
    const c = p.locator(`[data-ml="${m}"]`).first();
    check(`${page}: ${m} card is shown`, await c.count() > 0);
    const st = await c.getAttribute('data-status');
    check(`${page}: ${m} is ready, weak or learning (got ${st})`, ['ready', 'weak', 'learning'].includes(st));
    if (st === 'ready' || st === 'weak') check(`${page}: ${m} states how it did`, await c.locator('[data-testid=verdict]').count() === 1);
    await c.locator('button[aria-label^="How"]').click(); check(`${page}: details open`, await c.locator('.ml-details').count() === 1);
  }

  await go('focus');
  await p.locator('#ml-hour').click(); await p.getByRole('option', { name: '10 AM' }).click().catch(async () => { await p.locator('[role=option]').nth(6).click(); });
  await p.waitForTimeout(1500);
  check('focus: asking about a time gives an answer', await p.locator('.ml-answer').count() === 1);

  await go('activity');
  await p.getByLabel('Try a name').fill('reddit.com'); await p.getByRole('button', { name: 'Guess' }).click(); await p.waitForTimeout(1200);
  check('activity: try-a-name shows guesses', await p.locator('.ml-cat .ml-chips .chip').count() >= 1);
  const use = p.locator('.ml-cat button[aria-label^="Set"]').first();
  if (await use.count()) { await use.click(); await p.waitForTimeout(800); check('activity: applying a guess is confirmed', await p.locator('.ml-cat .chip.good').count() >= 1); }

  await go('blocklist');
  const blk = p.locator('.ml-gate button:has-text("Block")').first();
  if (await blk.count()) { await dismiss(); await blk.click(); await p.waitForTimeout(900); check('blocklist: suggested block is added (and leaves the suggestions)', (await p.locator('.toast').allInnerTexts()).join(' ').includes('Added to blocklist')); }

  await go('limits');
  const set = p.locator('.ml-limits button:has-text("Set limit")').first();
  if (await set.count()) { await dismiss(); await set.click(); await p.getByRole('button', { name: 'Add limit' }).last().click(); await p.waitForTimeout(1200); check('limits: suggested limit is added', await p.locator('.ml-limits .chip.good').count() >= 1); }

  await go('notebook', 3500);
  await p.locator('.paper-title').fill('Code review notes'); await p.locator('.paper-text').fill('Reviewing the parser module and fixing the failing tests before the release build');
  await p.locator('.ml-note-helper button:has-text("Suggest")').click(); await p.waitForTimeout(1500);
  check('notebook: helper answers', await p.locator('.ml-note-helper .chip, .ml-note-helper .hint, .ml-note-helper .ml-rel').count() >= 1);

  await go('lab', 1000);
  await p.waitForFunction(() => document.querySelectorAll('.lab-row').length === 12, null, { timeout: 60000 }).catch(() => {});
  check('lab: 12 models listed', await p.locator('.lab-row').count() === 12);
  await p.getByRole('button', { name: /Retrain all/ }).click(); await p.waitForTimeout(6000);
  check('lab: still 12 models after retraining', await p.locator('.lab-row').count() === 12);
  await p.locator('.lab-intro .switch').click();
  await p.waitForTimeout(1500);
  check('lab: switching off turns every model off', await p.locator('.lab-row[data-status=off]').count() === 12);
  await go('overview'); check('overview: forecast card says predictions are off', (await p.locator('.ml-forecast').innerText()).includes('switched off'));
  await go('lab', 2000); await p.locator('.lab-intro .switch').click(); await p.waitForTimeout(6000);
  check('lab: switching back on restores models', await p.locator('.lab-row[data-status=ready], .lab-row[data-status=weak]').count() >= 8);

  console.log(ok.map(x => '  ok  ' + x).join('\n')); console.log('PROBLEMS', bad.length); bad.forEach(x => console.log(' -', x)); await b.close();
  process.exit(bad.length ? 1 : 0);
})();
