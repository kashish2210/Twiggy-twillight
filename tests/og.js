import { withSite } from './browser.js';

// Render a share card from the site's own fonts and pixel artwork, without external resources.
await withSite(async (browser, url) => {
  const page = await browser.newPage({ viewport:{width:1200,height:630}, reducedMotion:'reduce' });
  await page.goto(url);
  await page.evaluate(() => {
    const brand = document.querySelector('.brand');
    const title = document.querySelector('h1');
    const shop = document.querySelector('.shop');
    const bowl = document.querySelector('.shop-head img');
    document.querySelector('.window').replaceChildren(bowl);
    document.body.replaceChildren(document.querySelector('.symbols'), brand, title, shop, document.querySelector('.checks'));
  });
  await page.addStyleTag({ content:`
    .brand { position:absolute; top:60px; left:60px; font-size:46px }
    h1 { position:absolute; left:66px; top:175px; font-size:89px }
    .shop { position:absolute; width:390px; right:62px; top:116px }
    .window { padding:45px 28px 35px; text-align:center }
    .window img { width:290px; height:250px }
    .checks { position:absolute; top:587px; width:100% }
  ` });
  await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all(Array.from(document.images, img => img.decode()));
  });
  await page.screenshot({path:'public/og.png'});
});
