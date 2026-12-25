# Twiggy Genie landing page

Static HTML, CSS and a small browser module built by Vite. The demo shows a fictional Chilli Paneer order. It never contacts the ordering service. All fonts, the photo and the pixel art are served locally.

## Run locally

Use Node 22.12 or later and npm. From this folder run

```sh
npm ci
npm run build
npm run preview
```

Open the local address printed by Vite. For editing, use `npm run dev`. Both modes fill in the address placeholders in the HTML. Serve the built `dist/` folder at the site root.

## Change a link

Edit [src/links.js](src/links.js) and rebuild. Keep the app origin without a trailing slash. The tool address, connection guide, source and architecture links derive from the three base addresses. The output contains real anchors even when visitors disable scripts.

## Check the site

Run `npm test` after a build with Google Chrome installed. Set `BROWSER_CHANNEL=msedge` to select Edge instead. Playwright Core is a development dependency. The tests run against a loopback preview of `dist/` and write screenshots under `tests/artifacts/`. They exercise the clipboard, keyboard focus, page bounds, reduced motion, disabled scripting, asset requests, size and links. They never visit the order service.

For a manual check, tab through the links to **Copy**, press Enter and check the copied address. With clipboard access blocked, the address should be selected instead. With scripts disabled the full example and selectable address should remain, with the copy button hidden.

## Prepare the Amplify build

Create a separate app named `twiggy-landing` from `kashish2210/Twiggy-twillight`. Choose the **landing-page** branch and leave the root directory at its default. This branch contains the static site at the top level. Leave database and authentication disabled.

The `main` branch builds the manual at its root. Changes in `main/landing-page` must be published to this branch before Amplify will pick them up.

[amplify.jsonc](amplify.jsonc) uses `npm ci` and `npm run build` with output in `dist`. No account or secret is needed to build. When the landing domain is known, set the build variable `SITE_ORIGIN` to its HTTPS origin to generate absolute `og:url` and `og:image` tags. With no origin, the image path is `/og.png`.

The 1200 × 630 share image is committed. To refresh it after changing the art or headline, run `npm run build`, `npm run og` and `npm run build` again.

## Sources

The apple, the Chilli Paneer photo and the visual reference came from Twiggy at revision `da82a72`. The example uses fictional dish `D2279`. See [photo credits](credits.html), the license comment in [logo.svg](public/logo.svg), and the [Geist Mono](public/geist-license.txt) and [Pixelify Sans](public/pixelify-license.txt) font licenses.

See the [documentation and AI-use log](docs/history.rst).
