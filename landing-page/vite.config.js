import { defineConfig } from 'vite';
import { links } from './src/links.js';

/** Stamp static destinations before Vite processes either page. Reject unknown placeholders. */
function insertLinks(html) {
  if (process.env.SITE_ORIGIN) {
    const { origin, protocol } = new URL(process.env.SITE_ORIGIN);
    if (protocol !== 'https:') throw new Error('SITE_ORIGIN must use HTTPS');
    html = html.replace('content="/og.png"', 'content="' + origin + '/og.png">\n  <meta property="og:url" content="' + origin + '/"');
  }
  return html.replace(/{{(\w+)}}/g, (_, key) => {
    if (!Object.hasOwn(links, key)) throw new Error('Unknown destination ' + key);
    return links[key];
  });
}

export default defineConfig({
  plugins: [{
    name: 'twiggy-links',
    transformIndexHtml: { order: 'pre', handler: insertLinks },
  }],
  build: { rollupOptions: { input: ['index.html', 'credits.html'] } },
});
