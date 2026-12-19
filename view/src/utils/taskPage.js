/** The page of one retained operator task. */
export function taskPageTo(taskId) {
  return { name: "operator-task", params: { taskId: String(taskId) } };
}
