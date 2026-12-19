<template>
  <section v-if="section === 'terraform'" class="card px-5 py-4">
    <h2 class="text-sm font-semibold text-slate-800">
      Terraform failing
      <InfoTip class="ml-1">
        The last deploy or destroy of this stack failed. A command rejected before it
        reached the stack is not listed. A later successful deploy or destroy removes the row.
      </InfoTip>
    </h2>
      <div v-if="stacks.length" class="mt-3 flex flex-wrap items-center gap-2">
        <input
          v-model="nameQuery"
          type="search"
          name="terraform-filter"
          aria-label="Filter stacks by name"
          autocomplete="off"
          spellcheck="false"
          placeholder="Filter by name…"
          class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
        />
        <span class="ml-auto text-xs text-slate-400">{{ stackNameLabel }}</span>
      </div>
      <p v-if="!stacks.length" class="mt-3 text-sm text-slate-400">No stack is still failing.</p>
      <p v-else-if="!filteredStacks.length" class="mt-3 text-sm text-slate-400">No stacks match.</p>
      <ul v-else class="custom-scrollbar mt-3 max-h-80 divide-y divide-slate-100 overflow-x-hidden overflow-y-auto">
        <li v-for="row in filteredStacks" :key="`${row.tenant}/${row.stack}`">
          <RouterLink
            :to="stackPageTo(row.tenant, row.stack)"
            class="flex min-w-0 items-center gap-x-2 rounded-lg py-2 text-[13px] transition hover:bg-slate-100"
            :title="`Open ${row.stack} in ${row.tenant}`"
          >
            <span class="min-w-0 truncate font-medium text-slate-800">{{ row.stack }}</span>
            <span class="shrink-0 text-[11px] text-slate-400">{{ row.tenant }}</span>
            <span class="ml-auto shrink-0 text-[11px] text-slate-400" :title="formatTime(row.occurred_at)">
              {{ relativeTime(row.occurred_at) }}
            </span>
          </RouterLink>
        </li>
      </ul>
  </section>

  <section v-else-if="section === 'kubernetes'" class="card px-5 py-4">
    <h2 class="text-sm font-semibold text-slate-800">
      k8s
      <InfoTip class="ml-1">
        One row per namespace, with the services whose last apply there failed and that
        are still on the stand. A service the stand no longer runs is not listed.
        A stand whose last apply or delete failed with no service left in red is listed by its own line, the same rule as its lamp. A command
        rejected before it reached the cluster is not listed. An all-services apply
        lists the services it touched. The Namespace manifest and the state index are not services.
        A later successful apply of a service removes that name.
      </InfoTip>
    </h2>
      <p v-if="store.errors.redServices" class="mt-3 text-sm text-red-700">
        {{ store.errors.redServices }}
      </p>
      <p v-else-if="store.redServices == null" class="mt-3" role="status"><LoadingValue loading /></p>
      <template v-else>
      <div v-if="environments.length || lampOnly.length" class="mt-3 flex flex-wrap items-center gap-2">
        <input
          v-model="nameQuery"
          type="search"
          name="k8s-filter"
          aria-label="Filter namespaces by name"
          autocomplete="off"
          spellcheck="false"
          placeholder="Filter by name…"
          class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
        />
        <span class="ml-auto text-xs text-slate-400">{{ namespaceNameLabel }}</span>
        <CollapseAllButton
          :disabled="!anyOpen(k8sEnvs.collapsed.value, environmentNames)"
          @collapse="collapseK8sEnvs"
        />
      </div>
      <p v-if="!environments.length && !lampOnly.length" class="mt-3 text-sm text-slate-400">
        No namespace is still failing.
      </p>
      <p v-else-if="!filteredEnvironments.length && !filteredLampOnly.length" class="mt-3 text-sm text-slate-400">
        No namespaces match.
      </p>
      <ul v-if="filteredLampOnly.length" class="mt-3 divide-y divide-slate-100">
        <li v-for="row in filteredLampOnly" :key="row.environment" class="flex flex-wrap items-center gap-x-2 gap-y-1 py-2 text-[13px]">
          <RouterLink
            :to="withDays({ name: 'environment', params: { envName: row.environment } }, store.opsDaysFilter)"
            class="min-w-0 truncate font-medium text-slate-800 hover:underline"
            :title="`Open ${row.environment}`"
          >
            {{ row.environment }}
          </RouterLink>
          <RouterLink
            v-if="row.operation_id"
            :to="withDays({ name: 'operations', query: { environment: row.environment, op: row.operation_id } }, store.opsDaysFilter)"
            class="text-[11px] text-red-700 hover:underline"
            title="Opens the last apply or delete that failed"
          >
            last apply or delete failed, no service left in red
          </RouterLink>
          <span v-else class="text-[11px] text-red-700">last apply or delete failed, no service left in red</span>
          <span class="ml-auto shrink-0 text-[11px] text-slate-400" :title="formatTime(row.occurred_at)">
            {{ relativeTime(row.occurred_at) }}
          </span>
        </li>
      </ul>
      <ul v-if="filteredEnvironments.length" class="custom-scrollbar mt-3 max-h-80 divide-y divide-slate-100 overflow-y-auto">
        <li v-for="row in filteredEnvironments" :key="row.environment" class="py-2">
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px]">
            <button
              type="button"
              class="inline-flex shrink-0 rounded p-0.5 text-slate-400 transition hover:bg-slate-100"
              :aria-expanded="k8sEnvOpen(row.environment)"
              :title="
                k8sEnvOpen(row.environment)
                  ? `Hide services in ${row.environment}`
                  : `Show services in ${row.environment}`
              "
              @click="toggleK8sEnv(row.environment)"
            >
              <svg
                class="h-3.5 w-3.5 transition-transform"
                :class="k8sEnvOpen(row.environment) ? 'rotate-90' : ''"
                viewBox="0 0 20 20"
                fill="currentColor"
                aria-hidden="true"
              >
                <path
                  fill-rule="evenodd"
                  d="M7.21 14.77a.75.75 0 01.02-1.06L11.168 10 7.23 6.29a.75.75 0 111.04-1.08l4.5 4.25a.75.75 0 010 1.08l-4.5 4.25a.75.75 0 01-1.06-.02z"
                  clip-rule="evenodd"
                />
              </svg>
            </button>
            <RouterLink
              :to="withDays({ name: 'environment', params: { envName: row.environment } }, store.opsDaysFilter)"
              class="min-w-0 truncate font-medium text-slate-800 hover:underline"
              :title="`Open ${row.environment}`"
            >
              {{ row.environment }}
            </RouterLink>
            <span
              v-if="!k8sEnvOpen(row.environment)"
              class="shrink-0 text-[11px] tabular-nums text-slate-500"
            >
              {{ countPhrase(row.services.length, "service", "services") }}
            </span>
            <span class="ml-auto shrink-0 text-[11px] text-slate-400" :title="formatTime(row.occurred_at)">
              {{ relativeTime(row.occurred_at) }}
            </span>
          </div>
          <div v-if="k8sEnvOpen(row.environment)" class="mt-1.5 flex flex-wrap gap-1">
            <RouterLink
              v-for="svc in row.services"
              :key="svc.service"
              :to="{
                name: 'service-in-env',
                params: { envName: row.environment, serviceName: svc.service },
              }"
              class="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-700 transition hover:bg-slate-200"
              :title="`${svc.service} in ${row.environment}, failed ${formatTime(svc.occurred_at)}`"
            >
              {{ svc.service }}
            </RouterLink>
          </div>
        </li>
      </ul>
      </template>
  </section>

  <section v-else-if="section === 'ansible'" class="card px-5 py-4">
    <h2 class="text-sm font-semibold text-slate-800">
      Ansible failing
      <InfoTip class="ml-1">
        One row per inventory, with the nodes whose last converge failed. A converge of the whole
        group names no node and does not list one. A later successful converge of the node
        removes it. An inventory with no nodes in the file (NetBox) is listed when its own last
        apply failed.
      </InfoTip>
    </h2>
    <div v-if="ansibleRows.length" class="mt-3 flex flex-wrap items-center gap-2">
      <input
        v-model="nameQuery"
        type="search"
        name="ansible-filter"
        aria-label="Filter inventories by name"
        autocomplete="off"
        spellcheck="false"
        placeholder="Filter by name…"
        class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
      />
      <span class="ml-auto text-xs text-slate-400">{{ ansibleNameLabel }}</span>
      <CollapseAllButton
        :disabled="!anyOpen(ansibleInventories.collapsed.value, ansibleFoldableNames)"
        @collapse="collapseAnsibleInventories"
      />
    </div>
    <p v-if="!ansibleRows.length" class="mt-3 text-sm text-slate-400">No inventory is still failing.</p>
    <p v-else-if="!filteredAnsible.length" class="mt-3 text-sm text-slate-400">No inventories match.</p>
    <ul v-else class="custom-scrollbar mt-3 max-h-80 divide-y divide-slate-100 overflow-y-auto">
      <li v-for="row in filteredAnsible" :key="row.inventory" class="py-2">
        <div class="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px]">
          <button
            v-if="row.nodes.length"
            type="button"
            class="inline-flex shrink-0 rounded p-0.5 text-slate-400 transition hover:bg-slate-100"
            :aria-expanded="ansibleInventoryOpen(row.inventory)"
            :title="
              ansibleInventoryOpen(row.inventory)
                ? `Hide nodes in ${row.inventory}`
                : `Show nodes in ${row.inventory}`
            "
            @click="toggleAnsibleInventory(row.inventory)"
          >
            <svg
              class="h-3.5 w-3.5 transition-transform"
              :class="ansibleInventoryOpen(row.inventory) ? 'rotate-90' : ''"
              viewBox="0 0 20 20"
              fill="currentColor"
              aria-hidden="true"
            >
              <path
                fill-rule="evenodd"
                d="M7.21 14.77a.75.75 0 01.02-1.06L11.168 10 7.23 6.29a.75.75 0 111.04-1.08l4.5 4.25a.75.75 0 010 1.08l-4.5 4.25a.75.75 0 01-1.06-.02z"
                clip-rule="evenodd"
              />
            </svg>
          </button>
          <RouterLink
            :to="withDays(ansibleInventoryPageTo(row.inventory), store.opsDaysFilter)"
            class="min-w-0 truncate font-medium text-slate-800 hover:underline"
            :title="`Open the inventory ${row.inventory}`"
          >
            {{ row.inventory }}
          </RouterLink>
          <span
            v-if="row.nodes.length && !ansibleInventoryOpen(row.inventory)"
            class="shrink-0 text-[11px] tabular-nums text-slate-500"
          >
            {{ countPhrase(row.nodes.length, "node", "nodes") }}
          </span>
          <span v-else-if="!row.nodes.length" class="text-[11px] text-red-700">last apply failed</span>
          <span class="ml-auto shrink-0 text-[11px] text-slate-400" :title="formatTime(row.occurred_at)">
            {{ relativeTime(row.occurred_at) }}
          </span>
        </div>
        <div v-if="row.nodes.length && ansibleInventoryOpen(row.inventory)" class="mt-1.5 flex flex-wrap gap-1">
          <RouterLink
            v-for="node in row.nodes"
            :key="node.name"
            :to="withDays(ansibleHostPageTo(row.inventory, node.name), store.opsDaysFilter)"
            class="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-700 transition hover:bg-slate-200"
            :title="`${node.name}, failed ${formatTime(node.occurred_at)}`"
          >
            {{ node.name }}
          </RouterLink>
        </div>
      </li>
    </ul>
  </section>

  <section v-else-if="section === 'tests'" class="card px-5 py-4">
    <h2 class="text-sm font-semibold text-slate-800">
      Tests
      <InfoTip class="ml-1">
        One row per namespace. The names are the tests that failed in the last run of that selector.
        A later successful run of the same selector removes them.
      </InfoTip>
    </h2>
      <p v-if="store.errors.redTests" class="mt-3 text-sm text-red-700">
        {{ store.errors.redTests }}
      </p>
      <p v-else-if="store.redTests == null" class="mt-3" role="status"><LoadingValue loading /></p>
      <template v-else>
      <div v-if="testEnvironments.length" class="mt-3 flex flex-wrap items-center gap-2">
        <input
          v-model="nameQuery"
          type="search"
          name="tests-filter"
          aria-label="Filter namespaces by name"
          autocomplete="off"
          spellcheck="false"
          placeholder="Filter by name…"
          class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
        />
        <span class="ml-auto text-xs text-slate-400">{{ testNameLabel }}</span>
        <CollapseAllButton
          :disabled="!anyOpen(testEnvs.collapsed.value, testEnvironmentNames)"
          @collapse="collapseTestEnvs"
        />
      </div>
      <p v-if="!testEnvironments.length" class="mt-3 text-sm text-slate-400">
        No test is still failing.
      </p>
      <p v-else-if="!filteredTests.length" class="mt-3 text-sm text-slate-400">No namespaces match.</p>
      <ul
        v-if="filteredTests.length"
        class="custom-scrollbar mt-3 max-h-80 divide-y divide-slate-100 overflow-y-auto"
      >
        <li v-for="row in filteredTests" :key="row.environment" class="py-2">
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px]">
            <button
              type="button"
              class="inline-flex shrink-0 rounded p-0.5 text-slate-400 transition hover:bg-slate-100"
              :aria-expanded="testEnvOpen(row.environment)"
              :title="
                testEnvOpen(row.environment)
                  ? `Hide tests in ${row.environment}`
                  : `Show tests in ${row.environment}`
              "
              @click="toggleTestEnv(row.environment)"
            >
              <svg
                class="h-3.5 w-3.5 transition-transform"
                :class="testEnvOpen(row.environment) ? 'rotate-90' : ''"
                viewBox="0 0 20 20"
                fill="currentColor"
                aria-hidden="true"
              >
                <path
                  fill-rule="evenodd"
                  d="M7.21 14.77a.75.75 0 01.02-1.06L11.168 10 7.23 6.29a.75.75 0 111.04-1.08l4.5 4.25a.75.75 0 010 1.08l-4.5 4.25a.75.75 0 01-1.06-.02z"
                  clip-rule="evenodd"
                />
              </svg>
            </button>
            <RouterLink
              :to="withDays({ name: 'environment', params: { envName: row.environment } }, store.opsDaysFilter)"
              class="min-w-0 truncate font-medium text-slate-800 hover:underline"
              :title="`Open ${row.environment}`"
            >
              {{ row.environment }}
            </RouterLink>
            <span
              v-if="!testEnvOpen(row.environment)"
              class="shrink-0 text-[11px] tabular-nums text-slate-500"
            >
              {{ countPhrase(row.tests.length, "test", "tests") }}
            </span>
            <span class="ml-auto shrink-0 text-[11px] text-slate-400" :title="formatTime(row.occurred_at)">
              {{ relativeTime(row.occurred_at) }}
            </span>
          </div>
          <div v-if="testEnvOpen(row.environment)" class="mt-1.5 flex flex-wrap gap-1">
            <template v-for="test in row.tests" :key="`${test.selector}/${test.test_name || test.label}`">
              <a
                v-if="test.report_url"
                :href="test.report_url"
                target="_blank"
                rel="noopener"
                class="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-700 transition hover:bg-slate-200"
                :title="testTitle(row, test)"
              >
                {{ test.label }}
              </a>
              <RouterLink
                v-else
                :to="withDays({ name: 'operations', query: { environment: row.environment, kind: 'test' } }, store.opsDaysFilter)"
                class="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-700 transition hover:bg-slate-200"
                :title="testTitle(row, test)"
              >
                {{ test.label }}
              </RouterLink>
            </template>
          </div>
        </li>
      </ul>
      </template>
  </section>
