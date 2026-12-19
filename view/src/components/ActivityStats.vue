<template>
  <div class="space-y-6">
        <section class="card overflow-hidden">
          <div class="grid lg:grid-cols-[minmax(0,2fr)_minmax(15rem,0.7fr)] lg:gap-4">
            <div class="flex items-center justify-between gap-6 px-5 py-5">
            <div class="min-w-0 space-y-5">
              <RouterLink
                v-for="cell in mutatingColumn"
                :key="cell.key"
                :to="cell.to"
                class="-m-2 block rounded-lg p-2 transition hover:bg-slate-100"
                :title="cell.title"
              >
                <div class="text-[10px] uppercase tracking-wider text-slate-400">{{ cell.label }}</div>
                <div class="mt-1 text-3xl font-semibold tabular-nums tracking-tight" :class="cell.valueClass">
                  <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="cell.value" />
                </div>
                <p class="mt-1 text-[11px] text-slate-500">{{ cell.hint }}</p>
              </RouterLink>
            </div>

            <div
              class="flex shrink-0 flex-col items-center"
              title="Share of mutating operations that succeeded. Read-only work is not included."
            >
              <div class="relative h-28 w-28">
                <svg viewBox="0 0 42 42" class="h-full w-full -rotate-90" aria-hidden="true">
                  <circle cx="21" cy="21" r="15.9" fill="none" stroke="currentColor" stroke-width="4" class="text-slate-200" />
                  <circle
                    cx="21"
                    cy="21"
                    r="15.9"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="4"
                    stroke-linecap="round"
                    pathLength="100"
                    :stroke-dasharray="statsReady ? `${successRate} ${100 - successRate}` : '0 100'"
                    class="text-emerald-500"
                  />
                </svg>
                <div class="absolute inset-0 flex items-center justify-center">
                  <span class="text-xl font-semibold tabular-nums text-slate-900">
                    <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="successRateLabel" />
                  </span>
                </div>
              </div>
              <span class="mt-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">mutating</span>
              <span class="text-[10px] uppercase tracking-wider text-slate-400">success rate</span>
            </div>
            </div>

            <div class="space-y-5 px-5 py-5">
              <RouterLink
                v-for="cell in readOnlyColumn"
                :key="cell.key"
                :to="cell.to"
                class="-m-2 block rounded-lg p-2 transition hover:bg-slate-100"
                :title="cell.title"
              >
                <div class="text-[10px] uppercase tracking-wider text-slate-400">{{ cell.label }}</div>
                <div class="mt-1 text-3xl font-semibold tabular-nums tracking-tight" :class="cell.valueClass">
                  <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="cell.value" />
                </div>
                <p class="mt-1 text-[11px] text-slate-500">{{ cell.hint }}</p>
              </RouterLink>
            </div>
          </div>
        </section>

        <div class="grid gap-4">
          <section class="card px-5 py-5">
            <div class="flex flex-wrap items-baseline justify-between gap-3">
              <div>
                <h2 class="text-sm font-semibold text-slate-800">Where success came from <InfoTip class="ml-1">Finished mutating operations; read-only operations are excluded.</InfoTip></h2>
              </div>
              <span class="text-xs text-slate-400">
                <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="successfulPerDay" /> per day
              </span>
            </div>
            <div class="mt-4 space-y-1">
              <component
                :is="row.kind ? RouterLink : 'div'"
                v-for="row in successBreakdown"
                :key="row.key"
                :to="row.kind ? opsFeedTo('succeededMutating', row.kind) : undefined"
                class="grid grid-cols-[6.5rem_3.5rem_1fr] items-center gap-3 rounded-lg px-2 py-1.5 text-xs"
                :class="row.kind ? '-mx-2 transition hover:bg-slate-100' : ''"
                :title="row.kind ? `${row.label} succeeded in the last ${store.statsDays} days` : undefined"
              >
                <span class="font-medium text-slate-700">{{ row.label }}</span>
                <span class="text-right font-semibold tabular-nums text-slate-700">
                  <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="row.operations" />
                </span>
                <div class="h-2 overflow-hidden rounded-full bg-slate-100">
                  <div class="h-full rounded-full" :class="row.color" :style="{ width: `${row.share}%` }" />
                </div>
              </component>
            </div>
            <p v-if="testRuns.total" class="mt-3 text-xs text-slate-500">
              {{ testRuns.succeeded }} of {{ testRuns.total }} test
              {{ testRuns.total === 1 ? "run" : "runs" }} succeeded
            </p>
          </section>
        </div>

        <section class="card px-5 py-5">
          <div class="flex flex-wrap items-baseline justify-between gap-3">
            <h2 class="text-sm font-semibold text-slate-800">Drift scan per day <InfoTip class="ml-1">{{ driftCaption }}</InfoTip></h2>
            <span class="text-[11px] text-slate-400">{{ driftScanLabel }}</span>
          </div>

          <p v-if="store.errors.driftStats" class="mt-3 text-sm text-red-700">
            {{ store.errors.driftStats }}
          </p>

          <template v-else-if="driftPoints.length">
            <div class="mt-3 flex flex-wrap gap-3 text-[11px] text-slate-500">
              <span v-for="s in DRIFT_SERIES" :key="s.key" class="inline-flex items-center gap-1.5">
                <span class="h-2 w-2 rounded-sm" :class="s.color" />
                {{ s.label }}
              </span>
              <span class="inline-flex items-center gap-1.5">
                <span class="h-2 w-2 rounded-sm bg-rose-500" />
                no scan
              </span>
            </div>

            <StackedBarChart class="mt-4" :points="driftPoints" :series="DRIFT_SERIES">
              <!-- One cell per day under the bars: an empty column is a fleet that
                   came back with nothing to say, a rose cell is a night nobody scanned. -->
              <div class="mt-2 flex gap-[3px]">
                <div
                  v-for="night in driftNights"
                  :key="night.day"
                  class="h-1.5 flex-1 rounded-sm"
                  :class="night.ran ? 'bg-slate-200' : 'bg-rose-500'"
                  :title="night.title"
                />
              </div>
            </StackedBarChart>

            <p class="text-caption mt-3">{{ driftLatestCaption }}</p>
          </template>

          <p v-else class="py-6 text-center text-xs text-slate-400">
            No drift history in this window.
          </p>
        </section>

        <section class="card px-5 py-5">
          <div class="flex flex-wrap items-baseline justify-between gap-3">
            <h2 class="text-sm font-semibold text-slate-800">Findings per day <InfoTip class="ml-1">How many failed that day, not how many are still red. {{ findingsCaption }}</InfoTip></h2>
            <span class="text-[11px] text-slate-400">{{ driftScanLabel }}</span>
          </div>

          <p v-if="store.errors.driftStats" class="mt-3 text-sm text-red-700">
            {{ store.errors.driftStats }}
          </p>

          <template v-else-if="findingPoints.length">
            <div class="mt-3 flex flex-wrap gap-3 text-[11px] text-slate-500">
              <span v-for="s in FINDINGS_SERIES" :key="s.key" class="inline-flex items-center gap-1.5">
                <span class="h-2 w-2 rounded-sm" :class="s.color" />
                {{ s.label }}
              </span>
              <span class="inline-flex items-center gap-1.5">
                <span class="h-2 w-2 rounded-sm bg-rose-500" />
                no scan
              </span>
            </div>

            <StackedBarChart
              class="mt-4"
              :points="findingPoints"
              :series="FINDINGS_SERIES"
              grouped
            >
              <!-- Same nights as the fleet chart: rose is a night nobody scanned.
                   Failed terraform / kubernetes / tests that day still draw. -->
              <div class="mt-2 flex gap-[3px]">
                <div
                  v-for="night in driftNights"
                  :key="night.day"
                  class="h-1.5 flex-1 rounded-sm"
                  :class="night.ran ? 'bg-slate-200' : 'bg-rose-500'"
                  :title="night.title"
                />
              </div>
            </StackedBarChart>

            <p class="text-caption mt-3">{{ findingsLatestCaption }}</p>
          </template>

          <p v-else class="py-6 text-center text-xs text-slate-400">
            No drift history in this window.
          </p>
        </section>

        <section class="card px-5 py-5">
          <div class="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 class="text-sm font-semibold text-slate-800">Manual operations <InfoTip class="ml-1">One finished infra-tasks mutate attempt. Read and dry-run are not included.</InfoTip></h2>
            </div>
            <dl class="flex flex-wrap gap-6 text-right">
              <div>
                <dt class="text-[10px] uppercase tracking-wider text-slate-400">Succeeded</dt>
                <dd class="text-2xl font-semibold tabular-nums text-slate-900">
                  <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="manualSummary.succeeded" />
                </dd>
              </div>
              <div>
                <dt class="text-[10px] uppercase tracking-wider text-slate-400">Jira tasks</dt>
                <dd class="text-2xl font-semibold tabular-nums text-slate-900">
                  <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="manualSummary.tasks" />
                </dd>
              </div>
              <div>
                <dt class="text-[10px] uppercase tracking-wider text-slate-400">Closed tasks</dt>
                <dd class="text-2xl font-semibold tabular-nums text-emerald-700">
                  <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="manualSummary.closedTasks" />
                </dd>
              </div>
              <div>
                <dt class="text-[10px] uppercase tracking-wider text-slate-400">Operations</dt>
                <dd class="text-2xl font-semibold tabular-nums text-slate-900">
                  <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="manualSummary.operations" />
                </dd>
              </div>
              <div>
                <dt class="text-[10px] uppercase tracking-wider text-slate-400">Failed</dt>
                <dd class="text-2xl font-semibold tabular-nums" :class="manualSummary.failed ? 'text-red-600' : 'text-slate-400'">
                  <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="manualSummary.failed" />
                </dd>
              </div>
              <div>
                <dt class="text-[10px] uppercase tracking-wider text-slate-400">Rollbacks</dt>
                <dd class="text-2xl font-semibold tabular-nums text-slate-900">
                  <LoadingValue :loading="statsLoading" :unavailable="statsUnavailable" :value="manualSummary.rollbacks" />
                </dd>
              </div>
            </dl>
          </div>
          <table v-if="manualDomains.length" class="mt-4 w-full text-xs">
            <thead class="text-[10px] uppercase tracking-wider text-slate-400">
              <tr>
                <th class="py-1 text-left font-medium">Domain</th>
                <th class="py-1 text-right font-medium">Operations</th>
                <th class="py-1 text-right font-medium">Failed</th>
                <th class="py-1 text-right font-medium">Rollbacks</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in manualDomains" :key="row.domain" class="border-t border-slate-100">
                <td class="py-1.5 font-medium text-slate-700">{{ row.domain }}</td>
                <td class="py-1.5 text-right tabular-nums">{{ formatCount(row.operations) }}</td>
                <td class="py-1.5 text-right tabular-nums" :class="row.failed ? 'text-red-600' : 'text-slate-400'">{{ formatCount(row.failed) }}</td>
                <td class="py-1.5 text-right tabular-nums">{{ formatCount(row.rollbacks) }}</td>
              </tr>
            </tbody>
          </table>
          <p v-else class="py-6 text-center text-xs text-slate-400">No manual operations in this window.</p>
          <RouterLink
            :to="{ name: 'operations', query: { kind: 'manual', days: String(store.statsDays) } }"
            class="mt-4 inline-flex text-xs font-semibold text-blue-700 hover:text-blue-800"
          >
            View manual tasks →
          </RouterLink>
        </section>

        <section class="card px-5 py-5">
          <div class="flex items-start justify-between gap-4">
            <div class="min-w-0">
              <h2 class="text-sm font-semibold text-slate-800">Operations per day <InfoTip class="ml-1">{{ chartCaption }}</InfoTip></h2>
            </div>
            <div class="inline-flex shrink-0 rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
              <button
                v-for="option in MODES"
                :key="option.id"
                class="rounded-md px-3 py-1.5 transition"
                :class="mode === option.id ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
                @click="mode = option.id"
              >
                {{ option.label }}
              </button>
            </div>
          </div>
          <div class="mt-3 flex flex-wrap gap-3 text-[11px] text-slate-500">
            <span v-for="s in chartSeries" :key="s.key" class="inline-flex items-center gap-1.5">
              <span class="h-2 w-2 rounded-sm" :class="s.color" />
              {{ s.label }}
            </span>
          </div>

          <StackedBarChart class="mt-4" :points="dayPoints" :series="chartSeries" />
        </section>

        <div class="grid gap-4 lg:grid-cols-2">
          <section class="card px-5 py-5">
            <h2 class="text-sm font-semibold text-slate-800">Busiest environments <InfoTip class="ml-1">Kubernetes applies and deletes; terraform names no environment.</InfoTip></h2>
            <table class="mt-3 w-full text-xs">
              <thead class="text-[10px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th class="py-1 text-left font-medium">Environment</th>
                  <th class="py-1 text-right font-medium">Operations</th>
                  <th class="py-1 text-right font-medium">Succeeded</th>
                  <th class="py-1 text-right font-medium">Failed</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in byEnvironment" :key="row.environment" class="border-t border-slate-100">
                  <td class="py-1.5">
                    <RouterLink
                      class="font-medium text-slate-700 hover:text-blue-700"
                      :to="withDays({ name: 'environment', params: { envName: row.environment } }, store.statsDays)"
                    >
                      {{ row.environment }}
                    </RouterLink>
                    <span class="ml-2 text-slate-400">{{ row.tenant }}</span>
                  </td>
                  <td class="py-1.5 text-right tabular-nums">{{ formatCount(row.operations) }}</td>
                  <td
                    class="py-1.5 text-right tabular-nums"
                    :class="row.succeeded ? 'text-emerald-700' : 'text-slate-400'"
                  >
                    {{ row.succeeded }}
                  </td>
                  <td
                    class="py-1.5 text-right tabular-nums"
                    :class="row.failed ? 'text-red-600' : 'text-slate-400'"
                  >
                    {{ row.failed }}
                  </td>
                </tr>
                <tr v-if="otherEnvironments.environments" class="border-t border-slate-100 text-slate-500">
                  <td class="py-1.5">
                    {{ otherEnvironments.environments }} quieter environments
                    <span class="ml-2 text-slate-400">not listed above</span>
                  </td>
                  <td class="py-1.5 text-right tabular-nums">{{ formatCount(otherEnvironments.operations) }}</td>
                  <td
                    class="py-1.5 text-right tabular-nums"
                    :class="otherEnvironments.succeeded ? 'text-emerald-700' : 'text-slate-400'"
                  >
                    {{ otherEnvironments.succeeded }}
                  </td>
                  <td
                    class="py-1.5 text-right tabular-nums"
                    :class="otherEnvironments.failed ? 'text-red-600' : 'text-slate-400'"
                  >
                    {{ otherEnvironments.failed }}
                  </td>
                </tr>
              </tbody>
            </table>
            <p v-if="!byEnvironment.length" class="py-6 text-center text-xs text-slate-400">
              No operations in this window.
            </p>
          </section>

          <section class="card px-5 py-5">
            <h2 class="text-sm font-semibold text-slate-800">By tenant <InfoTip class="ml-1">Deployments resolve their tenant through the environment.</InfoTip></h2>
            <table class="mt-3 w-full text-xs">
              <thead class="text-[10px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th class="py-1 text-left font-medium">Tenant</th>
                  <th class="py-1 text-right font-medium">k8s</th>
                  <th class="py-1 text-right font-medium">Terraform</th>
                  <th class="py-1 text-right font-medium">Builds</th>
                  <th class="py-1 text-right font-medium">Manual</th>
                  <th class="py-1 text-right font-medium">Failed</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in byTenant" :key="row.tenant" class="border-t border-slate-100">
                  <td class="py-1.5">
                    <RouterLink
                      class="font-medium text-slate-700 hover:text-blue-700"
                      :to="tenantOpsTo(row.tenant)"
                      title="Operations of this tenant in the window"
                    >
                      {{ row.tenant }}
                    </RouterLink>
                  </td>
                  <td
                    v-for="kind in TENANT_KIND_COLUMNS"
                    :key="kind.key"
                    class="py-1.5 text-right tabular-nums"
                  >
                    <RouterLink
                      v-if="row[kind.key]"
                      class="hover:text-blue-700 hover:underline"
                      :to="tenantOpsTo(row.tenant, { kind: kind.filter })"
                    >
                      {{ row[kind.key] }}
                    </RouterLink>
                    <span v-else class="text-slate-400">0</span>
                  </td>
                  <td class="py-1.5 text-right tabular-nums">
                    <RouterLink
                      v-if="row.failed"
                      class="text-red-600 hover:underline"
                      :to="tenantOpsTo(row.tenant, { status: 'failed' })"
                    >
                      {{ row.failed }}
                    </RouterLink>
                    <span v-else class="text-slate-400">0</span>
                  </td>
                </tr>
              </tbody>
            </table>
            <p v-if="!byTenant.length" class="py-6 text-center text-xs text-slate-400">
              No operations in this window.
            </p>
          </section>
        </div>

        <section class="card px-5 py-5">
          <h2 class="text-sm font-semibold text-slate-800">Who <InfoTip class="ml-1">Runs and failures by who started them; stand columns where known. {{ initiatorCaption }} Stands and Last come from the disposable-stand report, which counts only deploys on stands, so they are a dash for a name it does not list.</InfoTip></h2>
          <table class="mt-3 w-full text-xs">
            <thead class="text-[10px] uppercase tracking-wider text-slate-400">
              <tr>
                <th class="py-1 text-left font-medium">Initiator</th>
                <th class="py-1 text-right font-medium">Runs</th>
                <th class="py-1 text-right font-medium">Failed</th>
                <th class="py-1 text-right font-medium">Stands</th>
                <th class="py-1 text-right font-medium">Last</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in initiatorTop" :key="row.initiator" class="border-t border-slate-100">
                <td class="py-1.5 font-medium text-slate-700">{{ row.initiator }}</td>
                <td class="py-1.5 text-right tabular-nums">{{ formatCount(row.operations) }}</td>
                <td
                  class="py-1.5 text-right tabular-nums"
                  :class="row.failed ? 'text-red-600' : 'text-slate-400'"
                >
                  {{ row.failed }}
                </td>
                <td class="py-1.5 text-right tabular-nums text-slate-500">
                  {{ row.stands == null ? "—" : formatCount(row.stands) }}
                </td>
                <td class="py-1.5 text-right text-slate-400" :title="formatTime(row.last_at)">
                  {{ row.last_at ? relativeTime(row.last_at) : "—" }}
                </td>
              </tr>
              <tr
                v-if="initiatorOther.initiators"
                class="border-t border-slate-100 text-slate-500"
              >
                <td class="py-1.5">
                  {{ initiatorOther.initiators }} quieter
                  {{ initiatorOther.initiators === 1 ? "initiator" : "initiators" }}
                  <span class="ml-2 text-slate-400">not listed above</span>
                </td>
                <td class="py-1.5 text-right tabular-nums">{{ formatCount(initiatorOther.operations) }}</td>
                <td
                  class="py-1.5 text-right tabular-nums"
                  :class="initiatorOther.failed ? 'text-red-600' : 'text-slate-400'"
                >
                  {{ initiatorOther.failed }}
                </td>
                <td colspan="2"></td>
              </tr>
              <tr
                v-if="initiatorPipelines.operations"
                class="border-t border-slate-100 text-slate-500"
              >
                <td class="py-1.5">
                  Pipelines
                  <span class="ml-2 text-slate-400">CodeBuild / gitlab-ci</span>
                </td>
                <td class="py-1.5 text-right tabular-nums">{{ formatCount(initiatorPipelines.operations) }}</td>
                <td
                  class="py-1.5 text-right tabular-nums"
                  :class="initiatorPipelines.failed ? 'text-red-600' : 'text-slate-400'"
                >
                  {{ initiatorPipelines.failed }}
                </td>
                <td colspan="2"></td>
              </tr>
              <tr
                v-if="initiatorUnknown.operations"
                class="border-t border-slate-100 text-slate-500"
              >
                <td class="py-1.5">
                  Unknown
                  <span class="ml-2 text-slate-400">no initiator on the event</span>
                </td>
                <td class="py-1.5 text-right tabular-nums">{{ formatCount(initiatorUnknown.operations) }}</td>
                <td class="py-1.5 text-right tabular-nums text-slate-400">
                  {{ initiatorUnknown.failed == null ? "—" : initiatorUnknown.failed }}
                </td>
                <td colspan="2"></td>
              </tr>
              <tr
                v-if="initiatorTotal.operations"
                class="border-t border-slate-200 font-medium text-slate-800"
              >
                <td class="py-1.5">Total</td>
                <td class="py-1.5 text-right tabular-nums">{{ formatCount(initiatorTotal.operations) }}</td>
                <td
                  class="py-1.5 text-right tabular-nums"
                  :class="initiatorTotal.failed ? 'text-red-600' : 'text-slate-400'"
                >
                  {{ initiatorTotal.failed == null ? "—" : initiatorTotal.failed }}
                </td>
                <td colspan="2"></td>
              </tr>
            </tbody>
          </table>
          <p
            v-if="!initiatorTop.length && !initiatorPipelines.operations && !initiatorUnknown.operations"
            class="py-6 text-center text-xs text-slate-400"
          >
            No applies, deletes, deploys, or builds in this window.
          </p>
        </section>

        <div class="grid gap-4 lg:grid-cols-2">
          <section class="card px-5 py-5">
            <h2 class="text-sm font-semibold text-slate-800">Failures <InfoTip class="ml-1">Rejected is a failed release. The rest never changed infrastructure. A diff or a generate that failed is Failed read-only above, not a share of this mix.</InfoTip></h2>
            <div
              v-if="outcomeRows.length"
              class="mt-3 flex h-2 overflow-hidden rounded-full bg-slate-100"
            >
              <div
                v-for="row in outcomeRows"
                :key="row.key"
                class="h-full"
                :class="row.bar"
                :style="{ width: `${row.share}%` }"
                :title="`${row.label}: ${row.operations}`"
              />
            </div>
            <table v-if="outcomeRows.length" class="mt-3 w-full text-xs">
              <thead class="text-[10px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th class="py-1 text-left font-medium">Outcome</th>
                  <th class="py-1 text-right font-medium">Ops</th>
                  <th class="py-1 text-right font-medium">Share</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in outcomeRows" :key="row.key" class="border-t border-slate-100">
                  <td class="py-1.5">
                    <span class="action-pill" :class="row.pill">{{ row.label }}</span>
                  </td>
                  <td class="py-1.5 text-right font-semibold tabular-nums">{{ formatCount(row.operations) }}</td>
                  <td class="py-1.5 text-right tabular-nums text-slate-500">{{ row.shareLabel }}</td>
                </tr>
              </tbody>
            </table>
            <p v-else-if="!readOnlyFailedCount" class="py-6 text-center text-xs text-slate-400">
              Nothing failed in this window.
            </p>
          </section>

          <section class="card px-5 py-5">
            <h2 class="text-sm font-semibold text-slate-800">How long we wait <InfoTip class="ml-1">Bar is p50. Half finish by then, nine in ten by p90.</InfoTip></h2>
            <table class="mt-3 w-full text-xs">
              <thead class="text-[10px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th class="py-1 text-left font-medium">Operation</th>
                  <th class="w-20 py-1 font-medium" />
                  <th class="py-1 text-right font-medium">p50</th>
                  <th class="py-1 text-right font-medium">p90</th>
                  <th class="py-1 text-right font-medium">Slowest</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in durationRows" :key="row.series" class="border-t border-slate-100">
                  <td class="py-1.5">
                    <span class="action-pill" :class="row.pill">{{ row.label }}</span>
                    <span class="ml-1.5 tabular-nums text-slate-400">{{ formatCount(row.operations) }}</span>
                  </td>
                  <td class="py-1.5">
                    <div class="h-1.5 overflow-hidden rounded-full bg-slate-100">
                      <div
                        class="h-full rounded-full bg-slate-400"
                        :style="{ width: `${row.p50Share}%` }"
                      />
                    </div>
                  </td>
                  <td class="py-1.5 text-right font-medium tabular-nums">{{ row.p50 }}</td>
                  <td class="py-1.5 text-right tabular-nums text-slate-500">{{ row.p90 }}</td>
                  <td class="py-1.5 text-right tabular-nums text-slate-400">{{ row.max }}</td>
                </tr>
              </tbody>
            </table>
            <p v-if="!durationRows.length" class="py-6 text-center text-xs text-slate-400">
              No durations recorded in this window.
            </p>
          </section>
        </div>

  </div>
