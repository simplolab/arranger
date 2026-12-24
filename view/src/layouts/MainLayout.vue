<template>
  <div class="flex h-screen flex-col overflow-hidden text-slate-900">
    <a
      href="#main-content"
      class="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:font-semibold focus:shadow-lg"
    >
      Skip to content
    </a>
    <header
      class="z-40 shrink-0 border-b border-slate-200/70 bg-white"
      :class="{ 'shadow-sm': hasScrolled }"
    >
      <div class="flex min-h-16 items-center gap-4 px-4 py-2 lg:px-8">
        <RouterLink
          :to="{ name: 'operations' }"
          class="flex shrink-0 items-center gap-3"
        >
          <div
            class="logo-mark flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-sm"
            :class="{ 'logo-mark-live': polling }"
          >
            <svg class="h-6 w-6" viewBox="0 0 24 24" aria-hidden="true">
              <g fill="none" stroke="currentColor" stroke-width="1.6" opacity="0.55">
                <rect x="2.2" y="2.2" width="8" height="8" rx="2" />
                <rect x="13.8" y="2.2" width="8" height="8" rx="2" />
                <rect x="2.2" y="13.8" width="8" height="8" rx="2" />
              </g>
              <circle cx="17.8" cy="17.8" r="3.6" fill="currentColor" />
            </svg>
          </div>
          <div class="min-w-0 leading-tight">
            <div class="whitespace-nowrap text-sm font-semibold text-slate-900">Arranger View</div>
            <p class="whitespace-nowrap text-[11px] leading-snug text-slate-500">
              What is deployed, and what happened to it
            </p>
          </div>
        </RouterLink>

        <div class="flex min-w-0 flex-1 items-center justify-end gap-3">
          <div class="-mx-1 -my-1 flex min-w-0 items-center gap-3 overflow-x-auto px-1 py-1">
          <button
            type="button"
            class="hidden items-center gap-2 rounded-xl border border-slate-200 bg-slate-50/80 px-3 py-2 text-sm text-slate-500 shadow-inner transition hover:bg-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-sky-400 lg:flex"
            title="Search tenants, environments, services"
            @click="isSearchOpen = true"
          >
            <span>Search</span>
            <kbd class="rounded-md border border-slate-200 bg-white px-2 py-1 text-[10px] font-semibold text-slate-500">⌘K</kbd>
          </button>
          <button
            type="button"
            class="btn-secondary gap-1.5 text-xs disabled:cursor-wait disabled:opacity-60"
            :disabled="refreshing"
            title="Refresh this page"
            @click="refreshNow"
          >
            <svg
              class="h-3.5 w-3.5"
              :class="refreshing ? 'animate-spin motion-reduce:[animation-duration:3s]' : ''"
              viewBox="0 0 20 20"
              fill="currentColor"
              aria-hidden="true"
            >
              <path
                fill-rule="evenodd"
                d="M15.312 11.424a5.5 5.5 0 01-9.201 2.466l-.312-.311V15.5a.75.75 0 01-1.5 0v-4.25a.75.75 0 01.75-.75h4.25a.75.75 0 010 1.5H6.232l.313.311a4 4 0 006.692-1.793.75.75 0 111.413.498zM4.688 8.576a5.5 5.5 0 019.201-2.466l.312.311V4.5a.75.75 0 011.5 0v4.25a.75.75 0 01-.75.75h-4.25a.75.75 0 010-1.5h2.068l-.313-.311a4 4 0 00-6.692 1.793.75.75 0 11-1.413-.498z"
                clip-rule="evenodd"
              />
            </svg>
            Refresh
          </button>
          <div class="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
            <RouterLink
              :to="{ name: 'operations' }"
              class="rounded-md px-3 py-1.5 transition"
              :class="isJournal ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              title="Operations of infrastructure and the CLI runs behind them"
            >
              {{ LABELS.journal }}
            </RouterLink>
            <RouterLink
              :to="{ name: 'catalog' }"
              class="rounded-md px-3 py-1.5 transition"
              :class="isCatalog ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              title="Services, stacks, tenants, secrets, versions, Ceph: the live catalog"
            >
              {{ LABELS.catalog }}
            </RouterLink>
            <RouterLink
              v-if="showCnpgTopology"
              :to="{ name: 'cnpg-topology' }"
              class="whitespace-nowrap rounded-md px-3 py-1.5 transition"
              :class="$route.name === 'cnpg-topology' ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
            >
              Release Board
            </RouterLink>
            <RouterLink
              :to="{ name: 'stats' }"
              class="rounded-md px-3 py-1.5 transition"
              :class="isStats ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              title="How much the estate deploys and grows over time"
            >
              {{ LABELS.statistics }}
            </RouterLink>
            <RouterLink
              :to="{ name: 'findings' }"
              class="rounded-md px-3 py-1.5 transition"
              :class="isFindings ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              :title="findingsTitle"
            >
              {{ LABELS.findings }}
              <span
                v-if="findingsTotal"
                class="ml-1 rounded-full bg-slate-200 px-1.5 py-0.5 text-[10px] tabular-nums text-slate-700"
              >
                {{ findingsTotal }}
              </span>
            </RouterLink>
          </div>
          </div>
          <button
            type="button"
            class="btn-secondary h-8 w-8 shrink-0 !rounded-full !p-0"
            :aria-pressed="theme === 'dark'"
            :aria-label="themeLabel"
            :title="themeLabel"
            @click="toggleTheme"
          >
            <svg v-if="theme === 'dark'" class="h-4 w-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
              <path d="M10 2a.75.75 0 01.75.75v1.5a.75.75 0 01-1.5 0v-1.5A.75.75 0 0110 2zm0 13a.75.75 0 01.75.75v1.5a.75.75 0 01-1.5 0v-1.5A.75.75 0 0110 15zm8-5a.75.75 0 01-.75.75h-1.5a.75.75 0 010-1.5h1.5A.75.75 0 0118 10zM5 10a.75.75 0 01-.75.75h-1.5a.75.75 0 010-1.5h1.5A.75.75 0 015 10zm9.07-4.07a.75.75 0 010 1.06.75.75 0 01-1.06 0l-1.06-1.06a.75.75 0 111.06-1.06l1.06 1.06zM7.05 12.95a.75.75 0 010 1.06l-1.06 1.06a.75.75 0 11-1.06-1.06l1.06-1.06a.75.75 0 011.06 0zm7.02 2.12a.75.75 0 01-1.06 0l-1.06-1.06a.75.75 0 111.06-1.06l1.06 1.06a.75.75 0 010 1.06zM7.05 7.05a.75.75 0 01-1.06 0L4.93 5.99a.75.75 0 011.06-1.06l1.06 1.06a.75.75 0 010 1.06zM10 6.5a3.5 3.5 0 100 7 3.5 3.5 0 000-7z" />
            </svg>
            <svg v-else class="h-4 w-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
              <path fill-rule="evenodd" d="M7.455 2.004a.75.75 0 01.26.77 7 7 0 009.958 7.967.75.75 0 011.067.853A8.5 8.5 0 116.647 1.921a.75.75 0 01.808.083z" clip-rule="evenodd" />
            </svg>
          </button>
          <div v-if="session" ref="accountMenuEl" class="relative shrink-0">
            <button
              type="button"
              class="flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold uppercase text-white outline-none ring-2 ring-offset-2 ring-offset-white transition hover:ring-slate-300"
              :class="[sessionColor, accountMenuOpen ? 'ring-blue-500' : 'ring-transparent']"
              :aria-expanded="accountMenuOpen"
              aria-haspopup="menu"
              :aria-label="`Signed in as ${session.name}`"
              :title="session.title"
              @click="toggleAccount"
            >
              {{ sessionInitial }}
            </button>
            <div
              v-if="accountMenuOpen"
              class="absolute right-0 z-50 mt-2 w-56 overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg"
              role="menu"
            >
              <div class="border-b border-slate-100 px-3 py-2.5">
                <div class="truncate text-sm font-semibold text-slate-900">{{ session.name }}</div>
                <div
                  v-if="session.title !== session.name"
                  class="truncate text-xs text-slate-500"
                >
                  {{ session.title }}
                </div>
              </div>
              <a
                :href="signOutHref"
                class="block px-3 py-2 text-sm text-slate-700 hover:bg-slate-100"
                role="menuitem"
              >
                Sign out
              </a>
            </div>
          </div>
          <div v-if="taskRunnerEnabled" ref="moreMenuEl" class="relative -mr-3 shrink-0 lg:-mr-7">
            <button
              type="button"
              class="flex h-8 w-8 items-center justify-center rounded-full outline-none transition"
              :class="isTaskRunner || moreMenuOpen ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-100'"
              :aria-expanded="moreMenuOpen"
              aria-haspopup="menu"
              aria-label="More"
              :title="moreTitle"
              @click="toggleMore"
            >
              <svg class="h-4 w-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden="true">
                <path d="M10 3a1.5 1.5 0 110 3 1.5 1.5 0 010-3zM10 8.5a1.5 1.5 0 110 3 1.5 1.5 0 010-3zM11.5 15.5a1.5 1.5 0 10-3 0 1.5 1.5 0 003 0z" />
              </svg>
            </button>
            <div
              v-if="moreMenuOpen"
              class="absolute right-0 z-50 mt-2 w-44 overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg"
              role="menu"
            >
              <RouterLink
                v-for="item in MORE_ITEMS"
                :key="item.label"
                :to="item.to"
                class="block px-3 py-2 text-sm"
                :class="route.name === item.to.name ? 'bg-blue-50 font-semibold text-blue-800' : 'text-slate-700 hover:bg-slate-100'"
                role="menuitem"
                :title="item.detail"
                @click="moreMenuOpen = false"
              >
                {{ item.label }}
              </RouterLink>
            </div>
          </div>
        </div>
      </div>
    </header>

    <GlobalSearchOverlay v-if="isSearchOpen" @close="isSearchOpen = false" />

    <div class="flex min-h-0 flex-1 overflow-hidden">
      <aside
        class="relative flex h-full min-h-0 flex-shrink-0 flex-col border-r border-slate-200 bg-white/95"
        :class="resizing ? 'select-none' : ''"
        :style="{ width: `${sidebarWidth}px` }"
      >
        <div class="min-h-0 flex-1 overflow-hidden">
          <EnvSidebar />
        </div>
        <div
          class="absolute inset-y-0 right-0 z-10 w-1.5 cursor-col-resize hover:bg-blue-200"
          :class="resizing ? 'bg-blue-300' : ''"
          role="separator"
          aria-orientation="vertical"
          aria-label="Resize sidebar"
          tabindex="0"
          :aria-valuenow="sidebarWidth"
          :aria-valuemin="SIDEBAR_MIN"
          :aria-valuemax="SIDEBAR_MAX"
          @keydown.left.prevent="nudgeSidebar(-SIDEBAR_STEP)"
          @keydown.right.prevent="nudgeSidebar(SIDEBAR_STEP)"
          @pointerdown="startResize"
          @dblclick="resetSidebar"
        />
      </aside>
      <main
        id="main-content"
        tabindex="-1"
        ref="mainEl"
        class="custom-scrollbar min-h-0 min-w-0 flex-1 overflow-y-auto"
        @scroll.passive="onMainScroll"
      >
        <RouterView />
      </main>
    </div>

    <footer class="shrink-0 border-t border-slate-200 bg-slate-50 px-4 py-1.5 lg:px-8">
      <div class="flex min-w-0 items-center gap-4">
        <Transition name="fade" mode="out-in">
          <p
            :key="aphorism"
            class="min-w-0 flex-1 truncate text-[11px] italic leading-snug text-slate-400"
            :title="aphorism"
          >
            {{ aphorism }}
          </p>
        </Transition>
        <span
          v-if="store.syncMeta"
          class="hidden shrink-0 items-center gap-2 text-[10px] font-medium tabular-nums text-slate-500 sm:inline-flex"
          title="Catalog sync"
        >
          <span
            class="rounded-full px-1.5 py-0.5 text-[10px] font-semibold"
            :class="syncBadge.class"
            :title="syncBadge.title"
          >
            {{ syncBadge.label }}
          </span>
          {{ store.syncMeta.service_count }} services · {{ shortSha }} · {{ syncAge }}
        </span>
        <span class="shrink-0 text-[10px] font-medium tabular-nums text-slate-400" :title="imageTitle">
          {{ viewLine }}<template v-if="apiLine"> · {{ apiLine }}</template>
        </span>
      </div>
    </footer>
  </div>
