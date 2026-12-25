/** Build the add_to_cart arguments that bring a dish to a quantity. Null means there is nothing to change. */
export function cartEdit(cart, id, { quantity, replaceCart = false, limits } = {}) {
  const held = cart?.lines?.find(line => line.dish_id === id)?.quantity || 0;
  if (quantity === held && !replaceCart) return null;
  return {
    dish_id: id, quantity,
    ...(replaceCart ? { replace_cart: true } : held ? { mode: 'set' } : {}),
    // Limits from the chat stay with the cart, as when Genie adds a dish. Taking something out always works.
    ...(quantity > held && limits?.diet ? { diet: limits.diet } : {}),
    ...(quantity > held && limits?.allergens?.length ? { exclude_allergens: limits.allergens } : {}),
  };
}

/** Name the dish instead of its ID in a refusal from the cart. */
export function plainRefusal(message, id, name) {
  const text = message.replaceAll(id, name).replace(/ \(R\d+\)/g, '');
  return /[.!?]$/.test(text) ? text : text + '.';
}

/** Say if the cart still holds exactly what a preview showed. Only then may the page offer to approve it. */
export function sameOrder(preview, cart) {
  if (!preview || !cart) return false;
  const facts = order => JSON.stringify([order.total, order.lines.map(line => [line.dish_id, line.quantity])]);
  return facts(preview) === facts(cart);
}

const cuisines = ['Biryani', 'South Indian', 'North Indian', 'Chinese', 'Street Food', 'Healthy', 'Desserts'];

/** Offer the likely next messages as buttons. They use the same words that a user could type.
 * @param {object} [progress] The newest tracking event. It decides if cancelling an order still makes sense.
 */
export function nextSteps(answer, cart, progress) {
  if (!answer || answer.kind === 'approval' || answer.kind === 'error') return [];
  if (answer.kind === 'placed') {
    const now = progress?.order_id === answer.order?.order_id ? progress : null;
    if (['DELIVERED', 'CANCELLED'].includes(now?.status)) return ['Order the same again'];
    return ['Where is my order?', ...(now?.can_cancel === false ? [] : ['Cancel my order'])];
  }
  if (answer.dishes?.length) return ['Show me other dishes', 'Something cheaper', 'Something faster',
    ...(answer.dishes.some(dish => dish.spice_level >= 3) ? ['Something less spicy'] : [])];
  return cart?.lines?.length ? [] : cuisines.map(name => `Show me ${name} dishes`);
}
