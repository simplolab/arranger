<template>
  <div class="px-6 py-6 lg:px-10 lg:py-8">
    <div class="w-full space-y-5">
      <header class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 class="text-heading-md">
            {{ LABELS.journal }}
            <InfoTip class="ml-1">
              Operations in a chosen time window, filterable by tenant, environment, type,
              outcome, command and user. The command field stays inside the days window. The
              user menu lists the names that ran something in that window and takes one name as
              its row shows it in <code>by</code>. Type and outcome chips keep several values;
              the days window is one choice for the tiles and the list. Reset filters puts the
              window back on today and clears every filter.
            </InfoTip>
          </h1>
        </div>
      <DaysWindow :model-value="store.opsDaysFilter" @update:model-value="applyDays" />
      </header>

      <JournalTabs active="operations" />

      <RecentOperations :days="store.opsDaysFilter" />

      <div class="card space-y-3 px-5 py-4">
        <div class="flex flex-wrap items-center gap-3">
          <FilterSelect
            :model-value="store.opsTenantFilter"
            label="Tenant"
            :options="tenantSelectOptions"
            @update:model-value="applyTenant"
          />

          <FilterSelect
            :model-value="store.opsEnvFilter"
            label="Environment"
            :options="environmentSelectOptions"
            :fit-to="allEnvironmentNames"
            @update:model-value="applyEnv"
          />

          <UserCombobox
            :model-value="store.opsByFilter"
            :users="store.opsUsers"
            label="User"
            @update:model-value="applyBy"
          />

          <button
            v-if="!filtersAtDefault"
            type="button"
            class="ml-auto shrink-0 rounded-lg px-3 py-2 text-xs font-semibold text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
            @click="resetFilters"
          >
            Reset filters
          </button>
        </div>

        <OpsStatusChips :model-value="store.opsStatusFilter" @update:model-value="applyStatus" />

        <div>
          <div class="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
            <button
              v-for="option in kindOptions"
              :key="option.id"
              type="button"
              class="rounded-md px-3 py-1.5 transition"
              :class="isOpsFilterSelected(store.opsKindFilter, option.id) ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              :aria-pressed="isOpsFilterSelected(store.opsKindFilter, option.id)"
              @click="applyKind(option.id)"
            >
              {{ option.label }}
            </button>
          </div>
        </div>
        <div>
          <div class="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
            <button
              v-for="option in STACK_SCOPE_OPTIONS"
              :key="option.id"
              type="button"
              class="rounded-md px-3 py-1.5 transition"
              :class="stackScopeChoice(store.opsScopeFilter) === option.id ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              :aria-pressed="stackScopeChoice(store.opsScopeFilter) === option.id"
              @click="applyStackScope(option.id)"
            >
              {{ option.label }}
            </button>
          </div>
          <p
            v-if="!journalScopeHasReadOnly(store.opsKindFilter)"
            class="mt-2 text-xs text-slate-500"
          >
            Builds, tests and manual tasks never run read-only, so Non-mutating is empty for them.
          </p>
        </div>
        <div v-if="changeFilterVisible(store.opsKindFilter, store.opsScopeFilter)">
          <div class="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
            <button
              v-for="option in OPS_CHANGED_OPTIONS"
              :key="option.id"
              type="button"
              class="rounded-md px-3 py-1.5 transition"
              :class="(store.opsChangedFilter || 'all') === option.id ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              :aria-pressed="(store.opsChangedFilter || 'all') === option.id"
              :title="option.title"
              @click="applyChanged(option.id)"
            >
              {{ option.label }}
            </button>
          </div>
          <p class="mt-2 text-xs text-slate-500">
            Changed and No changes use the Terraform apply counts or the Kubernetes manifest check. A run that did not record either stays on All.
          </p>
        </div>
        <CommandFilter :model-value="store.opsCommandFilter" @update:model-value="applyCommand" />
      </div>

      <StackDriftLine
        v-if="store.opsStackFilter"
        :tenant="store.opsTenantFilter"
        :stack="store.opsStackFilter"
      />

      <p v-if="store.errors.operations" class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        {{ store.errors.operations }}
      </p>
      <p v-if="store.errors.focusedOperation" class="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        {{ store.errors.focusedOperation }}
      </p>

      <OperationList
        :title="journalStackPath ? '' : listTitle"
        :subtitle="focusedRow ? 'Opened from the stand, then newer operations' : 'Newest first'"
        :empty-text="opsEmptyText"
        :loading="store.loading.operations"
        :operations="listedOperations"
        :group-issues="store.opsGroupsManualByIssue"
        :detail="store.operationDetail"
        :highlight-id="focusedId"
        @open="store.openOperation"
        @close-detail="store.closeOperation"
      >
        <template v-if="journalStackPath" #title>
          <span class="inline-flex flex-wrap items-baseline gap-x-2 font-normal">
            <PagePath heading :crumbs="journalStackPath" />
            <span v-if="journalStackScope" class="font-semibold">· {{ journalStackScope }}</span>
          </span>
        </template>
      </OperationList>

      <OpsPager :page="store.opsPageNumber" :page-count="store.opsPageCount" @go="goToPage" />
    </div>
  </div>