</template>

<script setup>
import { LABELS } from "@/utils/labels";
import { computed, onMounted, onUnmounted, provide, ref, watch } from "vue";
import { RouterLink, RouterView, useRoute } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import { randomAphorism } from "@/data/aphorisms";
import { relativeTime, shortGitRef } from "@/utils/format";
import { parseOpsDays, parseServiceStandScope } from "@/utils/opsDays";
import { parseOpsStatusFilter } from "@/utils/opsFilters";
import { parseStackPageScope } from "@/utils/stackPage";
import { findingsAttention, findingsAttentionTitle, redServicesOnStands } from "@/utils/redPairs";
import {
  APHORISM_SECONDS,
  KEYCLOAK_AUTH,
  REFRESH_SECONDS,
  SYNC_STALE_MINUTES,
  experimentEnabled,
} from "@/utils/runtimeConfig";
import EnvSidebar from "@/components/EnvSidebar.vue";
import GlobalSearchOverlay from "@/components/GlobalSearchOverlay.vue";
import { refreshIntervalMs, statsPollDue } from "@/utils/liveFeeds";
import { STAND_CHANGE_REFRESH_MS, standRefreshEnvName } from "@/utils/standChange";
import { staleStackLamp } from "@/utils/stackChange";
import { loadSession, logoutHref, profileColor } from "@/utils/session";
import { applyTheme, nextTheme, readTheme, saveTheme } from "@/utils/theme";

