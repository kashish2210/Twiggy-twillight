import assert from 'node:assert/strict';
import test from 'node:test';
import { events } from '../src/api.js';
import { orderScene, recordStatus } from '../src/tracking.js';

/** Match the public tracking fields for a simulated order. Omit customer and payment details. */
function status(status, order_id = 'ORD-A') {
  return { type:'status', status, order_id, final:['CANCELLED','DELIVERED'].includes(status) };
}

test('a stream replay drives the artwork from ticket to doorstep without a browser clock', async () => {
  const sequence = ['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED'];
  const response = new Response(sequence.map((step,index) =>
    'id: ORD-A:' + index + '\nevent: status\ndata: ' + JSON.stringify(status(step)) + '\n\n').join(''));
  let history = [];
  const seen = [];
  for await (const { data } of events(response)) {
    history = recordStatus(history, data, 'ORD-A');
    const scene = orderScene({ events:history, state:data.final ? 'complete' : 'live' }, true);
    seen.push([scene.label, scene.moving]);
  }
  assert.deepEqual(seen, [['Order placed',true], ['Accepted',true], ['Preparing',true],
    ['Out for delivery',true], ['Delivered',false]]);
  assert.equal(recordStatus(history, status('CANCELLED')), history);
});

test('inactive and foreign streams have no illustration, and a repeated or late event cannot rewind it', () => {
  const history = [status('PREPARING')];
  assert.equal(orderScene({events:[]}, true), null);
  assert.equal(orderScene({events:history}, true, 'ORD-B'), null);
  assert.equal(recordStatus(history, status('PREPARING')), history);
  assert.equal(recordStatus(history, status('ACCEPTED')), history);
  assert.equal(recordStatus(history, status('OUT_FOR_DELIVERY','ORD-B')), history);
  assert.equal(recordStatus(history, status('UNKNOWN')), history);
  assert.deepEqual(recordStatus([], status('PLACED','ORD-B'), 'ORD-A'), []);
});

test('motion preferences and disconnection pause the rider without reporting delivery', () => {
  const events = [status('OUT_FOR_DELIVERY')];
  for (const state of ['live','reconnecting','error']) {
    const scene = orderScene({events,state}, true);
    assert.equal(scene.status, 'OUT_FOR_DELIVERY');
    assert.equal(scene.moving, state === 'live');
    assert.equal(orderScene({events,state}, false).moving, false);
  }
  assert.equal(orderScene({events,state:'live'}, false).connection, 'Live');
});

test('cancellation is terminal and stops all movement, even if a later stage is replayed', () => {
  const events = recordStatus([status('PLACED'),status('ACCEPTED')], status('CANCELLED'));
  const scene = orderScene({events, state:'complete'}, true);
  assert.equal(scene.label, 'Cancelled');
  assert.equal(scene.moving, false);
  assert.equal(recordStatus(events, status('PREPARING')), events);
  assert.equal(recordStatus(events, status('DELIVERED')), events);
});