</template>

<script setup>
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import StackedBarChart from "@/components/StackedBarChart.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import { SERIES_STYLE, isPipelineInitiator, formatTime, relativeTime } from "@/utils/format";
import { withDays } from "@/utils/opsDays";
import { findingsLatestLine, toFindingPoints } from "@/utils/driftDaily";
import { READ_ONLY_SERIES, finishCutQuery, mutatingOutcomeRows } from "@/utils/mutatingCounts";
import { formatCount } from "@/utils/formatCount";
import InfoTip from "@/components/InfoTip.vue";
import { standsByInitiator, whoRow } from "@/utils/whoTable";

/** Smoke / ksp / unmarked test runs are one bar, one wait row. */
function foldSeriesKey(key) {
  return String(key).startsWith("test") ? "test" : key;
}

const TYPE_SERIES = [
  { key: "deployment.apply", label: "k8s apply", color: "bg-blue-500" },
  { key: "deployment.delete", label: "k8s delete", color: "bg-slate-400" },
  { key: "deployment.generate", label: "k8s generate", color: "bg-blue-300" },
  { key: "deployment.diff", label: "k8s diff", color: "bg-blue-200" },
  { key: "terraform.deploy", label: "tf deploy", color: "bg-violet-500" },
  { key: "terraform.init", label: "tf init", color: "bg-indigo-200" },
  { key: "terraform.validate", label: "tf validate", color: "bg-indigo-300" },
  { key: "terraform.synth", label: "tf synth", color: "bg-violet-300" },
  { key: "terraform.diff", label: "tf diff", color: "bg-violet-200" },
  { key: "terraform.destroy", label: "tf destroy", color: "bg-rose-400" },
  { key: "build", label: "build", color: "bg-emerald-400" },
  { key: "test", label: "test", color: "bg-amber-400" },
  { key: "manual", label: "manual", color: "bg-orange-500" },
];

