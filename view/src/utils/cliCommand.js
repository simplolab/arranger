/**
 * The command line shown for an operation.
 *
 * A Nix launch stores only `-c`. The deployment fields are still there, and
 * every deployment event is `k8s.arranger-app.do`, so the line is rebuilt
 * from those fields.
 */
export function displayedCliCommand(op) {
  const command = op?.execution?.cli_command;
  if (command && command !== "-c") return command;
  const payload = op?.payload;
  const kind = String(op?.event_type || "").split(".")[0];
  if (kind !== "deployment" || !payload?.action || !payload?.environment) {
    return command || "";
  }
  const services = Array.isArray(payload.services)
    ? payload.services.map((item) => String(item || "").trim()).filter(Boolean)
    : [];
  const parts = [
    "inv k8s.arranger-app.do",
    "--action",
    String(payload.action),
    "--environment",
    String(payload.environment),
  ];
  if (services.length) parts.push("--services", services.join(","));
  if (payload.override_image_tag) {
    parts.push("--override-image-tag", String(payload.override_image_tag));
  }
  return parts.join(" ");
}
