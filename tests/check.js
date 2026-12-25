import assert from 'node:assert/strict';
import { mkdir, readFile } from 'node:fs/promises';
import { links } from '../src/links.js';
import { withSite } from './browser.js';

const out = 'tests/artifacts';
await mkdir(out, { recursive:true });
const failures = [];

/** Collect issues across all viewports before failing the process. */
function check(condition, message) {
  if (!condition) failures.push(message);
}

/** Check static destinations and the visual bounds of meaningful content after fonts load. */
async function checkLayout(page, width, height) {
  const metrics = await page.evaluate(async () => {
    await document.fonts.ready;
    const bounds = el => el.getBoundingClientRect();
    const buttons = Array.from(document.querySelectorAll('.btn'));
    return {
      width:document.documentElement.scrollWidth,
      contrast:Math.min(...Array.from(document.querySelectorAll('body *')).flatMap(el => {
        if (!Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent.trim()) || !el.offsetWidth) return [];
        // Measure rendered text against its first opaque ancestor, including the button fills.
        const luminance = rgb => rgb.match(/\d+/g).slice(0,3).reduce((l,channel,i) => {
          const x = Number(channel) / 255;
          return l + [0.2126,0.7152,0.0722][i] * (x <= 0.04045 ? x/12.92 : ((x+0.055)/1.055)**2.4);
        },0);
        let panel = el;
        while (getComputedStyle(panel).backgroundColor === 'rgba(0, 0, 0, 0)') panel = panel.parentElement;
        const fg = luminance(getComputedStyle(el).color);
        const bg = luminance(getComputedStyle(panel).backgroundColor);
        return [(Math.max(fg,bg)+0.05)/(Math.min(fg,bg)+0.05)];
      })),
      buttons:buttons.map(el => [el.textContent.trim(),el.getAttribute('href')]),
      heroBottom:bounds(document.querySelector('.pitch .actions')).bottom,
      smallTargets:Array.from(document.querySelectorAll('a,button:not([hidden])'))
        .filter(el => bounds(el).height < 44 || bounds(el).width < 44).map(el => el.outerHTML),
      clipped:Array.from(document.querySelectorAll('main *,nav,.brand')).filter(el =>
        bounds(el).left < -1 || bounds(el).right > innerWidth + 1 ||
        (el.childElementCount === 0 && el.textContent.trim() && el.clientWidth && el.scrollWidth > el.clientWidth + 2)
      ).map(el => el.getAttribute('class') || el.tagName),
      overlap:bounds(document.querySelector('.brand')).right > bounds(document.querySelector('nav')).left,
      photo:document.querySelector('.dish img').naturalWidth,
    };
  });
  check(metrics.width <= width && !metrics.overlap, 'Overflow or header overlap ' + width);
  check(!metrics.smallTargets.length, 'Touch sizes ' + width + ' ' + metrics.smallTargets);
  check(!metrics.clipped.length, 'Out of bounds ' + width + ' ' + metrics.clipped);
  check(metrics.photo > 0, 'Missing photo');
  check(metrics.contrast >= 4.5, 'Text contrast below 4.5');
  if (width === 1280) console.log('Minimum contrast',metrics.contrast.toFixed(2));
  if (width === 375 || width === 1280) check(metrics.heroBottom <= height, 'CTA below fold ' + width);
  for (const [label, url] of [['Docs',links.docs],['Get started',links.app]]) {
    assert.deepEqual(metrics.buttons.filter(([name]) => name === label).map(([,href]) => href),[url,url,url]);
  }
  console.log(width, 'hero actions end at', metrics.heroBottom.toFixed(1), 'of',height);
}

