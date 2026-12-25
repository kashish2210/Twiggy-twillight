import { createElement as h } from 'react';
import { marked } from 'marked';

const inline = { strong: 'strong', em: 'em', del: 'del', codespan: 'code' };

/** Turn parsed pieces into elements. A model writes this text, so links, images and HTML stay plain words. */
function draw(tokens = []) {
  return tokens.map((token, key) => {
    const inside = token.tokens ? draw(token.tokens) : token.text;
    if (inline[token.type]) return h(inline[token.type], { key }, inside);
    switch (token.type) {
      case 'space': case 'def': return null;
      case 'br': case 'hr': return h(token.type, { key });
      case 'paragraph': return h('p', { key }, inside);
      case 'heading': return h('p', { key, className: 'reply-title' }, inside);
      case 'blockquote': return h('blockquote', { key }, inside);
      case 'code': return h('pre', { key }, token.text);
      case 'list': return h(token.ordered ? 'ol' : 'ul', { key, ...(token.ordered ? { start: token.start || 1 } : {}) },
        token.items.map((item, index) => h('li', { key: index }, draw(item.tokens))));
      case 'table': return h('div', { key, className: 'reply-table' }, h('table', null,
        h('thead', null, h('tr', null, token.header.map((cell, index) => h('th', { key: index }, draw(cell.tokens))))),
        h('tbody', null, token.rows.map((row, index) => h('tr', { key: index },
          row.map((cell, column) => h('td', { key: column }, draw(cell.tokens))))))));
      case 'html': case 'image': return token.type === 'image' ? token.text : token.raw;
      default: return inside;
    }
  });
}

/** Leave out the list rows whose dish already has a card with the same facts. Other words stay. */
export function withoutCards(tokens, dishes = []) {
  const names = dishes.map(dish => dish.name.toLowerCase());
  if (!names.length) return tokens;
  return tokens.map(token => token.type !== 'list' ? token : { ...token, items: token.items.filter(item => {
    const row = item.text.replaceAll('*', '').toLowerCase();
    return row.length > 260 || !names.some(name => row.includes(name));
  }) }).filter(token => token.type !== 'list' || token.items.length);
}

/** Hide a bold mark whose other half has not arrived yet, so a streamed reply does not flicker. */
export function closeBold(text) {
  const ready = text.replace(/\*+$/, '');
  const line = ready.slice(ready.lastIndexOf('\n') + 1);
  return line.split('**').length % 2 ? ready : ready.trimEnd() + '**';
}

/** Show one of Genie's replies with its bold words, lists and tables. */
export function Reply({ text, live = false, dishes }) {
  const tokens = marked.lexer(live ? closeBold(text) : text, { gfm: true, breaks: true });
  return h('div', { className: 'reply' }, draw(withoutCards(tokens, dishes)));
}
