import { API_ENDPOINTS, unwrapOperations } from "@/services/api";
import { viewerTimezone } from "@/utils/opsDays";

const PAGE = 500;

/**
 * Every operation in the lamp window. Used when the findings paths are not
 * deployed yet, so the still-failing cards can be built from the feed.
 */
export async function operationsInWindow(get, params) {
  const query = (offset) => {
    const search = new URLSearchParams({
      ...params,
      days: "90",
      tz: viewerTimezone(),
      limit: String(PAGE),
      offset: String(offset),
    });
    return `${API_ENDPOINTS.operations}?${search}`;
  };
  const first = unwrapOperations(await get(query(0)));
  const items = first.items.slice();
  const total = first.total ?? items.length;
  const offsets = [];
  for (let offset = items.length; offset < total; offset += PAGE) offsets.push(offset);
  const pages = await Promise.all(offsets.map((offset) => get(query(offset)).then(unwrapOperations)));
  for (const page of pages) items.push(...page.items);
  return items;
}