const INITIATOR_TOP = 15;

function initiatorName(row) {
  return String(row.initiator || "").trim();
}

function isUnknownInitiator(row) {
  return !initiatorName(row);
}

/** The darker the red, the closer the failure got to changing something. */
const FAILURE_SERIES = [
  { key: "change_failed", label: "validation error", color: "bg-rose-600" },
  { key: "build_failed", label: "build failed", color: "bg-rose-400" },
  { key: "test_failed", label: "test failed", color: "bg-amber-500" },
  { key: "manual_failed", label: "manual failed", color: "bg-orange-500" },
  { key: "task_error", label: "task error", color: "bg-amber-400" },
  { key: "read_only_failed", label: "read-only operation failed", color: "bg-slate-200" },
];

const MODES = [
  { id: "type", label: "By type", series: TYPE_SERIES },
  { id: "failures", label: "Failures", series: FAILURE_SERIES },
];

/**
 * Drift is violet everywhere in this app, never red — red belongs to a failed
 * deploy. A stack the scan could not answer for is a failed job, so it keeps
 * the amber the Failures chart gives a task error. See
 * docs/specs/terraform-drift.md.
 */
const DRIFT_SERIES = [
  { key: "clean", label: "in sync", color: "bg-emerald-400" },
  { key: "drift", label: "changed outside", color: "bg-violet-500" },
  { key: "error", label: "scan failed", color: "bg-amber-400" },
];

