import { curve } from './curve.mjs';
import { grid } from './grid.mjs';

export const tools = new Map([['curve', curve], ['grid', grid]]);
export const historyLimit = 40;

export function newSession() {
  return { active: 'curve', inputs: Object.fromEntries([...tools].map(([id, tool]) => [id, { ...tool.defaults }])), history: [] };
}

/** Validate imported values against the same field descriptors that drive the controls. */
function validateInputs(id, inputs) {
  const tool = tools.get(id);
  if (!tool || !inputs || typeof inputs !== 'object') throw new Error('This session contains an unknown tool.');
  return Object.fromEntries(tool.fields.map(({ id, label, type, min, max, choices }) => {
    const value = inputs[id];
    const valid = type === 'range' ? Number.isInteger(value) && value >= min && value <= max
      : type === 'checkbox' ? typeof value === 'boolean' : typeof value === 'string' && Object.hasOwn(choices, value);
    if (!valid) throw new Error('The session contains an invalid value for ' + label + '.');
    return [id, value];
  }));
}

export const backupFor = session => ({ format: 'abs-mobile-tools', version: 1, ...session });

/** Validate complete session before replacing current tool state or history. */
export function validateBackup(backup) {
  if (backup?.format !== 'abs-mobile-tools' || backup.version !== 1 || !tools.has(backup.active) ||
      !Array.isArray(backup.history) || backup.history.length > historyLimit) {
    throw new Error('Choose a version 1 tool session with at most 40 snapshots.');
  }
  return {
    active: backup.active,
    inputs: Object.fromEntries([...tools.keys()].map(id => [id, validateInputs(id, backup.inputs?.[id])])),
    history: backup.history.map(item => {
      if (!Number.isSafeInteger(item?.time) || item.time < 0 || item.time > 8.64e15) {
        throw new Error('The session contains an invalid snapshot time.');
      }
      return { tool: item.tool, time: item.time, inputs: validateInputs(item.tool, item.inputs) };
    }),
  };
}