const STALE_AFTER_MS = SYNC_STALE_MINUTES * 60 * 1000;
const APHORISM_MS = APHORISM_SECONDS * 1000;
const SIDEBAR_MIN = 200;
const SIDEBAR_MAX = 480;
const SIDEBAR_DEFAULT = 256;
const SIDEBAR_STEP = 16;
const SIDEBAR_KEY = "arranger-view.sidebar-width";

let refreshTimer = null;
let aphorismTimer = null;

const store = useCatalogStore();
const route = useRoute();
const showCnpgTopology = experimentEnabled("cnpg-topology");
const hasScrolled = ref(false);
const isSearchOpen = ref(false);
const aphorism = ref(randomAphorism());
const refreshing = ref(false);
const polling = ref(false);
const sidebarWidth = ref(readSidebarWidth());
const resizing = ref(false);
const mainEl = ref(null);
const theme = ref(readTheme());
const themeLabel = computed(() =>
  theme.value === "dark" ? "Switch to light theme" : "Switch to dark theme"
);
const session = ref(null);
const accountMenuOpen = ref(false);
const accountMenuEl = ref(null);
const moreMenuOpen = ref(false);
const moreMenuEl = ref(null);
const MORE_ITEMS = [
  {
    label: LABELS.taskRunner,
    to: { name: "task-runner" },
    detail: "Read-only control plane: its tasks and the nightly drift schedule.",
  },
];
const moreTitle = computed(() => MORE_ITEMS.map((item) => item.label).join(", "));
const sessionInitial = computed(() =>
  (session.value?.name || "?").trim().charAt(0).toUpperCase()
);
const sessionColor = computed(() => profileColor(session.value?.name));
const signOutHref = KEYCLOAK_AUTH ? logoutHref({ origin: window.location.origin }) : "";