/**
 * Violet is the nightly scan. The other three are failed mutating runs
 * that day, from activity — not still-red, which stays on Findings.
 */
const FINDINGS_SERIES = [
  { key: "drift", label: "not in sync", color: "bg-violet-500" },
  { key: "terraform", label: "terraform failed", color: "bg-rose-600" },
  { key: "kubernetes", label: "kubernetes failed", color: "bg-blue-500" },
  { key: "tests", label: "tests failed", color: "bg-amber-400" },
];

/** Worst first: the reader should meet a rejected change before a task error. */
const OUTCOMES = [
  {
    key: "change_failed",
    label: "validation error",
    pill: "action-tf-destroy",
    bar: "bg-rose-600",
    short: "validation",
  },
  {
    key: "build_failed",
    label: "build failed",
    pill: "action-build",
    bar: "bg-rose-400",
    short: "build",
  },
  {
    key: "test_failed",
    label: "test failed",
    pill: "action-test",
    bar: "bg-amber-500",
    short: "test",
  },
  {
    key: "manual_failed",
    label: "manual failed",
    pill: "action-other",
    bar: "bg-orange-500",
    short: "manual",
  },
  {
    key: "other_failed",
    label: "other failed",
    pill: "action-tf-diff",
    bar: "bg-slate-300",
    short: "other",
  },
  {
    key: "task_error",
    label: "task error",
    pill: "action-delete",
    bar: "bg-amber-400",
    short: "task",
  },
  {
    key: "read_only_failed",
    label: "read-only operation failed",
    pill: "action-tf-diff",
    bar: "bg-slate-200",
    short: "diff",
  },
];