</template>

<script setup>
/**
 * Cards under drift, in the order k8s, terraform, ansible, tests. Terraform is the sidebar
 * stack lamp. Kubernetes is one row per namespace, listing the services whose last apply
 * there failed. Ansible is one row per inventory, listing its nodes whose last converge failed.
 * Spec: docs/specs/findings-page.md.
 */
import CollapseAllButton from "@/components/CollapseAllButton.vue";
import InfoTip from "@/components/InfoTip.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import { formatTime, relativeTime } from "@/utils/format";
import { redEnvironments, redServicesOnStands, redStackPairs, redTestEnvironments } from "@/utils/redPairs";
import { stackPageTo } from "@/utils/stackPage";
import { withDays } from "@/utils/opsDays";
import { matchesNameQuery } from "@/utils/findingsTab";
import { anyOpen, collapseAllNames } from "@/utils/collapsedNames";
import { ansibleHostPageTo, ansibleInventoryPageTo, failingInventories } from "@/utils/ansibleInventory";
defineProps({
  section: { type: String, required: true },
});

const store = useCatalogStore();
const nameQuery = ref("");

function nameLabel(shown, total) {
  return shown ? `${shown} of ${total}` : "nothing matches";
}

const KUBERNETES_ENVS_KEY = "arranger-view.findings-collapsed-red-k8s-envs";
const TESTS_ENVS_KEY = "arranger-view.findings-collapsed-red-tests-envs";
const ANSIBLE_KEY = "arranger-view.findings-collapsed-red-ansible-inventories";