const isMock = computed(() => store.health?.mode !== "live");
const isJournal = computed(() =>
  ["operations", "audit", "environment", "service", "service-in-env"].includes(route.name)
);
const isFindings = computed(() => route.name === "findings");
const isTaskRunner = computed(
  () => route.name === "task-runner" || route.name === "operator-task"
);
const isStats = computed(() => route.name === "stats");
const isCatalog = computed(() => route.name === "catalog");
const taskRunnerEnabled = experimentEnabled("task-runner");
const findings = computed(() =>
  findingsAttention({
    driftRows: store.driftFindings,
    stacks: store.terraformStacks,
    redServices: redServicesOnStands(store.redServices, store.liveK8sStateByEnv),
    redTests: store.redTests,
    lampOnly: store.lampOnlyStands,
    ansible: store.ansibleInventories,
  })
);
const findingsTotal = computed(() => findings.value.total);
const findingsTitle = computed(() => {
  const lead = "Nightly terraform scan, and what is still failing";
  const detail = findingsAttentionTitle(findings.value);
  return detail ? `${lead}. ${detail}` : lead;
});
const uiGitSha = import.meta.env.VITE_GIT_SHA || "unknown";
const uiShortSha = shortGitRef(uiGitSha) || uiGitSha;
const uiVersion = import.meta.env.VITE_APP_VERSION || "unknown";
const uiVersionDate = import.meta.env.VITE_APP_VERSION_DATE || "unknown";
const viewLine = ["view", uiVersion, `(${uiVersionDate})`, uiShortSha].join(" ");
const apiVersion = computed(() => store.health?.version || "");
const apiGitSha = computed(() => store.health?.git_sha || "");
const apiLine = computed(() => {
  if (isMock.value) return "";
  const sha = apiGitSha.value ? shortGitRef(apiGitSha.value) || apiGitSha.value : "";
  const parts = ["api"];
  if (apiVersion.value) parts.push(apiVersion.value);
  if (sha) parts.push(sha);
  return parts.length > 1 ? parts.join(" ") : "";
});
const imageTitle = computed(() => {
  const view = `Arranger View (this page) ${uiVersion}, released ${uiVersionDate}, ${uiGitSha}`;
  if (isMock.value || (!apiVersion.value && !apiGitSha.value)) return view;
  const apiBits = ["API (arranger-view-api)"];
  if (apiVersion.value) apiBits.push(apiVersion.value);
  if (apiGitSha.value) apiBits.push(apiGitSha.value);
  return `${view}\n${apiBits.join(" ")}`;
});