const store = useCatalogStore();
const mode = ref("type");

// A window switch keeps the previous answer until the new one lands; showing
// it under the new chip would be the wrong window's numbers.
const statsReady = computed(() => Boolean(store.quality && store.activity) && !store.loading.stats);
const statsUnavailable = computed(() => !store.loading.stats && Boolean(store.errors.stats));
const statsLoading = computed(() => !statsReady.value && !statsUnavailable.value);

// Operation kinds as the activity API names them, in the By tenant column order,
// against the ids the operations feed filters by.
const TENANT_KIND_COLUMNS = [
  { key: "deployment", filter: "k8s" },
  { key: "terraform", filter: "terraform" },
  { key: "build", filter: "build" },
  { key: "manual", filter: "manual" },
];

function tenantOpsTo(tenant, extra = {}) {
  return { name: "operations", query: { tenant, days: String(store.statsDays), ...extra } };
}

function opsFeedTo(cut, kind) {
  return { name: "operations", query: finishCutQuery(cut, store.statsDays, kind ? { kind } : {}) };
}

function shortDay(day) {
  return String(day).slice(5);
}

const qualityRows = computed(() => store.quality?.outcomes || []);

function totalWhere(predicate) {
  return mutatingRows.value.filter(predicate).reduce((sum, row) => sum + row.operations, 0);
}

