/** Represent integer dimensions as proportional cells using one fixed scale. */
export const grid = {
  label: 'Area grid',
  defaults: { columns: 5, rows: 3, cells: true },
  fields: [
    { id: 'columns', label: 'Columns', type: 'range', min: 1, max: 9, step: 1 },
    { id: 'rows', label: 'Rows', type: 'range', min: 1, max: 5, step: 1 },
    { id: 'cells', label: 'Draw individual cells', type: 'checkbox' },
  ],
  calculate({ columns, rows, cells }) {
    const size = 28;
    const x = (360 - columns * size) / 2;
    const y = (180 - rows * size) / 2;
    const rectangle = (x, y, width, height) => ['rect', { x, y, width, height, class: 'area' }];
    const area = columns * rows;
    const marks = cells ? Array.from({ length: area }, (_, index) =>
      rectangle(x + (index % columns) * size, y + Math.floor(index / columns) * size, size, size))
      : [rectangle(x, y, columns * size, rows * size)];
    return { value: area + ' square units', explanation: columns + ' columns × ' + rows + ' rows. Each cell represents one square unit.', marks };
  },
};
