import { FireOutlined, CoffeeOutlined, ThunderboltOutlined } from '@ant-design/icons';

export const cities = ['Bengaluru', 'Chennai', 'Delhi', 'Hyderabad', 'Mumbai', 'Pune'];
export const diets = { veg: 'Vegetarian', jain: 'Jain', eggetarian: 'Eggetarian', nonveg: 'Any diet' };
export const allergens = ['peanut', 'tree_nut', 'dairy', 'egg', 'gluten', 'shellfish', 'soy'];
export const prompts = [
  { key: 'spice', icon: FireOutlined, label: 'A little heat', description: 'Spicy picks under ₹350', prompt: 'Find me something spicy under ₹350.' },
  { key: 'veg', icon: CoffeeOutlined, label: 'Plant-powered', description: 'Vegetarian comfort food', prompt: 'Find a hearty vegetarian meal under ₹400.' },
  { key: 'quick', icon: ThunderboltOutlined, label: 'On the clock', description: 'Something in 25 minutes', prompt: 'Find something that can arrive in 25 minutes.' },
];
export const stages = [
  ['PLACED', 'Order placed'], ['ACCEPTED', 'Accepted'], ['PREPARING', 'Preparing'],
  ['OUT_FOR_DELIVERY', 'Out for delivery'], ['DELIVERED', 'Delivered'],
];
