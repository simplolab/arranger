import { codebuildLogStreamId } from "@/utils/codebuild";
import { GRAFANA_URL } from "@/utils/runtimeConfig";

/** Dashboard Grafana already uses for a Kubernetes namespace. */
const K8S_NAMESPACE_DASHBOARD = "k8s-views-namespaces";

/** Prometheus datasource uid. */
const PROM_DATASOURCE = "victoriametrics-cluster";

/** CloudWatch datasource uid Slack already uses for CodeBuild logs. */
const CLOUDWATCH_DATASOURCE = "cloudwatch-demo";

const CODEBUILD_LOG_GROUP = "/aws/codebuild/";

function grafanaDashboardUrl(dashboard, extra) {
  if (!GRAFANA_URL || !dashboard) return "";
  const params = new URLSearchParams({ orgId: "1", ...extra });
  return `${GRAFANA_URL}/d/${dashboard}?${params.toString()}`;
}

/**
 * Grafana URL for this stand's k8s namespace, or empty when there is nothing
 * to open (no Kubernetes cluster, missing names).
 *
 * cluster is tenant.cluster_name, not environment.cluster_base.
 */
export function grafanaK8sNamespaceUrl({ cluster, clusterType, namespace }) {
  if (!clusterType || !cluster || !namespace) return "";
  return grafanaDashboardUrl(K8S_NAMESPACE_DASHBOARD, {
    "var-datasource": PROM_DATASOURCE,
    "var-cluster": String(cluster),
    "var-namespace": String(namespace),
  });
}

/**
 * Grafana Explore URL for this CodeBuild run's CloudWatch logs, or empty.
 * Same formula as Arranger `grafana_url`, with the stream taken from the
 * CodeBuild project in the id, and the time range from the operation
 * instead of "now minus one hour".
 */
export function grafanaCodebuildLogsUrl({
  buildId,
  accountId,
  region,
  fromMs,
  toMs,
  headTenant,
}) {
  if (!GRAFANA_URL || !accountId || !region) return "";
  const logStreamId = codebuildLogStreamId(buildId, headTenant);
  if (!logStreamId) return "";

  const queryExpression = [
    "fields @timestamp, @message, @logStream, @log",
    `filter @logStream = "${logStreamId}"`,
    "sort @timestamp asc",
  ].join(" \n| ");

  const logGroupArn = `arn:aws:logs:${region}:${accountId}:log-group:${CODEBUILD_LOG_GROUP}:*`;
  const from = Number.isFinite(fromMs) ? String(fromMs) : "now-1h";
  const to = Number.isFinite(toMs) ? String(toMs) : "now";

  const panes = {
    vs7: {
      datasource: CLOUDWATCH_DATASOURCE,
      queries: [
        {
          id: "",
          region: "default",
          logGroups: [
            {
              arn: logGroupArn,
              name: CODEBUILD_LOG_GROUP,
              accountId: String(accountId),
            },
          ],
          queryLanguage: "CWLI",
          queryMode: "Logs",
          namespace: CODEBUILD_LOG_GROUP,
          metricName: "",
          expression: queryExpression,
          dimensions: {},
          statistic: "Average",
          period: "",
          metricQueryType: 0,
          metricEditorMode: 0,
          sqlExpression: "",
          matchExact: true,
          refId: "A",
          datasource: {
            type: "cloudwatch",
            uid: CLOUDWATCH_DATASOURCE,
          },
          label: "",
          statsGroups: [],
        },
      ],
      range: { from, to },
    },
  };

  const encodedPanes = encodeURIComponent(JSON.stringify(panes));
  return `${GRAFANA_URL}/explore?schemaVersion=1&panes=${encodedPanes}&orgId=1`;
}
