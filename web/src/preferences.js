export const defaults = {
  layout: 'balanced', sizes: [18, 56, 26], stacked: [69, 31], stackedNav: [18, 82],
  density: 'comfortable', showSteps: true, pixelAccent: 'apricot', pixelMotion: true, model: '',
};

export const pixelAccents = { apricot: '#ffad65', lime: '#c3ee80', lilac: '#c8adff', aqua: '#7ce4db' };

/** Restore layout, accent and AI model preferences only. A paused animation starts again with the page. Legacy themes and unknown keys are dropped on the next save. */
export function readPreferences(storage) {
  try {
    const saved = JSON.parse(storage.getItem('twiggy.ui.v1') || '{}');
    const result = { ...defaults };
    for (const [key, options] of Object.entries({
      layout: ['balanced', 'focus', 'stacked'],
      density: ['comfortable', 'compact'],
      pixelAccent: Object.keys(pixelAccents),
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
    if (typeof saved.model === 'string') result.model = saved.model;
    return result;
  } catch {
    return { ...defaults };
  }
}

/** Use the saved model only while the server still offers it. Otherwise use the server's default. */
export function currentModel(models, saved) {
  return (models.find(model => model.id === saved) || models[0])?.id;
}

/** Turn the offered models into menu entries. One whose limit is reached says so and cannot be chosen. */
export function modelOptions(models) {
  return models.map(({ id, name, available }) => available === false
    ? { value: id, label: `${name} · currently not available`, disabled: true } : { value: id, label: name });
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
