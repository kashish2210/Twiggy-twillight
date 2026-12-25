import { chromium } from 'playwright-core';
import { preview } from 'vite';

/** Serve only dist on loopback. Close Chrome and the server even on a failed check. */
export async function withSite(run) {
  const server = await preview({ preview: { host: '127.0.0.1', port: 4391 } });
  let browser;
  try {
    browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'chrome' });
    await run(browser, server.resolvedUrls.local[0]);
  } finally {
    await browser?.close();
    await server.close();
  }
}
