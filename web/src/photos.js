/** Every food on the menu has one photo in public/dishes. Credits are in public/photo-credits.html. */
export const photos = new Set([
  'aloo-paratha', 'bhel-puri', 'butter-chicken', 'chettinad-chicken', 'chicken-kathi-roll',
  'chilli-paneer', 'chocolate-brownie', 'chole-bhature', 'crab-masala', 'dabeli',
  'dal-makhani', 'egg-biryani', 'egg-fried-rice', 'fish-fry', 'fruit-custard',
  'grilled-chicken-bowl', 'gulab-jamun', 'hyderabadi-chicken-biryani', 'idli-sambar', 'jeera-rice',
  'kadai-paneer', 'kung-pao-chicken', 'lemon-rice', 'masala-dosa', 'medu-vada',
  'millet-khichdi', 'mutton-biryani', 'mysore-masala-dosa', 'paneer-biryani', 'paneer-butter-masala',
  'paneer-tikka-salad', 'pani-puri', 'pav-bhaji', 'peanut-chikki', 'prawn-curry',
  'quinoa-salad', 'rasmalai', 'rava-upma', 'rogan-josh', 'schezwan-fried-rice',
  'sprouts-chaat', 'vada-pav', 'veg-dum-biryani', 'veg-hakka-noodles', 'veg-manchurian',
  'veg-thali',
]);

/** Find the photo of a dish. A size such as "(Large)" is the same food. Null means there is no exact match. */
export function photoOf(name) {
  const food = name.replace(/\([^)]*\)/g, ' ').trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  return photos.has(food) ? `/dishes/${food}.webp` : null;
}
