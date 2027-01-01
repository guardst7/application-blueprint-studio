/** Sample a quadratic over its visible domain and report the exact endpoint. */
export const curve = {
  label: 'Curve plot',
  defaults: { gain: 2, direction: 'rise', mirror: false },
  fields: [
    { id: 'gain', label: 'Gain', type: 'range', min: 1, max: 5, step: 1 },
    { id: 'direction', label: 'Direction', type: 'select', choices: { rise: 'Up', fall: 'Down' } },
    { id: 'mirror', label: 'Mirror around center', type: 'checkbox' },
  ],
  calculate({ gain, direction, mirror }) {
    const factor = direction === 'rise' ? gain : -gain;
    const value = x => factor * (mirror ? -1 : 1) * x * x;
    const points = Array.from({ length: 41 }, (_, i) => {
      const x = i / 20 - 1;
      return (20 + i * 8) + ',' + (90 - 14 * value(x)).toFixed(2);
    });
    return { value: value(1) + ' at x = 1', explanation: 'The gain sets the curve height. Direction and mirroring change its sign.',
      marks: [['polyline', { points: points.join(' '), class: 'trace' }]] };
  },
};