const manualSummary = computed(() => {
  const manual = store.activity?.manual || {};
  return {
    operations: manual.operations || 0,
    succeeded: manual.succeeded || 0,
    failed: manual.failed || 0,
    rollbacks: manual.rollbacks || 0,
    tasks: manual.tasks || 0,
    closedTasks: manual.closed_tasks || 0,
  };
});

const manualDomains = computed(() => store.activity?.manual?.by_domain || []);

const mutatingRows = computed(() => mutatingOutcomeRows(qualityRows.value));

// The four tile counts come from the operations feed, the lists they open.
const totals = computed(() => store.finishTotals || {});
const readOnlyFinish = computed(() => ({
  succeeded: totals.value.succeededReadOnly || 0,
  failed: totals.value.failedReadOnly || 0,
}));
const readOnlyFailedCount = computed(() => readOnlyFinish.value.failed);

const successfulOperations = computed(() => totals.value.succeededMutating || 0);
const failedOperations = computed(() => totals.value.failedMutating || 0);

const mutatingAttempts = computed(() => successfulOperations.value + failedOperations.value);
const successRate = computed(() =>
  mutatingAttempts.value ? Number(((successfulOperations.value / mutatingAttempts.value) * 100).toFixed(1)) : 0
);
const successRateLabel = computed(() => `${successRate.value.toFixed(1)}%`);

const finishCells = computed(() => [
  {
    key: "succeeded-mutating",
    label: "Successful mutating",
    hint: "Changed something",
    value: successfulOperations.value,
    valueClass: "text-emerald-600",
    title: `Succeeded mutating operations in the last ${store.statsDays} days`,
    to: opsFeedTo("succeededMutating"),
  },
  {
    key: "succeeded-readonly",
    label: "Successful read-only",
    hint: "No infrastructure changes",
    value: readOnlyFinish.value.succeeded,
    valueClass: "text-slate-600",
    title: `Read-only operations that finished in the last ${store.statsDays} days`,
    to: opsFeedTo("succeededReadOnly"),
  },
  {
    key: "failed-mutating",
    label: "Failed mutating",
    hint: "A release or a task",
    value: failedOperations.value,
    valueClass: failedOperations.value ? "text-rose-700" : "text-slate-400",
    title: `Failed mutating operations in the last ${store.statsDays} days`,
    to: opsFeedTo("failedMutating"),
  },
  {
    key: "failed-readonly",
    label: "Failed read-only",
    hint: "No infrastructure changes",
    value: readOnlyFinish.value.failed,
    valueClass: "text-slate-600",
    title: `Read-only operations that failed in the last ${store.statsDays} days`,
    to: opsFeedTo("failedReadOnly"),
  },
]);

const mutatingColumn = computed(() => finishCells.value.filter((cell) => cell.key.endsWith("mutating")));
const readOnlyColumn = computed(() => finishCells.value.filter((cell) => cell.key.endsWith("readonly")));
const statsDays = computed(() => store.quality?.window_days || store.activity?.window_days || store.statsDays);
const successfulPerDay = computed(() =>
  statsDays.value ? (successfulOperations.value / statsDays.value).toFixed(1) : "0.0"
);

function successCategory(series) {
  if (typeof series !== "string") return "other";
  if (series.startsWith("deployment.")) return "kubernetes";
  if (series.startsWith("terraform.")) return "terraform";
  if (series === "build" || series.startsWith("build.")) return "build";
  if (series.startsWith("test")) return "test";
  if (series === "manual" || series.startsWith("manual.")) return "manual";
  return "other";
}

const SUCCESS_CATEGORIES = [
  { key: "kubernetes", kind: "k8s", label: "Kubernetes", color: "bg-blue-500" },
  { key: "terraform", kind: "terraform", label: "Terraform", color: "bg-violet-500" },
  { key: "build", kind: "build", label: "Build", color: "bg-emerald-500" },
  { key: "test", kind: "test", label: "Tests", color: "bg-amber-400" },
  { key: "manual", kind: "manual", label: "Manual", color: "bg-slate-500" },
  { key: "other", kind: "", label: "Other", color: "bg-slate-400" },
];

