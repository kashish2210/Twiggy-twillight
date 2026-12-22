import assert from 'node:assert/strict';
import test from 'node:test';
import { events, parseFrame } from '../src/api.js';
import { defaults, percentSizes, readPreferences } from '../src/preferences.js';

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
    ...defaults, sizes:[0,70,30], stackedNav:[22,78], layout:'stacked', appearance:'dark', showSteps:false,
  });
  assert.deepEqual(percentSizes([0,750,250]), [0,75,25]);
});