const shortSha = computed(() => {
  const sha = store.syncMeta?.arranger_git_sha || "";
  return sha ? sha.slice(0, 7) : "—";
});

const syncAge = computed(() => relativeTime(store.syncMeta?.synced_at));

const isStale = computed(() => {
  const at = store.syncMeta?.synced_at;
  if (!at) return true;
  return Date.now() - Date.parse(at) > STALE_AFTER_MS;
});

const syncBadge = computed(() => {
  if (isMock.value) {
    return { label: "Mock", class: "bg-amber-50 text-amber-700", title: "Serving bundled fake data" };
  }
  if (store.errors.live) {
    return {
      label: "Offline",
      class: "bg-rose-50 text-rose-700",
      title: `Last refresh failed: ${store.errors.live}`,
    };
  }
  if (isStale.value) {
    return {
      label: "Stale",
      class: "bg-amber-50 text-amber-700",
      title: `Catalog last synced ${syncAge.value}`,
    };
  }
  return { label: "Live", class: "bg-emerald-50 text-emerald-700", title: "Refreshed just now" };
});

/**
 * Refresh on a fixed interval so a deploy started elsewhere shows up without
 * anyone reaching for F5. Only the page in front of the reader is refreshed on
 * top of the shared feed — an environment nobody is looking at can wait.
 */