const successBreakdown = computed(() => {
  const counts = new Map();
  for (const row of mutatingRows.value) {
    if (row.outcome !== "succeeded") continue;
    const key = successCategory(row.series);
    counts.set(key, (counts.get(key) || 0) + row.operations);
  }
  const max = Math.max(0, ...counts.values());
  return SUCCESS_CATEGORIES.map((category) => ({
    ...category,
    operations: counts.get(category.key) || 0,
    share: max ? Math.max(2, Math.round(((counts.get(category.key) || 0) / max) * 100)) : 0,
  })).filter((row) => row.operations > 0);
});

const testRuns = computed(() => {
  const rows = qualityRows.value.filter((row) => String(row.series).startsWith("test"));
  return {
    total: rows.reduce((sum, row) => sum + row.operations, 0),
    succeeded: rows
      .filter((row) => row.outcome === "succeeded")
      .reduce((sum, row) => sum + row.operations, 0),
  };
});

const chartSeries = computed(() => MODES.find((option) => option.id === mode.value).series);

const typePoints = computed(() =>
  (store.activity?.days || []).map((entry) => {
    const values = {};
    for (const [key, counts] of Object.entries(entry.series)) {
      const folded = foldSeriesKey(key);
      values[folded] = (values[folded] || 0) + counts.operations;
    }
    return { label: shortDay(entry.day), values };
  })
);

const failurePoints = computed(() =>
  (store.quality?.days || []).map((entry) => {
    const values = {};
    for (const outcomes of Object.values(entry.scopes)) {
      for (const [outcome, count] of Object.entries(outcomes)) {
        if (outcome === "succeeded") continue;
        values[outcome] = (values[outcome] || 0) + count;
      }
    }
    return { label: shortDay(entry.day), values };
  })
);

const dayPoints = computed(() => (mode.value === "failures" ? failurePoints.value : typePoints.value));

const chartCaption = computed(() => {
  const busiest = dayPoints.value.reduce(
    (best, point) => {
      const value = Object.values(point.values).reduce((sum, n) => sum + n, 0);
      return value > best.value ? { label: point.label, value } : best;
    },
    { label: "—", value: 0 }
  );
  if (mode.value === "failures") {
    const failureTotal = dayPoints.value.reduce(
      (sum, point) =>
        sum +
        Object.entries(point.values).reduce(
          (n, [key, count]) => n + (key === "read_only_failed" ? 0 : count),
          0
        ),
      0
    );
    const diffTotal = dayPoints.value.reduce(
      (sum, point) => sum + (point.values.read_only_failed || 0),
      0
    );
    const busiestFailures = dayPoints.value.reduce(
      (best, point) => {
        const value = Object.entries(point.values).reduce(
          (n, [key, count]) => n + (key === "read_only_failed" ? 0 : count),
          0
        );
        return value > best.value ? { label: point.label, value } : best;
      },
      { label: "—", value: 0 }
    );
    const parts = [];
    if (failureTotal) parts.push(`${failureTotal} failures`);
    if (diffTotal) {
      parts.push(
        `${diffTotal} unsuccessful ${diffTotal === 1 ? "diff" : "diffs"}`
      );
    }
    if (!parts.length) return "Nothing failed in this window.";
    if (busiestFailures.value) {
      return `${parts.join(", ")}, worst day ${busiestFailures.label} with ${busiestFailures.value}.`;
    }
    return `${parts.join(", ")}.`;
  }
  return `Finished operations, bucketed in your timezone. Busiest day: ${busiest.label} with ${busiest.value}.`;
});

const byEnvironment = computed(() => store.activity?.by_environment || []);

const otherEnvironments = computed(
  () =>
    store.activity?.by_environment_other || {
      environments: 0,
      operations: 0,
      succeeded: 0,
      failed: 0,
    }
);

const initiatorPeople = computed(() =>
  (store.quality?.initiators || []).filter(
    (row) => !isUnknownInitiator(row) && !isPipelineInitiator(row)
  )
);

const standNames = computed(() => standsByInitiator(store.stands?.initiators));
const initiatorTop = computed(() =>
  initiatorPeople.value.slice(0, INITIATOR_TOP).map((row) => whoRow(row, standNames.value))
);

const initiatorOther = computed(() => {
  const rest = initiatorPeople.value.slice(INITIATOR_TOP);
  return {
    initiators: rest.length,
    operations: rest.reduce((sum, row) => sum + row.operations, 0),
    failed: rest.reduce((sum, row) => sum + row.failed, 0),
  };
});

const initiatorPipelines = computed(() => {
  const rows = (store.quality?.initiators || []).filter(
    (row) => !isUnknownInitiator(row) && isPipelineInitiator(row)
  );
  return {
    operations: rows.reduce((sum, row) => sum + row.operations, 0),
    failed: rows.reduce((sum, row) => sum + row.failed, 0),
  };
});

const initiatorCaption = computed(
  () =>
    "Applies, deletes, deploys, and image builds. Tests stay out. Pipelines are one row."
);

const initiatorUnknown = computed(() => {
  const fromApi = (store.quality?.initiators || []).filter(isUnknownInitiator);
  return {
    operations: fromApi.reduce((sum, row) => sum + row.operations, 0),
    failed: fromApi.reduce((sum, row) => sum + row.failed, 0),
  };
});

const initiatorTotal = computed(() => {
  const namedFailed =
    initiatorPeople.value.reduce((sum, row) => sum + row.failed, 0) +
    initiatorPipelines.value.failed;
  const unknownFailed = initiatorUnknown.value.failed;
  return {
    operations:
      initiatorPeople.value.reduce((sum, row) => sum + row.operations, 0) +
      initiatorPipelines.value.operations +
      initiatorUnknown.value.operations,
    failed: unknownFailed == null ? null : namedFailed + unknownFailed,
  };
});

