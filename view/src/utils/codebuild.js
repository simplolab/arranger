/**
 * CodeBuild always runs in Arranger's HEAD_ACCOUNT (demo).
 * Console URL and CloudWatch stream names are built from that tenant.
 */
export const CODEBUILD_HEAD_TENANT = "demo";

/** UUID part of `project:uuid`, or empty if the id is missing or malformed. */
export function codebuildBuildUuid(buildId) {
  const id = String(buildId || "").trim();
  const colon = id.indexOf(":");
  if (colon < 0) return "";
  return id.slice(colon + 1).trim();
}

/** CodeBuild id on a full journal row or an environment last_operation summary. */
export function operationCodebuildId(op) {
  return String(op?.execution?.codebuild_build_id || op?.codebuild_build_id || "").trim();
}

/**
 * CloudWatch log stream Slack/Grafana use for this CodeBuild run, or empty.
 * AWS names the stream `{project}/{uuid}`. Short journal ids omit the head
 * tenant (`universal_deploy:333` → `universal_deploy_demo/333`).
 */
export function codebuildLogStreamId(buildId, headTenant = CODEBUILD_HEAD_TENANT) {
  const id = String(buildId || "").trim();
  const colon = id.indexOf(":");
  if (colon < 0) return "";
  let project = id.slice(0, colon).trim();
  const uuid = id.slice(colon + 1).trim();
  const tenant = String(headTenant || "").trim();
  if (!project || !uuid || !tenant) return "";
  const suffix = `_${tenant}`;
  if (!project.endsWith(suffix)) project = `${project}${suffix}`;
  return `${project}/${uuid}`;
}

/**
 * AWS console for this CodeBuild run, or empty when id or region is missing.
 * Same destination as CODEBUILD_BUILD_URL in Slack, reconstructed from the id.
 */
export function codebuildConsoleUrl({ buildId, region }) {
  const id = String(buildId || "").trim();
  const awsRegion = String(region || "").trim();
  if (!id || !awsRegion || !codebuildBuildUuid(id)) return "";
  const params = new URLSearchParams({ region: awsRegion });
  return `https://${awsRegion}.console.aws.amazon.com/codebuild/home?${params}#/builds/${id}/view/new`;
}
