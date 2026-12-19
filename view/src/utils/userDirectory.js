const CHANNEL_LABELS = { local: "laptop", slack: "Slack", pipeline: "pipeline" };

/** How a name reaches the system, in words. `other` has no tag. */
export function channelLabel(channel) {
  return CHANNEL_LABELS[channel] || "";
}

/** `days=N&` for a chosen window, nothing for all time: the API reads no `days` as all time. */
export function usersDaysParam(days) {
  return Number.isInteger(days) && days >= 1 ? `days=${days}&` : "";
}

export function usersMatch(user, query) {
  const needle = String(query || "").trim().toLowerCase();
  if (!needle) return true;
  return [user.name, user.channel, channelLabel(user.channel)].some((value) =>
    String(value || "").toLowerCase().includes(needle)
  );
}

export function filterUsers(users, query) {
  return (users || []).filter((user) => usersMatch(user, query));
}
