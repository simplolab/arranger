<template>
  <template v-if="consoleHref">
    <a
      :href="consoleHref"
      target="_blank"
      rel="noopener noreferrer"
      class="log-pill log-pill-codebuild"
      title="AWS CodeBuild console log for this run"
      @click.stop
    >
      codebuild
    </a>
    <a
      v-if="grafanaHref"
      :href="grafanaHref"
      target="_blank"
      rel="noopener noreferrer"
      class="log-pill log-pill-grafana"
      title="Grafana CloudWatch log for this run"
      @click.stop
    >
      grafana
    </a>
  </template>
</template>

<script setup>
import { computed } from "vue";
import { useCatalogStore } from "@/stores/catalogStore";
import {
  CODEBUILD_HEAD_TENANT,
  codebuildConsoleUrl,
  operationCodebuildId,
} from "@/utils/codebuild";
import { grafanaCodebuildLogsUrl } from "@/utils/grafana";

const props = defineProps({
  op: { type: Object, default: null },
});

const store = useCatalogStore();

const headTenant = computed(
  () => store.tenants.find((row) => row.name === CODEBUILD_HEAD_TENANT) || null
);

const buildId = computed(() => operationCodebuildId(props.op));

const consoleHref = computed(() =>
  codebuildConsoleUrl({
    buildId: buildId.value,
    region: headTenant.value?.aws_region,
  })
);

const grafanaHref = computed(() => {
  const op = props.op;
  if (!op) return "";
  const tenant = headTenant.value;
  const start = Date.parse(op.started_at || op.occurred_at);
  const end = Date.parse(op.finished_at || op.occurred_at);
  const padBefore = 5 * 60 * 1000;
  const padAfter = 15 * 60 * 1000;
  return grafanaCodebuildLogsUrl({
    buildId: buildId.value,
    accountId: tenant?.aws_account_id,
    region: tenant?.aws_region,
    fromMs: Number.isFinite(start) ? start - padBefore : undefined,
    toMs: op.finished_at && Number.isFinite(end) ? end + padAfter : Date.now(),
    headTenant: CODEBUILD_HEAD_TENANT,
  });
});
</script>
