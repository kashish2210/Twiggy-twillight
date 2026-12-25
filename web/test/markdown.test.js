import assert from 'node:assert/strict';
import test from 'node:test';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { closeBold, Reply } from '../src/markdown.js';

const show = (text, live) => renderToStaticMarkup(createElement(Reply, { text, live }));

test('a reply shows bold names, lists and line breaks instead of their marks', () => {
  assert.equal(show('Here are two:\n\n1. **Mysore Masala Dosa (Regular)** — ₹272\n2. **Vada Pav** — ₹138\n\nAdd one?'),
    '<div class="reply"><p>Here are two:</p><ol start="1"><li><strong>Mysore Masala Dosa (Regular)</strong> — ₹272</li>' +
    '<li><strong>Vada Pav</strong> — ₹138</li></ol><p>Add one?</p></div>');
  assert.equal(show('- **A** & *b* `c`'), '<div class="reply"><ul><li><strong>A</strong> &amp; <em>b</em> <code>c</code></li></ul></div>');
  assert.equal(show('Your cart has:\n2 × Dosa'), '<div class="reply"><p>Your cart has:<br/>2 × Dosa</p></div>');
  assert.match(show('| Dish | Price |\n|---|---|\n| Dosa | ₹272 |'), /<th>Dish<\/th>.*<td>₹272<\/td>/);
  assert.match(show('## Menu'), /^<div class="reply"><p class="reply-title">Menu<\/p><\/div>$/);
});

test('links, pictures and HTML from a model never become active', () => {
  const page = show('[pay here](https://evil.example) ![x](https://evil.example/a.png) <img src=x onerror=alert(1)>\n\n' +
    '<script>alert(1)</script>\n\nhttps://evil.example [z](javascript:alert(1))');
  assert.doesNotMatch(page, /<(a|img|script|iframe)\b/);
  assert.match(page, /pay here/);
});

test('a streamed reply hides a bold mark until its other half arrives', () => {
  const reply = '1. **Vada Pav** — ₹138\n2. **Dosa**';
  for (let end = 0; end <= reply.length; end++) assert.doesNotMatch(show(reply.slice(0, end), true), /\*/, reply.slice(0, end));
  assert.equal(closeBold('plain'), 'plain');
});