async function refreshPage(force = false) {
  await store.refreshLive({ page: route.name, force });

  if (route.name === "environment") {
    await store.loadEnvironment(route.params.envName, {
      silent: true,
      days: parseOpsDays(route.query.days),
      ops: false,
    });
    await store.reloadEnvironmentFeed({ silent: true });
  } else if (route.name === "service" || route.name === "service-in-env") {
    await store.selectService(route.params.serviceName, {
      silent: true,
      days: parseOpsDays(route.query.days),
      status: parseOpsStatusFilter(route.query.status),
      serviceOn:
        route.params.envName && parseServiceStandScope(route.query) === "stand"
          ? route.params.envName
          : null,
    });
    if (route.params.envName) {
      await store.ensureEnvironmentLoaded(route.params.envName, { silent: true });
    }
  } else if (route.name === "stack") {
    await store.selectStack(route.params.tenant, route.params.stackId, {
      silent: true,
      days: parseOpsDays(route.query.days),
      scope: parseStackPageScope(route.query.scope),
      status: parseOpsStatusFilter(route.query.status),
    });
    // The run list is read after the stack list, so it can already show a run
    // finished that the lamp still calls running. Read the stack list again now.
    const current = store.terraformStacks.find((row) => row.id === route.params.stackId);
    if (staleStackLamp(current, route.params.tenant, store.stackOperations)) {
      await store.refreshStacks();
    }
  } else if (route.name === "tenant-stacks") {
    await store.selectStackTenant(route.params.tenant, {
      silent: true,
      days: parseOpsDays(route.query.days),
      status: parseOpsStatusFilter(route.query.status),
    });
  } else if (route.name === "stats" || route.name === "catalog") {
    // The statistics are heavy and move slowly: the slow round reads them, not every tick.
    if (statsPollDue({ loadedAt: store.statsLoadedAt, force })) {
      await store.loadStats(store.statsDays, { silent: true });
    }
    if (store.snapshotPlacementsLoaded) {
      await store.loadSnapshotPlacements({ silent: true });
    }
  } else if (route.name === "operations") {
    await store.loadOperationsPage({ silent: true });
  } else if (route.name === "audit") {
    await store.loadAuditPage({ silent: true });
  } else if (route.name === "task-runner") {
    await store.loadTaskMonitor({ silent: true });
  } else if (route.name === "operator-task") {
    await store.loadLinkedTask(route.params.taskId);
  }
}

async function refreshNow() {
  if (refreshing.value) return;
  refreshing.value = true;
  try {
    await refreshPage(true);
  } finally {
    refreshing.value = false;
  }
}

async function poll() {
  if (document.hidden || polling.value) return;
  polling.value = true;
  try {
    await refreshPage(false);
  } finally {
    polling.value = false;
  }
}

function armPoll() {
  window.clearInterval(refreshTimer);
  refreshTimer = window.setInterval(poll, refreshIntervalMs(route.name, REFRESH_SECONDS));
}

/**
 * On the stand page, while a change runs there, the stand list is re-read on
 * a shorter timer than the page poll. One request, and only while it is needed.
 */
let standTimer = null;
let standBusy = false;
async function standTick() {
  if (document.hidden || standBusy) return;
  const envName = standRefreshEnvName(route.name, route.params.envName, store.environments);
  if (!envName) return;
  standBusy = true;
  try {
    await store.refreshEnvironments();
  } finally {
    standBusy = false;
  }
}

