const TERMINAL = new Set(["succeeded", "failed", "timed_out"]);
const ACTIVE = ["queued", "claimed", "job_created", "running"];

export function activeTaskStatuses() {
  return ACTIVE.join(",");
}

export function terminalTask(status) {
  return TERMINAL.has(status);
}

export function taskStatusDot(status) {
  if (status === "succeeded") return "ok";
  if (status === "failed" || status === "timed_out") return "failed";
  if (status === "running" || status === "claimed" || status === "job_created") {
    return "running";
  }
  return "idle";
}

export function taskDurationMs(task, now = Date.now()) {
  if (!task) return null;
  const start = task.started_at || task.created_at;
  const end = task.finished_at
    ? Date.parse(task.finished_at)
    : ACTIVE.includes(task.status)
      ? now
      : null;
  if (!start || end === null) return null;
  const duration = end - Date.parse(start);
  return Number.isFinite(duration) && duration >= 0 ? duration : null;
}

export function retentionLabel(seconds) {
  if (!Number.isFinite(seconds) || seconds <= 0) return "unknown";
  if (seconds % 86400 === 0) {
    const days = seconds / 86400;
    return `${days} ${days === 1 ? "day" : "days"}`;
  }
  if (seconds % 3600 === 0) {
    const hours = seconds / 3600;
    return `${hours} ${hours === 1 ? "hour" : "hours"}`;
  }
  return `${seconds} seconds`;
}

export function validTaskOffset(total, pageSize, offset) {
  if (!Number.isFinite(total) || total <= 0) return 0;
  const lastPage = Math.floor((total - 1) / pageSize) * pageSize;
  return Math.min(Math.max(0, offset), lastPage);
}


export function taskParameterLine(parameters) {
  if (!parameters || typeof parameters !== "object" || Array.isArray(parameters)) return "";
  if (!Object.keys(parameters).length) return "";
  return JSON.stringify(parameters);
}

export function withLinkedTask(page, linked) {
  if (!linked) return page;
  return [linked, ...page.filter((row) => row.id !== linked.id)];
}

export function linkedTaskError(err) {
  if (err?.status === 404) {
    return "This task is no longer retained by the control plane, or never existed.";
  }
  return err?.message || "Could not load that task — check your connection";
}

export function scheduleStatusLabel(schedule, format = (value) => value) {
  if (!schedule?.enabled) return "Paused";
  return `Next: ${schedule.next_run_at ? format(schedule.next_run_at) : "unknown"}`;
}
