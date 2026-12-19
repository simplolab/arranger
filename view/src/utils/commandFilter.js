/** The command filter is a literal substring of the line the row shows. */
export function commandMatches(line, query) {
  const needle = String(query || "").trim().toLowerCase();
  if (!needle) return true;
  return String(line || "").toLowerCase().includes(needle);
}
