/**
 * Runs `worker` over `items` with at most `limit` in flight at once, and
 * resolves when every item is done. The worker owns its errors: this does not
 * stop on one, so a request that fails keeps its own failure on the store.
 *
 * Why it exists: opening a page asked for one snapshot per stand, a hundred
 * requests in the same instant, and every other request of the page queued
 * behind them on the server.
 */
export async function runLimited(items, limit, worker) {
  const list = Array.isArray(items) ? items : [];
  const width = Math.max(1, Math.min(Number(limit) || 1, list.length));
  let next = 0;
  async function lane() {
    while (next < list.length) {
      const item = list[next];
      next += 1;
      await worker(item);
    }
  }
  await Promise.all(Array.from({ length: width }, lane));
}
