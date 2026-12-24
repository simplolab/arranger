<template>
  <div class="mx-auto max-w-5xl space-y-6 p-6 lg:p-10">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 class="text-heading-md">Release Board deployment</h1>
        <p class="mt-1 text-sm text-slate-500">One Kubernetes cluster, two separate PostgreSQL databases.</p>
      </div>
      <p v-if="checkedAt" class="text-caption">Checked {{ checkedAt }}</p>
    </header>

    <p v-if="error" class="card px-4 py-3 text-sm text-rose-700" role="status">{{ error }}</p>
    <p v-else-if="!topology" class="text-caption" role="status">Reading the local cluster…</p>

    <div v-if="topology" class="grid gap-0">
      <div class="mx-auto w-full max-w-md">
        <Layer
          label="Terraform · shared"
          name="kind-cluster"
          :detail="`arranger-cnpg · Kubernetes ${topology.cluster.version || '—'} · ${topology.cluster.readyNodes}/${topology.cluster.nodes} nodes ready`"
          :state="topology.cluster"
          :to="{ name: 'stack', params: { tenant: 'demo', stackId: 'kind-cluster' } }"
        />
        <div class="connector" aria-hidden="true">↓</div>
        <Layer
          label="Kubernetes operator · shared"
          name="CloudNativePG"
          :detail="`cnpg-system · ${topology.operator.version || '—'} · CRD ${topology.operator.crdEstablished ? 'established' : 'pending'}`"
          :state="topology.operator"
        />
      </div>

      <div class="mx-auto hidden h-5 w-px bg-slate-300 sm:block" aria-hidden="true"></div>
      <div class="mx-auto hidden w-1/2 border-t border-slate-300 sm:block" aria-hidden="true"></div>
      <div class="grid gap-x-6 gap-y-3 sm:grid-cols-2">
        <section v-for="env in topology.environments" :key="env.name" :aria-label="env.name">
          <div class="connector" aria-hidden="true">↓</div>
          <div class="rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <h2 class="mb-3 text-sm font-semibold">
              <RouterLink class="text-blue-700 hover:underline" :to="{ name: 'environment', params: { envName: env.name } }">
                {{ env.name }}
              </RouterLink>
              <span class="ml-2 text-xs font-normal text-slate-500">Namespace</span>
            </h2>
            <Layer
              label="PostgreSQL · CNPG Cluster"
              name="postgres"
              :detail="`${env.database.primary || 'No primary'} · ${env.database.boundVolumes} bound PVC · ${env.database.storage || '—'}`"
              :state="env.database"
              :to="serviceLink(env.name, 'postgres')"
            />
            <div class="connector text-xs" aria-hidden="true">↓ postgres-rw</div>
            <Layer
              label="Application · Deployment"
              name="release-board"
              :detail="`${env.application.available}/${env.application.desired} replicas available`"
              :state="env.application"
              :to="serviceLink(env.name, 'release-board')"
            />
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from "vue";
import Layer from "@/components/TopologyLayer.vue";

const topology = ref(null);
const checkedAt = ref("");
const error = ref("");
let timer;
let stopped = false;

function serviceLink(envName, serviceName) {
  return { name: "service-in-env", params: { envName, serviceName } };
}

async function refresh() {
  try {
    const response = await fetch("/cnpg-topology.json", { cache: "no-store" });
    if (!response.ok) throw new Error();
    const data = await response.json();
    checkedAt.value = new Date(data.checkedAt).toLocaleTimeString();
    if (data.error) {
      topology.value = null;
      error.value = data.error;
    } else {
      topology.value = data;
      error.value = Date.now() - Date.parse(data.checkedAt) > 40000
        ? "The cluster snapshot is stale."
        : "";
    }
  } catch {
    topology.value = null;
    error.value = "The demo topology is unavailable.";
  } finally {
    if (!stopped) timer = window.setTimeout(refresh, 5000);
  }
}

onMounted(refresh);
onUnmounted(() => {
  stopped = true;
  window.clearTimeout(timer);
});
</script>

<style scoped>
.connector {
  display: grid;
  min-height: 1.75rem;
  place-items: center;
  color: #64748b;
}
</style>
