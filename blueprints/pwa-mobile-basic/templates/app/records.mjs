/** Normalize a record list from storage or an untrusted backup before replacing data. */
const LIMIT = 300;

export function validateBackup(backup) {
  if (backup?.format !== 'abs-mobile-records' || backup.version !== 1 ||
      !Array.isArray(backup.records) || backup.records.length > LIMIT) {
    throw new Error('Choose a version 1 records backup with at most 300 records.');
  }
  const ids = new Set();
  return backup.records.map(record => {
    const { id, title, notes, done, updated } = record ?? {};
    if (typeof id !== 'string' || !/^[a-z0-9-]{1,64}$/.test(id) || ids.has(id) ||
        typeof title !== 'string' || !title.trim() || title.length > 100 ||
        typeof notes !== 'string' || notes.length > 1000 || typeof done !== 'boolean' ||
        !Number.isSafeInteger(updated) || updated < 0) {
      throw new Error('The backup contains an invalid or duplicate record.');
    }
    ids.add(id);
    return { id, title: title.trim(), notes, done, updated };
  });
}

export const backupFor = records => ({ format: 'abs-mobile-records', version: 1, records });

/** Return matching records in most-recently-edited order without mutating the input. */
export function findRecords(records, search = '', status = 'all') {
  const query = search.trim().toLocaleLowerCase();
  return records.filter(({ title, notes, done }) =>
    (status === 'all' || done === (status === 'done')) &&
    (title.toLocaleLowerCase().includes(query) || notes.toLocaleLowerCase().includes(query)))
    .sort((a, b) => b.updated - a.updated || a.id.localeCompare(b.id));
}
