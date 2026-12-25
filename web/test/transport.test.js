import assert from 'node:assert/strict';
import test from 'node:test';
import { amazonAddress, readAnswer, urlSafe } from '../src/amazon.js';
import { events, parseFrame } from '../src/api.js';
import { currentModel, defaults, modelOptions, percentSizes, readPreferences } from '../src/preferences.js';

test('SSE parsing preserves event IDs, ignores heartbeats and joins data lines', () => {
  assert.equal(parseFrame(': still following'), null);
  assert.deepEqual(parseFrame('id: ORD-A:2\r\nevent: status\r\ndata: {"status":\r\ndata: "PREPARING"}'),
    { id:'ORD-A:2', event:'status', data:{status:'PREPARING'} });
});

test('SSE reading survives Unicode and CRLF split across chunks', async () => {
  const bytes = new TextEncoder().encode(': quiet\r\n\r\nid: 1\r\ndata: {"text":"₹343"}\r\n\r\ndata: {"type":"done"}\n\n');
  const response = new Response(new ReadableStream({
    start(controller) {
      for (const byte of bytes) controller.enqueue(Uint8Array.of(byte));
      controller.close();
    },
  }));
  const list = [];
  for await (const frame of events(response)) list.push(frame);
  assert.deepEqual(list.map(value => value.data), [{text:'₹343'}, {type:'done'}]);
  assert.equal(list[0].id, '1');
});

test('workspace preferences restore deliberate collapses and discard malformed layout state', () => {
  const storage = { getItem: () => JSON.stringify({
    sizes: [0, 70, 30], stacked: [60,30], stackedNav: [22,78], layout:'stacked',
    appearance:'dark', accent:'unknown', showSteps:false, token:'never restored',
  }) };
  assert.deepEqual(readPreferences(storage), {
    ...defaults, sizes:[0,70,30], stackedNav:[22,78], layout:'stacked', showSteps:false,
  });
  assert.deepEqual(percentSizes([0,750,250]), [0,75,25]);
});

test('pixel accent and panel layout persist, and a paused animation starts again with the page', () => {
  const prefs = { pixelAccent:'aqua', pixelMotion:false, layout:'focus', sizes:[18,82,0] };
  const restored = readPreferences({getItem: key => key === 'twiggy.ui.v1' && JSON.stringify(prefs)});
  assert.deepEqual(restored, { ...defaults, ...prefs, pixelMotion:true });
});

test('new and returning users get the pixel palette regardless of old theme switches', () => {
  const load = saved => readPreferences({getItem: () => JSON.stringify(saved)});
  assert.equal(load({}).pixelAccent, 'apricot');
  for (const appearance of ['light','dark','system']) {
    const prefs = load({ appearance, pixel:false, accent:'plum', density:'compact', showSteps:false });
    assert.deepEqual(prefs, { ...defaults, density:'compact', showSteps:false });
    assert.equal('appearance' in prefs || 'pixel' in prefs || 'accent' in prefs, false);
  }
});

test('invalid colors and blocked storage fall back to the default pixel settings', () => {
  const load = saved => readPreferences({getItem: () => JSON.stringify(saved)});
  assert.deepEqual(load({pixel:'false', pixelAccent:'url(example)', pixelMotion:1}), defaults);
  assert.deepEqual(readPreferences({getItem: () => { throw Error('Storage blocked'); }}), defaults);
});

test('a model at its limit says so and cannot be chosen', () => {
  assert.deepEqual(modelOptions([{ id: 'a', name: 'A', available: true }, { id: 'b', name: 'B', available: false }]), [
    { value: 'a', label: 'A' }, { value: 'b', label: 'B · currently not available', disabled: true }]);
});

test('a saved AI model is used only while the server offers it', () => {
  const models = [{ id:'one', name:'One' }, { id:'two', name:'Two' }];
  assert.equal(currentModel(models, 'two'), 'two');
  assert.equal(currentModel(models, 'removed'), 'one');
  assert.equal(currentModel(models, ''), 'one');
  assert.equal(currentModel([], 'two'), undefined);
  assert.equal(readPreferences({ getItem: () => '{"model":"two"}' }).model, 'two');
  assert.equal(readPreferences({ getItem: () => '{"model":5}' }).model, '');
});

test('an Amazon sign-in asks only for an ID and accepts only the answer this tab asked for', () => {
  assert.equal(urlSafe(Uint8Array.of(251, 255, 254)), '-__-');
  const url = new URL(amazonAddress('public', 's', 'c', 'https://example.com/'));
  assert.equal(url.origin + url.pathname, 'https://www.amazon.com/ap/oa');
  assert.deepEqual(Object.fromEntries(url.searchParams), { client_id:'public', scope:'profile:user_id', response_type:'code',
    redirect_uri:'https://example.com/', state:'s', code_challenge:'c', code_challenge_method:'S256' });
  const stored = JSON.stringify({ state:'s', verifier:'v', profile:{ diet:'veg' } });
  assert.deepEqual(readAnswer('?code=c&state=s', stored, 'https://example.com/'),
    { body:{ code:'c', verifier:'v', return_address:'https://example.com/', profile:{ diet:'veg' } } });
  for (const [search, kept] of [['?code=c&state=other', stored], ['?code=c&state=s', null], ['?code=c&state=s', '{'],
    ['?code=c&state=', '{"state":""}'], ['?error=access_denied&state=s', stored]]) {
    const answer = readAnswer(search, kept, 'https://example.com/');
    assert.ok(answer.problem && !answer.body, search);
  }
  for (const search of ['', '?code=c', '?state=s']) assert.equal(readAnswer(search, stored, 'https://example.com/'), null);
});