/** Other pages do not poll the tiles, so they are old by the time you come back. */
watch(
  () => route.name,
  (name, previous) => {
    if (name === "operations" && previous) store.loadPulse().catch(() => {});
    if (previous) armPoll();
  }
);

/** A tab that comes back from the background is showing stale data by then. */
function onVisibility() {
  if (!document.hidden) poll();
}

function onMainScroll() {
  const scrolled = (mainEl.value?.scrollTop || 0) > 4;
  if (scrolled !== hasScrolled.value) hasScrolled.value = scrolled;
}

provide("openSearch", () => {
  isSearchOpen.value = true;
});

function toggleAccount() {
  accountMenuOpen.value = !accountMenuOpen.value;
  if (accountMenuOpen.value) moreMenuOpen.value = false;
}

function toggleMore() {
  moreMenuOpen.value = !moreMenuOpen.value;
  if (moreMenuOpen.value) accountMenuOpen.value = false;
}

function onKey(e) {
  if (e.key === "Escape" && (accountMenuOpen.value || moreMenuOpen.value)) {
    accountMenuOpen.value = false;
    moreMenuOpen.value = false;
    return;
  }
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    isSearchOpen.value = true;
  }
}

function onDocumentClick(event) {
  if (accountMenuOpen.value && !accountMenuEl.value?.contains(event.target)) {
    accountMenuOpen.value = false;
  }
  if (moreMenuOpen.value && !moreMenuEl.value?.contains(event.target)) {
    moreMenuOpen.value = false;
  }
}

function toggleTheme() {
  theme.value = nextTheme(theme.value);
  applyTheme(theme.value);
  saveTheme(theme.value);
}

function clampSidebar(width) {
  return Math.min(SIDEBAR_MAX, Math.max(SIDEBAR_MIN, width));
}

function readSidebarWidth() {
  try {
    const stored = localStorage.getItem(SIDEBAR_KEY);
    if (stored == null || stored === "") return SIDEBAR_DEFAULT;
    const raw = Number(stored);
    if (Number.isFinite(raw)) return clampSidebar(raw);
  } catch {
    /* private mode */
  }
  return SIDEBAR_DEFAULT;
}

function saveSidebarWidth() {
  try {
    localStorage.setItem(SIDEBAR_KEY, String(sidebarWidth.value));
  } catch {
    /* private mode */
  }
}

function startResize(event) {
  event.preventDefault();
  resizing.value = true;
  const originX = event.clientX;
  const originW = sidebarWidth.value;

  const onMove = (moveEvent) => {
    sidebarWidth.value = clampSidebar(originW + (moveEvent.clientX - originX));
  };
  const onUp = () => {
    resizing.value = false;
    saveSidebarWidth();
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
  };
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
}

function nudgeSidebar(delta) {
  sidebarWidth.value = clampSidebar(sidebarWidth.value + delta);
  saveSidebarWidth();
}

function resetSidebar() {
  sidebarWidth.value = SIDEBAR_DEFAULT;
  saveSidebarWidth();
}

onMounted(() => {
  if (KEYCLOAK_AUTH) {
    loadSession().then((loaded) => {
      session.value = loaded;
    });
  }
  window.addEventListener("keydown", onKey);
  document.addEventListener("click", onDocumentClick);
  document.addEventListener("visibilitychange", onVisibility);
  armPoll();
  standTimer = window.setInterval(standTick, STAND_CHANGE_REFRESH_MS);
  aphorismTimer = window.setInterval(() => {
    if (!document.hidden) aphorism.value = randomAphorism(aphorism.value);
  }, APHORISM_MS);
});

onUnmounted(() => {
  window.removeEventListener("keydown", onKey);
  document.removeEventListener("click", onDocumentClick);
  document.removeEventListener("visibilitychange", onVisibility);
  window.clearInterval(refreshTimer);
  window.clearInterval(standTimer);
  window.clearInterval(aphorismTimer);
});
</script>