await withSite(async (browser, url) => {
  const invalid = new Set();
  for (const [width,height] of [[320,640],[375,667],[768,1024],[1280,720],[1920,1080]]) {
    const page = await browser.newPage({viewport:{width,height}, reducedMotion:'reduce'});
    page.on('pageerror', error => invalid.add(error.message));
    page.on('request', req => { if (!req.url().startsWith(url)) invalid.add(req.url()); });
    page.on('response', res => { if (res.status() >= 400) invalid.add(res.url()); });
    await page.goto(url);
    assert.equal(await page.locator('footer a').first().getAttribute('href'),links.github);
    assert.equal(await page.locator('footer a').nth(1).getAttribute('href'),links.docs);
    await checkLayout(page,width,height);
    assert.equal(await page.locator('h1').count(),1);
    assert.equal(await page.locator('.shop [tabindex],.shop button,.shop a,a[target]').count(),0);
    assert.equal(await page.locator('.shop').getAttribute('data-playing'),null);
    assert.equal(await page.evaluate(() => document.getAnimations().length),0);
    assert.ok(await page.locator('.approval').isVisible());
    assert.equal(await page.locator('code').innerText(),links.mcp);
    assert.equal(await page.locator('.connect a').getAttribute('href'),links.guide);
    assert.equal(await page.locator('.flow a').getAttribute('href'),links.architecture);
    if (width === 1280) {
      const bytes = await page.evaluate(() => [...performance.getEntriesByType('navigation'),...performance.getEntriesByType('resource')]
        .filter(r => !r.name.endsWith('.woff2')).reduce((sum,r) => sum+r.decodedBodySize,0));
      console.log('First load excluding fonts, decoded bytes',bytes);
      check(bytes > 22000 && bytes < 300000,'Load budget');
    }
    await page.screenshot({path:out+'/'+width+'.png',fullPage:true});
    await page.screenshot({path:out+'/fold-'+width+'.png'});
    if (width === 375 || width === 1280) {
      const targets = page.locator('a,button');
      for (const target of await targets.all()) {
        await page.keyboard.press('Tab');
        assert.ok(await target.evaluate(el => el === document.activeElement && getComputedStyle(el).outlineStyle !== 'none'));
        if (await target.evaluate(el => el.tagName === 'BUTTON')) {
          await page.context().grantPermissions(['clipboard-read','clipboard-write']);
          await page.keyboard.press('Enter');
          await page.getByText('Address copied.').waitFor({timeout:3000});
          assert.equal(await page.evaluate(() => navigator.clipboard.readText()),links.mcp);
        }
      }
      await page.keyboard.press('Enter');
      await page.waitForURL(url+'credits.html');
      assert.ok(await page.getByText('CC BY-SA 4.0').isVisible());
      await page.screenshot({path:out+'/credits-'+width+'.png',fullPage:true});
    }
    await page.close();
  }
  const plain = await browser.newPage({javaScriptEnabled:false,viewport:{width:375,height:667}});
  await plain.goto(url);
  await checkLayout(plain,375,667);
  assert.ok(await plain.locator('.approval').isVisible());
  assert.ok(await plain.locator('.address button').isHidden());
  await plain.close();

  const motion = await browser.newPage({viewport:{width:1280,height:720}, reducedMotion:'no-preference'});
  await motion.goto(url);
  await motion.locator('[data-playing="typing"]').waitFor({timeout:3500});
  assert.ok(await motion.locator('.dish').isHidden());
  await motion.locator('[data-playing="search"]').waitFor({timeout:4000});
  await motion.evaluate(() => Promise.all(document.getAnimations().map(animation => animation.finished)));
  await motion.locator('footer').scrollIntoViewIfNeeded();
  await motion.locator('.shop').scrollIntoViewIfNeeded();
  assert.equal(await motion.locator('.approval').evaluate(el => getComputedStyle(el).opacity),'1');
  await motion.reload();
  await motion.emulateMedia({reducedMotion:'reduce'});
  await motion.locator('.shop:not([data-playing])').waitFor({timeout:3000});
  await motion.close();
  assert.deepEqual([...invalid],[]);
  assert.deepEqual(failures,[]);
  const og = await readFile('dist/og.png');
  assert.equal(og.readUInt32BE(16),1200);
  assert.equal(og.readUInt32BE(20),630);
  console.log('Built-site checks passed.');
});