const byTenant = computed(() => {
  const rows = new Map();
  for (const row of store.activity?.by_tenant || []) {
    const current = rows.get(row.tenant) || {
      tenant: row.tenant,
      deployment: 0,
      terraform: 0,
      build: 0,
      manual: 0,
      failed: 0,
      operations: 0,
    };
    current[row.kind] += row.operations;
    current.failed += row.failed;
    current.operations += row.operations;
    rows.set(row.tenant, current);
  }
  return [...rows.values()].sort((a, b) => b.operations - a.operations);
});

const outcomeRows = computed(() => {
  const rows = OUTCOMES.filter((outcome) => outcome.key !== "read_only_failed")
    .map((outcome) => ({
      ...outcome,
      operations: totalWhere((row) => row.outcome === outcome.key),
    }))
    .filter((row) => row.operations > 0);
  const all = rows.reduce((sum, row) => sum + row.operations, 0);
  return rows.map((row) => ({
    ...row,
    share: all ? Math.round((row.operations / all) * 100) : 0,
    shareLabel: all ? `${Math.round((row.operations / all) * 100)}%` : "—",
  }));
});

function humanMs(ms) {
  if (ms === null || ms === undefined) return "—";
  const seconds = Math.round(ms / 1000);
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  return rest ? `${minutes}m ${rest}s` : `${minutes}m`;
}

const durationRows = computed(() => {
  const merged = new Map();
  for (const row of store.quality?.durations || []) {
    const series = foldSeriesKey(row.series);
    const current = merged.get(series) || {
      series,
      operations: 0,
      p50_ms: 0,
      p90_ms: 0,
      max_ms: 0,
    };
    current.operations += row.operations;
    current.p50_ms += (row.p50_ms || 0) * row.operations;
    current.p90_ms += (row.p90_ms || 0) * row.operations;
    current.max_ms = Math.max(current.max_ms, row.max_ms || 0);
    merged.set(series, current);
  }
  const rows = [...merged.values()].map((row) => ({
    ...row,
    p50_ms: row.operations ? Math.round(row.p50_ms / row.operations) : 0,
    p90_ms: row.operations ? Math.round(row.p90_ms / row.operations) : 0,
  }));
  const peak = Math.max(...rows.map((row) => row.p50_ms), 0);
  return rows
    .map((row) => ({
      series: row.series,
      label: SERIES_STYLE[row.series]?.label || (row.series === "test" ? "test" : row.series),
      pill: SERIES_STYLE[row.series]?.pill || (row.series === "test" ? "action-test" : "action-other"),
      operations: row.operations,
      p50: humanMs(row.p50_ms),
      p90: humanMs(row.p90_ms),
      max: humanMs(row.max_ms),
      p50Share: peak ? Math.max(6, Math.round((row.p50_ms / peak) * 100)) : 0,
    }))
    .sort((a, b) => b.operations - a.operations);
});

const driftDays = computed(() => store.driftDaily?.days || []);

const driftPoints = computed(() =>
  driftDays.value.map((entry) => ({
    label: shortDay(entry.day),
    scanned: Boolean(entry.run_id),
    values: {
      clean: entry.stacks_clean,
      drift: entry.stacks_drift,
      error: entry.stacks_error,
    },
  }))
);

const findingPoints = computed(() =>
  toFindingPoints(driftDays.value, store.activity?.days, shortDay)
);

const driftNights = computed(() =>
  driftDays.value.map((entry) => ({
    day: entry.day,
    ran: Boolean(entry.run_id),
    title: entry.run_id
      ? `${entry.day}: ${entry.stacks_scanned} stacks scanned`
      : `${entry.day}: no scan that night`,
  }))
);

const driftMissedNights = computed(() => driftNights.value.filter((night) => !night.ran).length);

const driftScanLabel = computed(() => {
  const nights = driftNights.value.length;
  if (!nights) return "no scan history";
  return `${nights - driftMissedNights.value} of ${nights} night(s) scanned`;
});

const driftCaption = computed(() => {
  if (!driftNights.value.length) return "The nightly terraform drift scan, night by night.";
  if (driftMissedNights.value) {
    return `Each night's fleet, split by verdict. ${driftMissedNights.value} night(s) in this window have no scan at all — the strip under the bars, not an empty bar.`;
  }
  return "Each night's fleet, split by verdict. The strip under the bars is whether the scan ran at all.";
});

/** Infra drift and pending changes overlap inside the violet band, so they are
 * named for the latest scan rather than stacked as if they were disjoint. */
const driftLatestCaption = computed(() => {
  const latest = [...driftDays.value].reverse().find((entry) => entry.run_id);
  if (!latest) return "No scan reported in this window.";
  const scanned = latest.stacks_scanned;
  const skipped = latest.stacks_skipped || 0;
  const running =
    scanned - latest.stacks_clean - latest.stacks_drift - latest.stacks_error - skipped;
  const parts = [
    `Latest scan ${latest.day}: ${latest.stacks_clean} in sync of ${scanned} stacks`,
    `${latest.infra_drift_stacks} changed outside`,
    `${latest.pending_changes_stacks} not deployed`,
  ];
  if (latest.stacks_error) parts.push(`${latest.stacks_error} scan failed`);
  if (skipped) parts.push(`${skipped} excluded`);
  if (running > 0) parts.push(`${running} still running`);
  return `${parts.join(", ")}.`;
});

const findingsCaption = computed(() => {
  const what =
    "Violet is stacks not in sync (changed outside, not deployed, or scan failed). The other three are terraform, kubernetes, and test runs that finished failed that day — how many fell, not how many are still red. Read-only operations are excluded. Findings is what is still red right now.";
  if (!driftNights.value.length) return what;
  if (driftMissedNights.value) {
    return `${what} ${driftMissedNights.value} night(s) have no scan — an empty violet bar, not a clean estate. Failed runs that day still draw.`;
  }
  return what;
});

const findingsLatestCaption = computed(() => findingsLatestLine(findingPoints.value));

</script>
