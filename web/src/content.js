/** The published manual. The Docs button in the header opens it. */
export const docsAddress = 'https://twiggy-docs.amplify.app/';
export const cities = ['Bengaluru', 'Chennai', 'Delhi', 'Hyderabad', 'Mumbai', 'Pune'];
export const diets = { veg: 'Vegetarian', jain: 'Jain', eggetarian: 'Eggetarian', nonveg: 'Any diet' };
export const allergens = ['peanut', 'tree_nut', 'dairy', 'egg', 'gluten', 'shellfish', 'soy'];
export const prompts = [
  { key: 'spice', label: 'A little heat', description: 'Spicy picks under ₹350', prompt: 'Find me something spicy under ₹350.' },
  { key: 'veg', label: 'Plant-powered', description: 'Vegetarian comfort food', prompt: 'Find a hearty vegetarian meal under ₹400.' },
  { key: 'quick', label: 'On the clock', description: 'Something in 25 minutes', prompt: 'Find something that can arrive in 25 minutes.' },
];
export const stages = [
  ['PLACED', 'Order placed'], ['ACCEPTED', 'Accepted'], ['PREPARING', 'Preparing'],
  ['OUT_FOR_DELIVERY', 'Out for delivery'], ['DELIVERED', 'Delivered'],
];