function readCollapsedNames(key) {
  try {
    const raw = JSON.parse(localStorage.getItem(key) || "[]");
    return new Set(Array.isArray(raw) ? raw.filter((name) => typeof name === "string") : []);
  } catch {
    return new Set();
  }
}

function collapsedNameSet(key) {
  const names = ref(readCollapsedNames(key));
  function open(name) {
    return !names.value.has(name);
  }
  function keep(next) {
    names.value = next;
    try {
      localStorage.setItem(key, JSON.stringify([...next]));
    } catch {
      /* private mode */
    }
  }
  function toggle(name) {
    const next = new Set(names.value);
    if (next.has(name)) next.delete(name);
    else next.add(name);
    keep(next);
  }
  /** Folds every row of the list, filtered out or not, and remembers it. */
  function collapseAll(rowNames) {
    keep(collapseAllNames(names.value, rowNames));
  }
  return { open, toggle, collapseAll, collapsed: names };
}

const k8sEnvs = collapsedNameSet(KUBERNETES_ENVS_KEY);
const testEnvs = collapsedNameSet(TESTS_ENVS_KEY);
const k8sEnvOpen = k8sEnvs.open;
const toggleK8sEnv = k8sEnvs.toggle;
const testEnvOpen = testEnvs.open;
const toggleTestEnv = testEnvs.toggle;
const ansibleInventories = collapsedNameSet(ANSIBLE_KEY);
const ansibleInventoryOpen = ansibleInventories.open;
const toggleAnsibleInventory = ansibleInventories.toggle;

