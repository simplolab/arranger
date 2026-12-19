/**
 * Stand figures per initiator, keyed by the same name the activity quality
 * list uses: the API merges both through `channel_initiator(short_initiator())`.
 */
export function standsByInitiator(rows) {
  const byName = new Map();
  for (const row of rows || []) {
    const name = String(row?.initiator || "").trim();
    byName.set(name, { stands: row.stands ?? 0, last_at: row.last_at || null });
  }
  return byName;
}

/**
 * One Who row: the activity counts of a person plus the stand columns.
 * `stands` is null when the stand report is not there, and for a name it does
 * not list: a dash, not a zero.
 */
export function whoRow(row, standsByName) {
  const stand = standsByName?.get(String(row?.initiator || "").trim());
  return {
    initiator: row.initiator,
    operations: row.operations,
    failed: row.failed,
    stands: stand ? stand.stands : null,
    last_at: stand ? stand.last_at : null,
  };
}
