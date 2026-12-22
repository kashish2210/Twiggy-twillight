export const defaults = {
  layout: 'balanced', sizes: [18, 56, 26], stacked: [69, 31], stackedNav: [18, 82],
  accent: 'herb', appearance: 'light', density: 'comfortable', showSteps: true,
};

export const accents = { herb: '#226448', plum: '#805182', chili: '#a54630', indigo: '#4e5d97' };

/** Restore only recognized workspace preferences. Authentication is never in this store. */
export function readPreferences(storage) {
  try {
    const saved = JSON.parse(storage.getItem('twiggy.ui.v1') || '{}');
    const result = { ...defaults };
    for (const [key, options] of Object.entries({
      layout: ['balanced', 'focus', 'stacked'],
      appearance: ['light', 'dark', 'system'],
      density: ['comfortable', 'compact'],
      accent: Object.keys(accents),
    })) {
      if (options.includes(saved[key])) result[key] = saved[key];
    }
    for (const key of ['sizes', 'stacked', 'stackedNav']) {
      if (Array.isArray(saved[key]) && saved[key].length === defaults[key].length &&
          saved[key].every(v => Number.isFinite(v) && v >= 0) && Math.abs(saved[key].reduce((a,b) => a+b,0) - 100) < 1) {
        result[key] = saved[key];
      }
    }
    if (typeof saved.showSteps === 'boolean') result.showSteps = saved.showSteps;
    return result;
  } catch {
    return { ...defaults };
  }
}

/** Store panel ratios in percentages so the layout can reopen on a different display. */
export function percentSizes(sizes) {
  const total = sizes.reduce((a, b) => a + b, 0);
  return total ? sizes.map(value => value * 100 / total) : sizes;
}

/** Format the API's whole-rupee money amounts in Indian notation. */
export const rupees = value => new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 0,
}).format(value);