const stacks = computed(() => redStackPairs(store.terraformStacks));
const environments = computed(() =>
  redEnvironments(redServicesOnStands(store.redServices, store.liveK8sStateByEnv))
);
const lampOnly = computed(() => store.lampOnlyStands);
const environmentNames = computed(() => environments.value.map((row) => row.environment));
const testEnvironmentNames = computed(() => testEnvironments.value.map((row) => row.environment));
const collapseK8sEnvs = () => k8sEnvs.collapseAll(environmentNames.value);
const collapseTestEnvs = () => testEnvs.collapseAll(testEnvironmentNames.value);
const testEnvironments = computed(() => redTestEnvironments(store.redTests));
const filteredStacks = computed(() =>
  stacks.value.filter((row) => matchesNameQuery(nameQuery.value, [row.stack, row.tenant]))
);
const filteredEnvironments = computed(() =>
  environments.value.filter((row) =>
    matchesNameQuery(nameQuery.value, [row.environment, ...row.services.map((svc) => svc.service)])
  )
);
const filteredLampOnly = computed(() =>
  lampOnly.value.filter((row) => matchesNameQuery(nameQuery.value, [row.environment]))
);
const filteredTests = computed(() =>
  testEnvironments.value.filter((row) =>
    matchesNameQuery(nameQuery.value, [
      row.environment,
      ...row.tests.map((test) => test.label || test.test_name || test.selector),
    ])
  )
);
const stackNameLabel = computed(() => nameLabel(filteredStacks.value.length, stacks.value.length));
const namespaceNameLabel = computed(() =>
  nameLabel(
    filteredEnvironments.value.length + filteredLampOnly.value.length,
    environments.value.length + lampOnly.value.length
  )
);
const ansibleRows = computed(() => failingInventories(store.ansibleInventories));
/** Only an inventory with nodes folds; one with none is a single line. */
const ansibleFoldableNames = computed(() =>
  ansibleRows.value.filter((row) => row.nodes.length).map((row) => row.inventory)
);
const collapseAnsibleInventories = () => ansibleInventories.collapseAll(ansibleFoldableNames.value);
const filteredAnsible = computed(() =>
  ansibleRows.value.filter((row) =>
    matchesNameQuery(nameQuery.value, [row.inventory, ...row.nodes.map((node) => node.name)])
  )
);
const ansibleNameLabel = computed(() =>
  nameLabel(filteredAnsible.value.length, ansibleRows.value.length)
);
const testNameLabel = computed(() => nameLabel(filteredTests.value.length, testEnvironments.value.length));

function testTitle(row, test) {
  const full = test.test_name || test.selector;
  const when = formatTime(test.occurred_at);
  return `${full} in ${row.environment}, selector ${test.selector}, failed ${when}`;
}

function countPhrase(count, singular, plural) {
  return `${count} ${count === 1 ? singular : plural}`;
}
</script>
