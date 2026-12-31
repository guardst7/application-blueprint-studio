/** Open one validated JSON collection. Memory keeps the feature usable after a storage error. */
export function openValue(prefix, key, initial, valid, report, access = () => localStorage) {
  const path = prefix + key;
  let value = initial;
  function persist(next) {
    value = next;
    try {
      access().setItem(path, JSON.stringify(next));
      return true;
    } catch {
      report('Browser storage is unavailable. Changes may be lost when this page closes.');
      return false;
    }
  }

  try {
    const raw = access().getItem(path);
    if (raw === null) {
      persist(initial);
    } else {
      let saved;
      try {
        saved = JSON.parse(raw);
      } catch {
        // Invalid data uses the same recovery path as an unsupported shape.
      }
      if (valid(saved)) value = saved;
      else report('Saved data could not be read. Defaults are in use until you save changes.');
    }
  } catch {
    report('Browser storage is unavailable. Changes may be lost when this page closes.');
  }

  return {
    read: () => value,
    write(next) {
      if (!valid(next)) throw new TypeError(`Invalid value for ${key}`);
      return persist(next);
    },
    remove() {
      value = initial;
      try {
        access().removeItem(path);
        return true;
      } catch {
        report('Browser storage is unavailable. The saved data could not be removed.');
        return false;
      }
    },
  };
}