</template>

<script setup>
import FilterSelect from "@/components/FilterSelect.vue";
import CommandFilter from "@/components/CommandFilter.vue";
import UserCombobox from "@/components/UserCombobox.vue";
import { parseOpsBy } from "@/utils/opsBy";
import JournalTabs from "@/components/JournalTabs.vue";
import DaysWindow from "@/components/DaysWindow.vue";
import OpsStatusChips from "@/components/OpsStatusChips.vue";
import InfoTip from "@/components/InfoTip.vue";
import { computed, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import OperationList from "@/components/OperationList.vue";
import PagePath from "@/components/PagePath.vue";
import RecentOperations from "@/components/RecentOperations.vue";
import { LABELS } from "@/utils/labels";
import OpsPager from "@/components/OpsPager.vue";
import StackDriftLine from "@/components/StackDriftLine.vue";
import { naturalNameCompare } from "@/utils/format";
import { kindBesideEnvironment } from "@/utils/environmentOpsQuery";
import { emptyOpsText, parseOpsDays } from "@/utils/opsDays";
import { operationSummary } from "@/utils/operationSummary";
import { stackCrumbs } from "@/utils/pagePath";
import {
  isExactOpsKind,
  isOpsFilterSelected,
  OPS_STATUS_OPTIONS,
  parseOpsKindFilter,
  parseOpsScopeFilter,
  parseOpsStatusFilter,
  journalScopeHasReadOnly,
  OPS_CHANGED_OPTIONS,
  parseOpsChangedFilter,
  stackScopeChoice,
  stackScopeParam,
  changeFilterVisible,
  toggleOpsKind,
  DEFAULT_OPS_FILTERS,
  opsFiltersAtDefault,
} from "@/utils/opsFilters";

const STACK_SCOPE_OPTIONS = [
  { id: "all", label: "All" },
  { id: "mutating", label: "Mutating" },
  { id: "readonly", label: "Non-mutating" },
];
const KIND_OPTIONS = [
  { id: "all", label: "All types" },
  { id: "build", label: "Build" },
  { id: "k8s", label: "k8s" },
  { id: "terraform", label: "Terraform" },
  { id: "ansible", label: "Ansible" },
  { id: "manual", label: "Manual" },
  { id: "test", label: "Tests" },
  { id: "tool", label: "Tools" },
];

const store = useCatalogStore();
const opsEmptyText = computed(() => {
  const narrowed = Boolean(
    store.opsTenantFilter ||
      store.opsEnvFilter ||
      store.opsStackFilter ||
      store.opsInventoryFilter ||
      store.opsScopeFilter ||
      store.opsChangedFilter ||
      store.opsKindFilter !== "all" ||
      store.opsStatusFilter !== "all" ||
      store.opsCommandFilter ||
      store.opsByFilter
  );
  return emptyOpsText(store.opsDaysFilter, { filtered: narrowed });
});
const filtersAtDefault = computed(() =>
  opsFiltersAtDefault({
    tenant: store.opsTenantFilter,
    environment: store.opsEnvFilter,
    status: store.opsStatusFilter,
    kind: store.opsKindFilter,
    stack: store.opsStackFilter,
    inventory: store.opsInventoryFilter,
    scope: store.opsScopeFilter,
    changed: store.opsChangedFilter,
    days: store.opsDaysFilter,
    command: store.opsCommandFilter,
    by: store.opsByFilter,
  })
);
const route = useRoute();
const router = useRouter();

const tenantOptions = computed(() =>
  [...new Set(store.tenants.map((tenant) => tenant.name).filter(Boolean))].sort(naturalNameCompare)
);

const environmentOptions = computed(() => {
  const tenant = store.opsTenantFilter;
  return store.environments
    .filter((env) => env.name && (!tenant || env.tenant === tenant))
    .map((env) => env.name)
    .sort(naturalNameCompare);
});

const kindOptions = computed(() =>
  KIND_OPTIONS.filter((option) => option.id !== "terraform" || !store.opsEnvFilter)
);

const tenantSelectOptions = computed(() => [
  { value: "", label: "All tenants" },
  ...tenantOptions.value.map((name) => ({ value: name, label: name })),
]);

const environmentSelectOptions = computed(() => [
  { value: "", label: "All environments" },
  ...environmentOptions.value.map((name) => ({ value: name, label: name })),
]);

// The tenant filter narrows the environment list; the control keeps the width of the full one.
const allEnvironmentNames = computed(() => store.environments.map((env) => env.name).filter(Boolean));

const LIST_TITLES = {
  all: "All operations",
  running: "Running operations",
  failed: "Failed operations",
  succeeded: "Succeeded operations",
};

const KIND_TITLES = {
  all: null,
  build: "Build operations",
  k8s: "k8s operations",
  terraform: "Terraform operations",
  ansible: "Ansible operations",
  manual: "Manual operations",
  test: "Test runs",
  tool: "Tool operations",
};

const journalStackPath = computed(() => {
  if (!store.opsStackFilter || store.opsStatusFilter !== "all") return null;
  return stackCrumbs({
    tenant: store.opsTenantFilter,
    stackId: store.opsStackFilter,
    route,
    linkStack: true,
  });
});

const journalStackScope = computed(() => {
  if (!journalStackPath.value) return "";
  if (store.opsScopeFilter === "mutating") return "mutating";
  if (store.opsScopeFilter === "diff") return "read-only";
  return "";
});

const listTitle = computed(() => {
  let title = LIST_TITLES.all;
  if (store.opsInventoryFilter && store.opsStatusFilter === "all") {
    title = `${KIND_TITLES.ansible} · ${store.opsInventoryFilter}`;
  } else if (store.opsKindFilter !== "all" && store.opsStatusFilter === "all") {
    const ids = store.opsKindFilter.split(",");
    title =
      ids.length === 1
        ? KIND_TITLES[ids[0]]
        : ids
            .map((id) => KIND_OPTIONS.find((option) => option.id === id)?.label)
            .filter(Boolean)
            .join(" · ");
  } else if (store.opsStatusFilter !== "all") {
    title = LIST_TITLES[store.opsStatusFilter]
      ? LIST_TITLES[store.opsStatusFilter]
      : store.opsStatusFilter
          .split(",")
          .map((id) => OPS_STATUS_OPTIONS.find((option) => option.id === id)?.label)
          .filter(Boolean)
          .join(" · ");
  }
  if (store.opsScopeFilter === "diff" && store.opsStatusFilter === "failed") {
    return "Failed read-only";
  }
  if (store.opsScopeFilter === "diff" && store.opsStatusFilter === "succeeded") {
    return "Succeeded read-only";
  }
  if (store.opsScopeFilter === "mutating") title = `${title} · mutating`;
  else if (store.opsScopeFilter === "diff") title = `${title} · read-only`;
  if (store.opsChangedFilter === "true") title = `${title} · changed`;
  if (store.opsChangedFilter === "false") title = `${title} · no changes`;
  return title;
});

function queryValue(value) {
  if (Array.isArray(value)) return value[0] || "";
  return typeof value === "string" ? value : "";
}

const focusedId = computed(() => queryValue(route.query.op));
const focusedRow = computed(() => {
  const row = operationSummary(store.focusedOperation);
  return row && row.operation_id === focusedId.value ? row : null;
});
const listedOperations = computed(() => {
  const page = store.opsPage;
  const row = focusedRow.value;
  if (!row) return page;
  return [row, ...page.filter((op) => op.operation_id !== row.operation_id)];
});

function opsQuery() {
  const query = {};
  if (store.opsTenantFilter) query.tenant = store.opsTenantFilter;
  if (store.opsEnvFilter) query.environment = store.opsEnvFilter;
  if (store.opsStatusFilter !== "all") query.status = store.opsStatusFilter;
  if (store.opsKindFilter !== "all") query.kind = store.opsKindFilter;
  if (store.opsStackFilter) query.stack = store.opsStackFilter;
  if (store.opsInventoryFilter) query.inventory = store.opsInventoryFilter;
  if (store.opsScopeFilter) query.scope = store.opsScopeFilter;
  if (store.opsChangedFilter) query.changed = store.opsChangedFilter;
  if (store.opsCommandFilter) query.command = store.opsCommandFilter;
  if (store.opsByFilter) query.by = store.opsByFilter;
  query.days = store.opsDaysFilter === "all" ? "all" : String(store.opsDaysFilter);
  return query;
}

function pushOpsFilters(patch) {
  store.setOpsFilters(patch);
  router.replace({ query: opsQuery() });
}

function applyTenant(tenant) {
  const env = store.opsEnvFilter;
  const envOk =
    !tenant ||
    !env ||
    store.environments.some((item) => item.name === env && item.tenant === tenant);
  pushOpsFilters({ tenant, environment: envOk ? env : "" });
}

function applyEnv(environment) {
  let tenant = store.opsTenantFilter;
  if (environment) {
    const envTenant = store.environments.find((item) => item.name === environment)?.tenant;
    if (envTenant) tenant = envTenant;
  }
  const kind = kindBesideEnvironment(store.opsKindFilter, environment);
  pushOpsFilters({ tenant, environment, kind });
}

function applyStatus(status) {
  pushOpsFilters({ status });
}

function applyKind(kind) {
  const next = toggleOpsKind(store.opsKindFilter, kind);
  pushOpsFilters({
    kind: next,
    stack: isExactOpsKind(next, "terraform") ? store.opsStackFilter : "",
    inventory: isExactOpsKind(next, "ansible") ? store.opsInventoryFilter : "",
  });
}

function applyDays(days) {
  pushOpsFilters({ days });
}

function applyStackScope(choice) {
  pushOpsFilters({ scope: stackScopeParam(choice) });
}

function applyChanged(choice) {
  pushOpsFilters({ changed: choice === "all" ? "" : choice });
}

function applyCommand(command) {
  if (command === store.opsCommandFilter) return;
  pushOpsFilters({ command });
}

function applyBy(by) {
  if (by === store.opsByFilter) return;
  pushOpsFilters({ by });
}

function resetFilters() {
  pushOpsFilters(DEFAULT_OPS_FILTERS);
}

function goToPage(page) {
  store.setOpsOffset((page - 1) * store.opsEffectivePageSize);
  store.loadOperationsPage();
}

watch(
  () => route.query,
  ({ status, environment, tenant, kind, stack, inventory, scope, changed, days, command, by }) => {
    store.closeOperation();
    const nextTenant = queryValue(tenant);
    const nextEnv = queryValue(environment);
    const envOk =
      !nextTenant ||
      !nextEnv ||
      store.environments.some((item) => item.name === nextEnv && item.tenant === nextTenant);
    const resolvedEnv = envOk ? nextEnv : "";
    const nextKind = kindBesideEnvironment(parseOpsKindFilter(kind), resolvedEnv);
    const nextScope = parseOpsScopeFilter(scope);
    const parsedChanged = parseOpsChangedFilter(changed);
    const nextChanged = changeFilterVisible(nextKind, nextScope) ? parsedChanged : "";
    const nextStatus = parseOpsStatusFilter(status);
    store.setOpsFilters({
      status: nextStatus,
      tenant: nextTenant,
      environment: resolvedEnv,
      kind: nextKind,
      stack: isExactOpsKind(nextKind, "terraform") ? queryValue(stack) : "",
      inventory: isExactOpsKind(nextKind, "ansible") ? queryValue(inventory) : "",
      scope: nextScope,
      changed: nextChanged,
      days: parseOpsDays(days),
      command: queryValue(command).trim(),
      by: parseOpsBy(by),
    });
    if (nextKind !== parseOpsKindFilter(kind) || nextChanged !== parsedChanged) {
      router.replace({ query: opsQuery() });
    }
    store.loadOperationsPage();
  },
  { immediate: true }
);

// The name menu follows the journal's window: one answer per window, cached in the store.
store.loadOpsUsers();
watch(
  () => store.opsDaysFilter,
  () => store.loadOpsUsers()
);

watch(
  focusedId,
  (id) => {
    store.loadFocusedOperation(id || null);
  },
  { immediate: true }
);
</script>
