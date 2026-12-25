import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { cartEdit, nextSteps, plainRefusal, sameOrder } from '../src/cart.js';
import { Reply } from '../src/markdown.js';
import { photoOf, photos } from '../src/photos.js';

const cart = { total: 410, lines: [{ dish_id: 'D1', quantity: 2 }] };

test('a tap becomes one exact cart edit that keeps the limits from the chat', () => {
  const limits = { diet: 'jain', allergens: ['peanut'] };
  assert.deepEqual(cartEdit(null, 'D1', { quantity: 1, limits }), { dish_id: 'D1', quantity: 1, diet: 'jain', exclude_allergens: ['peanut'] });
  assert.deepEqual(cartEdit(cart, 'D1', { quantity: 5 }), { dish_id: 'D1', quantity: 5, mode: 'set' });
  assert.deepEqual(cartEdit(cart, 'D1', { quantity: 0, limits }), { dish_id: 'D1', quantity: 0, mode: 'set' });
  assert.deepEqual(cartEdit(cart, 'D2', { quantity: 1, replaceCart: true }), { dish_id: 'D2', quantity: 1, replace_cart: true });
  assert.equal(cartEdit(cart, 'D1', { quantity: 2 }), null);
  assert.equal(cartEdit(cart, 'D9', { quantity: 0 }), null);
});

test('only an unchanged order can be approved', () => {
  assert.equal(sameOrder({ ...cart, deliver_to: 'Pune' }, cart), true);
  assert.equal(sameOrder(cart, { ...cart, total: 420 }), false);
  assert.equal(sameOrder(cart, { ...cart, lines: [{ dish_id: 'D1', quantity: 3 }] }), false);
  assert.equal(sameOrder(cart, null), false);
});

test('suggested replies never answer an approval', () => {
  assert.deepEqual(nextSteps({ kind: 'approval' }, cart), []);
  assert.deepEqual(nextSteps(null, cart), []);
  const placed = { kind: 'placed', order: { order_id: 'ORD-1' } };
  assert.ok(nextSteps(placed, cart).includes('Cancel my order'));
  assert.ok(nextSteps(placed, cart, { order_id: 'ORD-2', status: 'DELIVERED', can_cancel: false }).includes('Cancel my order'));
  assert.deepEqual(nextSteps(placed, cart, { order_id: 'ORD-1', status: 'OUT_FOR_DELIVERY', can_cancel: false }), ['Where is my order?']);
  assert.deepEqual(nextSteps(placed, cart, { order_id: 'ORD-1', status: 'DELIVERED', can_cancel: false }), ['Order the same again']);
  assert.ok(nextSteps({ kind: 'answer', dishes: [] }, { lines: [] }).includes('Show me Biryani dishes'));
  assert.ok(nextSteps({ kind: 'answer', dishes: [{ spice_level: 4 }] }, cart).includes('Something less spicy'));
  assert.ok(!nextSteps({ kind: 'answer', dishes: [{ spice_level: 0 }] }, cart).includes('Something less spicy'));
});

test('a refusal names the dish instead of IDs', () => {
  assert.equal(plainRefusal('D0001 is not allowed for this user (allergen: peanut)', 'D0001', 'Vada Pav'),
    'Vada Pav is not allowed for this user (allergen: peanut).');
  assert.equal(plainRefusal('Cafe 1 (R001) is closed', 'D1', 'X'), 'Cafe 1 is closed.');
});

test('a card replaces its row in the reply, and every other word stays', () => {
  const text = 'Two ideas:\n\n1. **Vada Pav** — ₹138\n2. **Dabeli** — ₹90\n\nVada Pav is quicker.';
  const page = renderToStaticMarkup(createElement(Reply, { text, dishes: [{ name: 'Vada Pav' }] }));
  assert.doesNotMatch(page, /138/);
  assert.match(page, /Two ideas:.*Dabeli.*Vada Pav is quicker/);
});

test('every photo has a file and a credit, and a size uses the photo of its food', () => {
  assert.equal(photoOf('Vada Pav (Large)'), '/dishes/vada-pav.webp');
  assert.equal(photoOf('Vada Pav Pizza'), null);
  const files = readdirSync(new URL('../public/dishes/', import.meta.url)).sort();
  assert.deepEqual(files, [...photos].map(food => food + '.webp').sort());
  const credits = readFileSync(new URL('../public/photo-credits.html', import.meta.url), 'utf8');
  for (const food of photos) assert.ok(credits.includes(`id="${food}"`), food);
});
