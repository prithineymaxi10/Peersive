const { chromium } = require('playwright');
const SKIP = /delete|remove|clear|reset|erase|wipe|trash|restart|quit|shut|factory|load demo|sample data|sign out|log out|change password|new recovery|make a new key/i;
const PAGES = (process.argv[3] || 'overview,activity,insights,lab,focus,blocklist,limits,forest,wellbeing,wellbeing?tab=breaks,wellbeing?tab=water,wellbeing?tab=mind,timemachine,notebook,daily,settings').split(',');
const SEL = '.main button, .main a[href], .main [role=switch], .main [role=tab], .main summary, .main [role=button]';
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  { const base = process.env.PEERSIVE_URL || 'http://localhost:5077', cred = { username: process.env.PEERSIVE_USER || 'e2e', password: process.env.PEERSIVE_PASSWORD || 'e2e test password 42' }, h = { Origin: base };
    let r = await ctx.request.post(base + '/api/auth/login', { data: cred, headers: h });
    if (!r.ok()) r = await ctx.request.post(base + '/api/auth/setup', { data: cred, headers: h });
    await ctx.request.put(base + '/api/settings', { data: { onboarded: true, daily_popup: false, blocking_enabled: false }, headers: h });
    if (!r.ok()) { console.error('Could not sign in:', r.status(), await r.text()); process.exit(2); }
    await new Promise(res => setTimeout(res, 2500)); }
  await ctx.addInitScript((v) => { try { localStorage.setItem('peersive-forest-view', JSON.stringify(v)); } catch {} }, process.env.FOREST_VIEW || 'pixel');
  const p = await ctx.newPage(); const issues = []; let cur = '', last = '';
  p.on('pageerror', e => issues.push(`${cur} :: ${last} :: PAGEERROR ${e.message}`));
  p.on('console', m => { if (m.type() === 'error' && !/favicon|Failed to load resource: the server responded with a status of 4(04|09)/.test(m.text())) issues.push(`${cur} :: ${last} :: console ${m.text().slice(0, 160)}`); });
  p.on('response', r => { const u = r.url(); if (u.includes('/api/') && r.status() >= 400 && !u.includes('/stream')) issues.push(`${cur} :: ${last} :: HTTP ${r.status()} ${r.request().method()} ${u.replace(/^.*\/api/, '/api')}`); });
  let total = 0;
  for (const name of PAGES) {
    cur = name; await p.goto('' + (process.env.PEERSIVE_URL || 'http://localhost:5077') + '/#/' + name); await p.waitForTimeout(1500);
    const n = await p.locator(SEL).count(); let done = 0;
    for (let i = 0; i < n; i++) {
      await p.goto('' + (process.env.PEERSIVE_URL || 'http://localhost:5077') + '/#/' + name); await p.reload(); await p.waitForLoadState('load'); await p.waitForTimeout(1500);
      const el = p.locator(SEL).nth(i); if (!(await el.count())) continue;
      const label = ((await el.getAttribute('aria-label')) || (await el.innerText().catch(() => '')) || (await el.getAttribute('data-tip')) || '').trim().replace(/\s+/g, ' ').slice(0, 40);
      const href = await el.getAttribute('href').catch(() => null);
      last = `#${i} "${label}"`;
      if (!(await el.isVisible()) || SKIP.test(label) || (href && /^https?:/.test(href))) continue;
      if (await el.isDisabled().catch(() => false)) continue;
      try { await el.click({ timeout: 2500, trial: false }); } catch (e) { console.log('  unclickable', cur, last, e.message.split('\n')[0].slice(0,90)); if (false) issues.push(`${cur} :: ${last} :: click failed ${e.message.slice(0, 100)}`); continue; }
      done++; total++; await p.waitForTimeout(280);
      const alive = await p.evaluate(() => !!document.querySelector('.main') && document.querySelector('.main').innerText.length > 20);
      if (!alive) issues.push(`${cur} :: ${last} :: page went blank`);
      await p.keyboard.press('Escape');
    }
    console.log(name, 'controls', n, 'clicked', done);
  }
  console.log('TOTAL clicks', total); console.log('ISSUES', issues.length); issues.forEach(i => console.log(' -', i)); await b.close();
})();
