import { stages } from './content.js';

const labels = new Map([...stages, ['CANCELLED', 'Cancelled']]);

/** Append a status to this order's history. Replayed, foreign and post-terminal events cannot move the scene. */
export function recordStatus(events, event, orderId) {
  const last = events.at(-1);
  if (!event.order_id || (orderId && event.order_id !== orderId) || !labels.has(event.status)) return events;
  if (last && (last.order_id !== event.order_id || last.final ||
      last.status === 'CANCELLED' || last.status === 'DELIVERED')) return events;
  if (last && event.status !== 'CANCELLED') {
    const index = status => stages.findIndex(([id]) => id === status);
    if (index(event.status) <= index(last.status)) return events;
  }
  return [...events, event];
}

/** Read the latest confirmed stage. A pause, disconnect or final event freezes motion without advancing time. */
export function orderScene(tracking, motion, expectedId) {
  const last = tracking.events.at(-1);
  if (!last || !labels.has(last.status) || (expectedId && expectedId !== last.order_id)) return null;
  const final = last.final || last.status === 'DELIVERED' || last.status === 'CANCELLED';
  const live = tracking.state === 'live' && !final;
  return {
    status: last.status, label: labels.get(last.status),
    moving: Boolean(motion && live),
    connection: final ? 'Complete' : live ? 'Live' : tracking.state === 'reconnecting' ? 'Reconnecting' : 'Paused',
  };
}
