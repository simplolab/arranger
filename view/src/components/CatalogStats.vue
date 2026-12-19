<template>
  <div class="space-y-6">
        <section v-if="tab === 'services'" class="card px-5 py-5">
          <div class="flex items-start justify-between gap-4">
            <div class="min-w-0">
              <h2 class="text-sm font-semibold text-slate-800">Services in the catalog <InfoTip class="ml-1">{{ servicesCaption }}</InfoTip></h2>
              <p v-if="serviceListsHref && envServicesHref" class="mt-1 text-[11px] text-slate-500">
                Services:
                <a
                  :href="serviceListsHref"
                  target="_blank"
                  rel="noreferrer"
                  class="font-medium text-blue-700 hover:underline"
                  :title="serviceListsTitle"
                >registry.py ↗</a>
                · Which environment has which:
                <a
                  :href="envServicesHref"
                  target="_blank"
                  rel="noreferrer"
                  class="font-medium text-blue-700 hover:underline"
                  :title="envServicesTitle"
                >Project configuration ↗</a>
              </p>
            </div>
            <div class="inline-flex shrink-0 rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
              <button
                v-for="option in SERVICE_FILTERS"
                :key="option.id"
                class="rounded-md px-3 py-1.5 transition"
                :class="serviceFilter === option.id ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
                @click="setServiceFilter(option.id)"
              >
                {{ option.label }}
                <span class="ml-1 tabular-nums text-slate-400">{{ option.count }}</span>
              </button>
            </div>
          </div>

          <div class="mt-4 flex flex-wrap items-center gap-2">
            <input
              v-model="serviceQuery"
              type="search"
              name="service-filter"
              aria-label="Filter services by name"
              autocomplete="off"
              spellcheck="false"
              placeholder="Filter by name…"
              class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
            />
            <span class="ml-auto text-xs text-slate-400">{{ servicesRangeLabel }}</span>
          </div>

          <p v-if="store.errors.snapshotPlacements" class="mt-2 text-xs text-red-700">
            {{ store.errors.snapshotPlacements }}
          </p>
          <p class="sr-only" role="status">
            {{ store.loading.snapshotPlacements ? "Counting which stands last applied each service…" : "" }}
          </p>

          <table class="mt-3 w-full text-xs">
            <thead class="text-[10px] uppercase tracking-wider text-slate-400">
              <tr>
                <th class="py-1 text-left font-medium">Service</th>
                <th class="py-1 text-left font-medium">Repo</th>
                <th
                  class="w-52 py-1 text-left font-medium"
                  title="Newest build of this service's catalog image in the last 30 days, among the 500 newest. A build is journaled under the service that was asked for; services that share an image share the newest of those. Opens that operation. A square beside the tag copies the tag."
                >
                  Last build
                </th>
                <th
                  class="w-20 py-1 text-right font-medium"
                  :title="store.snapshotsEnabled ? 'Environments with this service in the latest snapshot' : 'Environments configured for this service'"
                >
                  {{ store.snapshotsEnabled ? 'Deployed' : 'Configured' }}
                </th>
                <th class="w-24 py-1 text-right font-medium">First seen</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in servicesPage" :key="row.name" class="border-t border-slate-100 transition hover:bg-slate-100">
                <td class="py-1.5">
                  <span class="inline-flex items-center gap-1">
                    <RouterLink
                      class="font-medium text-slate-700 hover:text-blue-700"
                      :to="{ name: 'service', params: { serviceName: row.name } }"
                    >
                      {{ row.name }}
                    </RouterLink>
                    <CopyName icon-only :value="row.name" />
                  </span>
                  <span
                    v-if="row.isNew"
                    class="ml-2 rounded-md bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-700"
                  >
                    new
                  </span>
                </td>
                <td class="py-1.5 text-slate-500">
                  <span
                    v-if="row.repos.length"
                    class="inline-flex max-w-full items-center gap-1"
                    :title="
                      row.repos.length > 1
                        ? row.repos.slice(1).map((repo) => repo.label).join('\n')
                        : undefined
                    "
                  >
                    <a
                      v-if="row.repos[0].href"
                      :href="row.repos[0].href"
                      :title="`Repository: ${row.repos[0].label}`"
                      target="_blank"
                      rel="noreferrer"
                      class="truncate font-medium text-blue-700 hover:underline"
                    >
                      {{ row.repos[0].label }}
                    </a>
                    <span v-else class="truncate">{{ row.repos[0].label }}</span>
                    <span v-if="row.repos.length > 1" class="shrink-0 text-slate-400">
                      +{{ row.repos.length - 1 }}
                    </span>
                  </span>
                  <span v-else>—</span>
                </td>
                <td class="whitespace-nowrap py-1.5">
                  <span v-if="!store.catalogBuildsLoaded" class="text-slate-400">…</span>
                  <span v-else-if="lastBuildOf(row)" class="inline-flex items-center gap-1">
                    <RouterLink
                      class="inline-flex items-center gap-1.5 text-slate-500 hover:text-blue-700"
                      :to="{ name: 'operations', query: { op: lastBuildOf(row).operation_id } }"
                      :title="lastBuildTitle(row)"
                    >
                      <StatusDot
                        :status="statusDot(displayStatus(lastBuildOf(row)))"
                        :title="lastBuildOf(row).status"
                      />
                      <span
                        v-if="lastBuildTag(lastBuildOf(row))"
                        class="shrink-0 rounded bg-blue-50 px-1.5 py-px font-mono text-[11px] font-medium leading-4 text-blue-700"
                      >{{ lastBuildTag(lastBuildOf(row)) }}</span>
                      <span v-else class="font-mono text-[11px] text-slate-800">{{ buildImageName(lastBuildOf(row)) || "build" }}</span>
                      <span>{{ relativeTime(lastBuildOf(row).occurred_at) }}</span>
                    </RouterLink>
                    <CopyName
                      v-if="lastBuildTag(lastBuildOf(row))"
                      icon-only
                      :value="lastBuildTag(lastBuildOf(row))"
                    />
                  </span>
                </td>
                <td class="py-1.5 text-right tabular-nums text-slate-500">
                  <span v-if="!store.snapshotsEnabled">{{ row.environments?.length || 0 }}</span>
                  <span v-else-if="store.errors.snapshotPlacements">—</span>
                  <span v-else-if="!store.snapshotPlacementsLoaded">…</span>
                  <span v-else>{{ row.envCount }}</span>
                </td>
                <td class="py-1.5 text-right text-slate-500" :title="formatTime(row.first_seen_at)">
                  {{ relativeTime(row.first_seen_at) }}
                </td>
              </tr>
            </tbody>
          </table>

          <p v-if="!filteredServices.length" class="py-6 text-center text-xs text-slate-400">
            No services match.
          </p>

          <OpsPager class="mt-4" :page="servicePage" :page-count="servicePageCount" @go="servicePage = $event" />
        </section>

        <section v-if="tab === 'stacks'" class="card px-5 py-5">
          <div class="flex items-start justify-between gap-4">
            <div class="min-w-0">
              <h2 class="text-sm font-semibold text-slate-800">Stacks in the catalog <InfoTip class="ml-1">{{ stacksCaption }}</InfoTip></h2>
              <p v-if="tfConfHref" class="mt-1 text-[11px] text-slate-500">
                Stack definitions
                <a
                  :href="tfConfHref"
                  target="_blank"
                  rel="noreferrer"
                  class="font-medium text-blue-700 hover:underline"
                  :title="tfConfTitle"
                >registry.py ↗</a>
              </p>
            </div>
            <div class="inline-flex shrink-0 rounded-lg bg-slate-100 p-0.5 text-xs font-semibold">
              <button
                v-for="option in STACK_FILTERS"
                :key="option.id"
                class="rounded-md px-3 py-1.5 transition"
                :class="stackFilter === option.id ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
                @click="setStackFilter(option.id)"
              >
                {{ option.label }}
                <span class="ml-1 tabular-nums text-slate-400">{{ option.count }}</span>
              </button>
            </div>
          </div>

          <div class="mt-4 flex flex-wrap items-center gap-2">
            <input
              v-model="stackQuery"
              type="search"
              name="stack-filter"
              aria-label="Filter stacks by name"
              autocomplete="off"
              spellcheck="false"
              placeholder="Filter by name…"
              class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
            />
            <span class="ml-auto text-xs text-slate-400">{{ stacksRangeLabel }}</span>
          </div>

          <table class="mt-3 w-full text-xs">
            <thead class="text-[10px] uppercase tracking-wider text-slate-400">
              <tr>
                <th class="py-1 text-left font-medium">Stack</th>
                <th class="py-1 text-left font-medium">Code</th>
                <th
                  class="py-1 text-right font-medium"
                  title="Tenants configured to use this stack."
                >
                  Tenants
                </th>
                <th class="py-1 text-right font-medium">First seen</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in stacksPage" :key="row.id" class="border-t border-slate-100 transition hover:bg-slate-100">
                <td class="py-1.5">
                  <span class="inline-flex items-center gap-1">
                    <RouterLink
                      v-if="row.stackTo"
                      class="font-medium text-slate-700 hover:text-blue-700"
                      :to="row.stackTo"
                      :title="`Opens this stack in ${row.stackTo.params.tenant}`"
                    >
                      {{ row.id }}
                    </RouterLink>
                    <span v-else class="font-medium text-slate-700">{{ row.id }}</span>
                    <CopyName icon-only :value="row.id" />
                  </span>
                  <span
                    v-if="row.isNew"
                    class="ml-2 rounded-md bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-700"
                  >
                    new
                  </span>
                </td>
                <td class="py-1.5 text-slate-500">
                  <a
                    v-if="row.code?.href"
                    :href="row.code.href"
                    target="_blank"
                    rel="noreferrer"
                    class="font-medium text-blue-700 hover:underline"
                    :title="row.code.title"
                  >{{ row.code.text }} ↗</a>
                  <span v-else>—</span>
                </td>
                <td
                  class="py-1.5 text-right tabular-nums text-slate-500"
                  :title="row.tenants.join('\n') || undefined"
                >
                  {{ row.tenantCount }}
                </td>
                <td class="py-1.5 text-right text-slate-500" :title="formatTime(row.first_seen_at)">
                  {{ relativeTime(row.first_seen_at) }}
                </td>
              </tr>
            </tbody>
          </table>

          <p v-if="!filteredStacks.length" class="py-6 text-center text-xs text-slate-400">
            No stacks match.
          </p>

          <OpsPager class="mt-4" :page="stackPage" :page-count="stackPageCount" @go="stackPage = $event" />
        </section>

        <section v-if="tab === 'tenants'" class="card px-5 py-5">
          <h2 class="text-sm font-semibold text-slate-800">Tenants &amp; secrets <InfoTip class="ml-1">Live catalog, not a history. Addresses and cluster size from arranger config. Secrets are names only, as of the last secrets-stack apply; they are not a check of AWS.</InfoTip></h2>
          <div class="mt-4 flex flex-wrap items-center gap-2">
            <input
              v-model="tenantQuery"
              type="search"
              name="tenant-filter"
              aria-label="Filter tenants by name"
              autocomplete="off"
              spellcheck="false"
              placeholder="Filter by name…"
              class="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
            />
            <span class="ml-auto text-xs text-slate-400">{{ tenantsRangeLabel }}</span>
            <CollapseAllButton
              :disabled="!openTenants.size && !openSecrets.size"
              @collapse="collapseTenants"
            />
          </div>
          <p v-if="store.errors.secretKeys" class="mt-3 text-sm text-red-700">
            {{ store.errors.secretKeys }}
          </p>
          <p v-if="!tenantCards.length" class="mt-3 text-xs text-slate-400">
            No tenants in the catalog yet.
          </p>
          <p v-else-if="!filteredTenantCards.length" class="py-6 text-center text-xs text-slate-400">
            No tenants match.
          </p>
          <div v-else class="mt-3 space-y-2">
            <article
              v-for="card in filteredTenantCards"
              :key="card.name"
              class="rounded-xl border border-slate-100"
            >
              <div
                role="button"
                tabindex="0"
                class="flex w-full items-center gap-2 px-4 py-2 text-left transition hover:bg-slate-100"
                :aria-expanded="tenantOpen(card.name)"
                @click="toggleTenant(card.name)"
                @keydown.enter.self.prevent="toggleTenant(card.name)"
                @keydown.space.self.prevent
                @keyup.space.self.prevent="toggleTenant(card.name)"
              >
                <svg
                  class="h-3 w-3 shrink-0 text-slate-400 transition-transform"
                  :class="tenantOpen(card.name) ? 'rotate-90' : ''"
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
                <h3 class="font-mono text-sm font-semibold text-slate-900">{{ card.name }}</h3>
                <CopyName icon-only :value="card.name" />
                <span
                  v-if="card.description"
                  class="ml-auto min-w-0 truncate text-[11px] text-slate-500"
                >
                  {{ card.description }}
                </span>
              </div>
              <div
                v-if="tenantOpen(card.name)"
                class="grid items-start gap-4 px-4 pb-3 pl-9"
                :class="[
                  card.lines.length && card.secrets.length ? 'page-columns' : '',
                  resizing ? 'select-none' : '',
                ]"
                :style="card.lines.length && card.secrets.length ? splitStyle : undefined"
              >
              <p v-if="secretsPending" class="order-2" role="status">
                <LoadingValue loading />
              </p>
              <p v-if="!secretsPending && !card.lines.length && !card.secrets.length" class="text-xs text-slate-400">
                No additional details recorded for this tenant.
              </p>
              <dl v-if="card.lines.length" class="min-w-0 space-y-1 order-1 lg:order-3">
                <div v-for="row in card.lines" :key="row.key" class="flex items-baseline gap-2">
                  <dt class="w-36 shrink-0 text-[10px] uppercase tracking-wider text-slate-400">
                    {{ row.label }}
                  </dt>
                  <dd class="min-w-0 text-[12px] text-slate-700">
                    <button
                      v-if="row.copy"
                      type="button"
                      class="max-w-full truncate text-left font-mono hover:text-slate-950"
                      :title="copied === row.copy ? 'Copied' : `Copy ${row.copy}`"
                      @click="copyLine(row.copy)"
                    >
                      {{ row.value }}
                    </button>
                    <span v-else class="font-mono">{{ row.value }}</span>
                  </dd>
                </div>
              </dl>
              <div
                v-if="card.lines.length && card.secrets.length"
                class="relative order-3 hidden min-h-8 w-full cursor-col-resize self-stretch lg:order-2 lg:block"
                role="separator"
                aria-orientation="vertical"
                tabindex="0"
                :aria-valuenow="Math.round(leftPercent)"
                :aria-valuemin="SPLIT_MIN"
                :aria-valuemax="SPLIT_MAX"
                @keydown.left.prevent="nudgeSplit(-SPLIT_STEP)"
                @keydown.right.prevent="nudgeSplit(SPLIT_STEP)"
                aria-label="Resize secrets and addresses"
                title="Drag to resize. Double-click to reset."
                @pointerdown="startTenantSplit"
                @dblclick="resetSplit"
              >
                <div
                  class="absolute inset-y-0 left-1/2 w-1.5 -translate-x-1/2 hover:bg-blue-200"
                  :class="resizing ? 'bg-blue-300' : 'bg-slate-200'"
                />
              </div>
              <div
                v-if="card.secrets.length"
                class="min-w-0 rounded-lg border border-slate-100 bg-slate-50/60 p-2 order-2 lg:order-1"
              >
                <div class="flex items-center gap-2 px-1">
                  <span class="text-[10px] uppercase tracking-wider text-slate-400">
                    Secrets · {{ card.secrets.length }}
                  </span>
                  <a
                    v-if="secretsFileHref(card.name)"
                    :href="secretsFileHref(card.name)"
                    target="_blank"
                    rel="noreferrer"
                    class="truncate font-mono text-[10px] font-medium text-blue-700 hover:underline"
                    :title="`secrets/${card.name}.enc.yaml in the configured repository ${secretsFileWhere(card.name)}. Encrypted; this page still shows names only.`"
                  >
                    {{ card.name }}.enc.yaml ↗
                  </a>
                  <RouterLink
                    v-if="secretsRun(card.name)"
                    :to="secretsRun(card.name).to"
                    class="shrink-0 whitespace-nowrap text-[10px] font-medium hover:underline"
                    :class="SECRETS_RUN_TONE[secretsRun(card.name).tone]"
                    :title="`${secretsRun(card.name).title}${secretsRun(card.name).sha ? ` · commit ${secretsRun(card.name).sha.slice(0, 7)}` : ''}. Opens ${SECRETS_STACK_ID} in ${card.name}`"
                  >
                    {{ secretsRun(card.name).text }}
                  </RouterLink>
                  <input
                    v-if="card.secrets.length > SECRET_FILTER_FROM"
                    :value="secretQuery(card.name)"
                    type="search"
                    name="secret-filter"
                    aria-label="Filter secrets by name or key"
                    autocomplete="off"
                    spellcheck="false"
                    placeholder="Secret or key…"
                    class="ml-auto w-40 rounded-md border border-slate-200 bg-white px-2 py-0.5 text-[11px] text-slate-800 outline-none focus:border-blue-300 focus:ring-2 focus:ring-blue-100"
                    @input="setSecretQuery(card.name, $event.target.value)"
                  />
                </div>
                <p
                  v-if="!shownSecrets(card).length"
                  class="px-1 py-2 text-[11px] text-slate-400"
                >
                  No secret or key matches.
                </p>
                <ul v-else class="mt-1 max-h-96 space-y-px overflow-y-auto">
                  <li v-for="secret in shownSecrets(card)" :key="secret.name">
                    <div
                      role="button"
                      tabindex="0"
                      class="flex w-full items-center gap-1.5 rounded-md px-1 py-0.5 text-left transition hover:bg-slate-100"
                      :aria-expanded="secretShown(card.name, secret)"
                      @click="toggleSecret(card.name, secret.name)"
                      @keydown.enter.self.prevent="toggleSecret(card.name, secret.name)"
                      @keydown.space.self.prevent
                      @keyup.space.self.prevent="toggleSecret(card.name, secret.name)"
                    >
                      <svg
                        class="h-3 w-3 shrink-0 text-slate-400 transition-transform"
                        :class="secretShown(card.name, secret) ? 'rotate-90' : ''"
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
                      <span class="min-w-0 truncate font-mono text-[12px] text-slate-700">
                        {{ secret.name }}
                      </span>
                      <CopyName icon-only :value="secret.name" />
                      <span
                        v-if="secret.appliedAt"
                        class="ml-auto shrink-0 text-[10px] tabular-nums text-slate-400"
                        :title="`Last successful apply ${formatTime(secret.appliedAt)}`"
                      >
                        {{ relativeTime(secret.appliedAt) }}
                      </span>
                      <span
                        class="shrink-0 text-[10px] tabular-nums text-slate-400"
                        :class="secret.appliedAt ? '' : 'ml-auto'"
                      >
                        {{ secret.keys.length }}
                      </span>
                    </div>
                    <div
                      v-if="secretShown(card.name, secret) && secret.keys.length"
                      class="mb-1 flex flex-wrap gap-1 pl-6 pr-1 pt-0.5"
                    >
                      <span
                        v-for="key in secret.keys"
                        :key="key"
                        class="rounded-md px-1.5 py-0.5 font-mono text-[10px]"
                        :class="
                          secret.hits.includes(key)
                            ? 'bg-amber-100 text-amber-900'
                            : 'bg-white text-slate-600 ring-1 ring-slate-100'
                        "
                      >
                        {{ key }}
                      </span>
                    </div>
                  </li>
                </ul>
              </div>
              </div>
            </article>
          </div>
        </section>

        <section v-if="tab === 'ceph'" class="card px-5 py-5">
          <h2 class="text-sm font-semibold text-slate-800">Ceph clusters <InfoTip class="ml-1">Live catalog, not a history. Name, region, monitors, and what each cluster offers.</InfoTip></h2>
          <div class="mt-3 flex justify-end">
            <CollapseAllButton :disabled="!openCeph.size" @collapse="collapseCeph" />
          </div>
          <p v-if="store.errors.cephClusters" class="mt-3 text-sm text-red-700">
            {{ store.errors.cephClusters }}
          </p>
          <p v-else-if="store.cephClusters == null" class="mt-3 text-xs text-slate-400">
            <LoadingValue loading />
          </p>
          <p
            v-else-if="!store.cephClusters.length"
            class="mt-3 text-xs text-slate-400"
          >
            No Ceph clusters in the catalog.
          </p>
          <div v-else class="mt-3 space-y-2">
            <article
              v-for="cluster in cephRows"
              :key="cluster.name"
              class="rounded-xl border border-slate-100"
            >
              <div
                role="button"
                tabindex="0"
                class="flex w-full items-center gap-2 px-4 py-2 text-left transition hover:bg-slate-100"
                :aria-expanded="cephOpen(cluster.name)"
                @click="toggleCeph(cluster.name)"
                @keydown.enter.self.prevent="toggleCeph(cluster.name)"
                @keydown.space.self.prevent
                @keyup.space.self.prevent="toggleCeph(cluster.name)"
              >
                <svg
                  class="h-3 w-3 shrink-0 self-center text-slate-400 transition-transform"
                  :class="cephOpen(cluster.name) ? 'rotate-90' : ''"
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
                <h3 class="font-mono text-sm font-semibold text-slate-900">
                  {{ cluster.name }}
                </h3>
                <CopyName icon-only :value="cluster.name" />
                <span class="ml-auto text-[11px] text-slate-500">{{ cluster.region || "—" }}</span>
              </div>
              <div v-if="cephOpen(cluster.name)" class="px-4 pb-3 pl-9">
                <p v-if="cluster.description" class="text-xs text-slate-600">
                  {{ cluster.description }}
                </p>
                <p v-if="cluster.fsid" class="mt-1 font-mono text-[11px] text-slate-400">
                  {{ cluster.fsid }}
                </p>
                <p v-if="monitorLabels(cluster).length" class="mt-1 font-mono text-[11px] text-slate-500">
                  {{ monitorLabels(cluster).join(", ") }}
                </p>
                <div
                  v-if="clusterPills(cluster).length"
                  class="mt-2 flex flex-wrap gap-1"
                >
                  <span
                    v-for="pill in clusterPills(cluster)"
                    :key="pill.key"
                    class="rounded-md px-1.5 py-0.5 font-mono text-[10px]"
                    :class="pill.tone"
                  >
                    {{ pill.label }}
                  </span>
                </div>
                <p v-if="cephS3(cluster)" class="mt-2 font-mono text-[11px] text-slate-500">
                  <a
                    v-if="cephS3(cluster).href"
                    :href="cephS3(cluster).href"
                    title="Browse this cluster's S3 gateway"
                    target="_blank"
                    rel="noreferrer"
                    class="text-sky-800 hover:underline"
                  >s3</a>
                  <span v-if="cephS3(cluster).endpoint" :class="cephS3(cluster).href ? 'ml-1' : ''">
                    {{ cephS3(cluster).endpoint }}
                  </span>
                </p>
              </div>
            </article>
          </div>
        </section>

        <section v-if="tab === 'versions'" class="card px-5 py-5">
          <h2 class="text-sm font-semibold text-slate-800">Versions <InfoTip class="ml-1">Pinned in the arranger repo at this catalog sync. A provider line without a stack is the generated binding. A line with a stack is that stack's <span class="font-mono">required_providers</span> pin.</InfoTip></h2>
          <p v-if="!toolchain" class="mt-3 text-xs text-slate-400">
            This catalog sync has no version list.
          </p>
          <div v-else class="mt-4 grid gap-6 sm:grid-cols-2">
            <div>
              <h3 class="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Tools</h3>
              <ul class="mt-2 space-y-1">
                <li
                  v-for="tool in toolchain.tools"
                  :key="tool.name"
                  class="-mx-1 flex items-baseline justify-between gap-3 rounded-md px-1 font-mono text-[11px] transition hover:bg-slate-100"
                >
                  <span class="inline-flex items-center gap-1 text-slate-700">
                    {{ tool.name }}
                    <CopyName icon-only :value="tool.name" />
                  </span>
                  <span class="text-slate-500">{{ tool.version }}</span>
                </li>
              </ul>
            </div>
            <div>
              <h3 class="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                Terraform providers
              </h3>
              <ul class="mt-2 space-y-1">
                <li
                  v-for="row in toolchain.terraform_providers"
                  :key="providerKey(row)"
                  class="-mx-1 flex items-baseline justify-between gap-3 rounded-md px-1 font-mono text-[11px] transition hover:bg-slate-100"
                >
                  <span class="inline-flex min-w-0 items-center gap-1 text-slate-700">
                    <span class="min-w-0">{{ providerName(row) }}</span>
                    <CopyName icon-only :value="providerName(row)" />
                    <RouterLink
                      v-if="row.stack && stackRoute(row.stack)"
                      :to="stackRoute(row.stack)"
                      class="ml-1 text-sky-800 hover:underline"
                    >{{ row.stack }}</RouterLink>
                    <span v-else-if="row.stack" class="ml-1 text-slate-400">{{ row.stack }}</span>
                  </span>
                  <span class="shrink-0 text-slate-500">{{ row.version }}</span>
                </li>
              </ul>
            </div>
          </div>
        </section>
  </div>
</template>

<script setup>
import CollapseAllButton from "@/components/CollapseAllButton.vue";
import CopyName from "@/components/CopyName.vue";
import InfoTip from "@/components/InfoTip.vue";
import StatusDot from "@/components/StatusDot.vue";
import { computed, ref, watch } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { parseCatalogTab } from "@/utils/catalogTab";
import { useCatalogStore } from "@/stores/catalogStore";
import OpsPager from "@/components/OpsPager.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import { buildImageName, buildImageTags, displayStatus, formatTime, gitlabRepoLinks, naturalNameCompare, relativeTime, stackLamp, statusDot } from "@/utils/format";
import { lastBuildByService } from "@/utils/catalogLastBuild";
import {
  ARRANGER_ENV_SERVICES_PATH,
  ARRANGER_GITLAB_REPO,
  ARRANGER_SERVICE_LISTS_PATH,
  gitlabBlobHref,
  tenantSecretsHref,
} from "@/utils/gitlabRef";
import { ARRANGER_TF_CONF_PATH } from "@/utils/stackSource.js";
import { cephS3, clusterPills, monitorLabel } from "@/utils/cephCluster.js";
import { filterSecrets, filterTenantCards, tenantDirectoryCards } from "@/utils/tenantDirectory";
import { SECRETS_STACK_ID, tenantSecretsStackRun } from "@/utils/tenantSecretsStack";
import { SPLIT_MAX, SPLIT_MIN, useColumnSplit } from "@/composables/useColumnSplit";

const PAGE_SIZE = 20;
const SECRET_FILTER_FROM = 5;
const TENANT_SPLIT_KEY = "arranger-view.catalog-tenant-split";
const store = useCatalogStore();
const serviceFilter = ref("all");
const stackFilter = ref("all");
const stackQuery = ref("");
const stackPage = ref(1);
const serviceQuery = ref("");
const servicePage = ref(1);
const tenantQuery = ref("");
const copied = ref("");
const SECRETS_RUN_TONE = {
  ok: "text-slate-500",
  failed: "text-red-600",
  running: "text-amber-700",
  idle: "text-slate-400",
};
/** This tenant's last apply of the secrets stack, off the stack list already loaded. */
function secretsRun(tenant) {
  return tenantSecretsStackRun(store.terraformStacks, tenant, {
    relative: relativeTime,
    absolute: formatTime,
    lampOf: stackLamp,
  });
}
/** The file at the commit the tenant's last apply read, or on main when that is not recorded. */
function secretsFileHref(tenant) {
  return tenantSecretsHref(tenant, secretsRun(tenant)?.sha || "");
}
function secretsFileWhere(tenant) {
  const sha = secretsRun(tenant)?.sha;
  return sha ? `at commit ${sha.slice(0, 7)}` : "on main (the commit of the last apply is not recorded)";
}
const tenantCards = computed(() => tenantDirectoryCards(store.tenants, store.secretKeys));
const secretsPending = computed(
  () => store.secretKeysAvailable && !store.secretKeysLoaded && !store.errors.secretKeys
);
const filteredTenantCards = computed(() => filterTenantCards(tenantCards.value, tenantQuery.value));
const tenantsRangeLabel = computed(() => {
  if (!filteredTenantCards.value.length) return "nothing matches";
  return `${filteredTenantCards.value.length} of ${tenantCards.value.length}`;
});
const cephRows = computed(() =>
  (store.cephClusters || []).slice().sort((a, b) => naturalNameCompare(a.name, b.name))
);
const toolchain = computed(() => {
  const raw = store.syncMeta?.toolchain;
  if (!raw) return null;
  const byName = (left, right) =>
    String(left || "").localeCompare(String(right || ""), "en", { sensitivity: "base" });
  return {
    tools: [...(raw.tools || [])].sort((a, b) => byName(a.name, b.name)),
    terraform_providers: [...(raw.terraform_providers || [])].sort((a, b) => {
      const name = byName(a.source || a.name, b.source || b.name);
      return name || byName(a.stack, b.stack);
    }),
  };
});

function providerName(row) {
  return row.source || row.name;
}

function providerKey(row) {
  return `${row.name}:${row.version}:${row.stack || ""}`;
}

function stackRoute(stackId) {
  const stack = (store.terraformStacks || []).find((row) => row.id === stackId);
  const tenant = stack?.deployed_in_tenants?.[0];
  if (!tenant) return null;
  return { name: "stack", params: { tenant, stackId } };
}
const SPLIT_STEP = 2;
const { splitEl, resizing, splitStyle, leftPercent, startSplitResize, resetSplit, nudgeSplit } =
  useColumnSplit(TENANT_SPLIT_KEY);
const openCeph = ref(new Set());
const route = useRoute();
const tab = computed(() => parseCatalogTab(route.query));
const queryTenant = computed(() => {
  const raw = route.query.tenant;
  return typeof raw === "string" ? raw : "";
});
const openTenants = ref(new Set(queryTenant.value ? [queryTenant.value] : []));
const openSecrets = ref(new Set());
const secretQueries = ref({});

function cephOpen(name) {
  return openCeph.value.has(name);
}

function tenantOpen(name) {
  return openTenants.value.has(name);
}

function toggleNamed(open, name) {
  const next = new Set(open.value);
  if (next.has(name)) next.delete(name);
  else next.add(name);
  open.value = next;
}

function toggleCeph(name) {
  toggleNamed(openCeph, name);
}

function collapseCeph() {
  openCeph.value = new Set();
}

function toggleTenant(name) {
  toggleNamed(openTenants, name);
}

function collapseTenants() {
  openTenants.value = new Set();
  openSecrets.value = new Set();
}

function secretId(tenant, name) {
  return `${tenant}/${name}`;
}

function secretOpen(tenant, name) {
  return openSecrets.value.has(secretId(tenant, name));
}

function toggleSecret(tenant, name) {
  toggleNamed(openSecrets, secretId(tenant, name));
}

function startTenantSplit(event) {
  splitEl.value = event.currentTarget.closest(".page-columns");
  startSplitResize(event);
}

function secretQuery(tenant) {
  return secretQueries.value[tenant] || "";
}

function setSecretQuery(tenant, value) {
  secretQueries.value = { ...secretQueries.value, [tenant]: value };
}

function shownSecrets(card) {
  return filterSecrets(card.secrets, secretQuery(card.name));
}

function secretShown(tenant, secret) {
  return secret.hits.length > 0 || secretOpen(tenant, secret.name);
}

async function copyLine(value) {
  try {
    await navigator.clipboard.writeText(value);
    copied.value = value;
  } catch {
    copied.value = "";
  }
}

function monitorLabels(cluster) {
  return (cluster?.monitors || []).map(monitorLabel).filter(Boolean);
}

const openingSyncDay = computed(() => {
  const days = [
    ...new Set(
      (store.services || [])
        .map((row) => row.first_seen_at && String(row.first_seen_at).slice(0, 10))
        .filter(Boolean)
    ),
  ].sort();
  return days[0] || null;
});

const catalogServices = computed(() =>
  (store.services || []).map((row) => {
    const day = row.first_seen_at ? String(row.first_seen_at).slice(0, 10) : null;
    return {
      ...row,
      envCount: store.snapshotEnvCountByService[row.name] || 0,
      isNew: Boolean(openingSyncDay.value && day && day > openingSyncDay.value),
      repos: gitlabRepoLinks(row.repo_urls),
    };
  })
);

const lastBuilds = computed(() => lastBuildByService(catalogServices.value, store.catalogBuilds));

function lastBuildOf(row) {
  return lastBuilds.value.get(row.name) || null;
}

function lastBuildTag(op) {
  return buildImageTags(op)[0] || "";
}

function buildTitle(op, name) {
  if (!op) return "";
  const image = op.payload?.image_name || op.payload?.image || name;
  return `${op.status} ${image} ${formatTime(op.occurred_at)}`;
}

function lastBuildTitle(row) {
  return buildTitle(lastBuildOf(row), row.name);
}

store.loadCatalogBuilds();

const RECENT_DAYS = 30;

function firstSeenInWindow(rows) {
  const cutoff = Date.now() - RECENT_DAYS * 24 * 60 * 60 * 1000;
  return rows.filter((row) => row.first_seen_at && Date.parse(row.first_seen_at) >= cutoff);
}

const recentlyAdded = computed(() => {
  const inWindow = firstSeenInWindow(catalogServices.value);
  if (inWindow.length < catalogServices.value.length) return inWindow;
  return catalogServices.value.filter((row) => row.isNew);
});

const recentUsedOpeningFallback = computed(() => {
  const inWindow = firstSeenInWindow(catalogServices.value);
  return (
    inWindow.length === catalogServices.value.length && recentlyAdded.value.length < inWindow.length
  );
});

const SERVICE_FILTERS = computed(() => [
  { id: "recent", label: "Last 30 days", count: recentlyAdded.value.length },
  { id: "all", label: "All", count: catalogServices.value.length },
]);

function setServiceFilter(id) {
  serviceFilter.value = id;
}

const serviceListsHref = computed(() =>
  gitlabBlobHref(
    ARRANGER_GITLAB_REPO,
    store.syncMeta?.arranger_git_sha || "main",
    ARRANGER_SERVICE_LISTS_PATH
  )
);

const envServicesHref = computed(() =>
  gitlabBlobHref(
    ARRANGER_GITLAB_REPO,
    store.syncMeta?.arranger_git_sha || "main",
    ARRANGER_ENV_SERVICES_PATH
  )
);

function syncedAt() {
  const sha = store.syncMeta?.arranger_git_sha;
  return sha ? `the catalog sync (${String(sha).slice(0, 7)})` : "main";
}

const serviceListsTitle = computed(
  () => `Service names and repositories, at ${syncedAt()}.`
);

const envServicesTitle = computed(
  () =>
    `Services configured for each environment at ${syncedAt()}.`
);

const servicesCaption = computed(() => {
  if (serviceFilter.value === "all") {
    return "Every service the ontology currently knows, newest first.";
  }
  if (recentUsedOpeningFallback.value) {
    return `The catalog is younger than ${RECENT_DAYS} days, so the window would list everything. Showing services first seen after the opening sync (${openingSyncDay.value}) instead.`;
  }
  return `Services the catalog first saw in the last ${RECENT_DAYS} days.`;
});

const filteredServices = computed(() => {
  const base = serviceFilter.value === "recent" ? recentlyAdded.value : catalogServices.value;
  const query = serviceQuery.value.trim().toLowerCase();
  const rows = query ? base.filter((row) => row.name.toLowerCase().includes(query)) : base;
  return [...rows].sort((a, b) => {
    const bySeen = String(b.first_seen_at || "").localeCompare(String(a.first_seen_at || ""));
    return bySeen || a.name.localeCompare(b.name);
  });
});

const servicePageCount = computed(() =>
  Math.max(1, Math.ceil(filteredServices.value.length / PAGE_SIZE))
);

const servicesPage = computed(() => {
  const start = (servicePage.value - 1) * PAGE_SIZE;
  return filteredServices.value.slice(start, start + PAGE_SIZE);
});

const servicesRangeLabel = computed(() => {
  if (!filteredServices.value.length) return "nothing matches";
  const from = (servicePage.value - 1) * PAGE_SIZE + 1;
  const to = Math.min(servicePage.value * PAGE_SIZE, filteredServices.value.length);
  return `${from}–${to} of ${filteredServices.value.length.toLocaleString()}`;
});

watch([serviceFilter, serviceQuery], () => {
  servicePage.value = 1;
});

const stackOpeningDay = computed(() => {
  const days = [
    ...new Set(
      (store.terraformStacks || [])
        .map((row) => row.first_seen_at && String(row.first_seen_at).slice(0, 10))
        .filter(Boolean)
    ),
  ].sort();
  return days[0] || null;
});

const catalogStacks = computed(() =>
  (store.terraformStacks || []).map((row) => {
    const tenants = [...(row.deployed_in_tenants || [])].filter(Boolean).sort(naturalNameCompare);
    const file = row.source_file || "";
    const day = row.first_seen_at ? String(row.first_seen_at).slice(0, 10) : null;
    return {
      ...row,
      tenants,
      tenantCount: tenants.length,
      isNew: Boolean(stackOpeningDay.value && day && day > stackOpeningDay.value),
      code: file
        ? {
            text: file.split("/").pop(),
            title: file,
            href: gitlabBlobHref(
              ARRANGER_GITLAB_REPO,
              store.syncMeta?.arranger_git_sha || "main",
              file
            ),
          }
        : null,
      stackTo: tenants.length
        ? { name: "stack", params: { tenant: tenants[0], stackId: row.id } }
        : null,
    };
  })
);

const recentStacks = computed(() => {
  const inWindow = firstSeenInWindow(catalogStacks.value);
  if (inWindow.length < catalogStacks.value.length) return inWindow;
  return catalogStacks.value.filter((row) => row.isNew);
});

const stacksUsedOpeningFallback = computed(() => {
  const inWindow = firstSeenInWindow(catalogStacks.value);
  return inWindow.length === catalogStacks.value.length && recentStacks.value.length < inWindow.length;
});

const STACK_FILTERS = computed(() => [
  { id: "recent", label: "Last 30 days", count: recentStacks.value.length },
  { id: "all", label: "All", count: catalogStacks.value.length },
]);

function setStackFilter(id) {
  stackFilter.value = id;
}

const tfConfHref = computed(() =>
  gitlabBlobHref(
    ARRANGER_GITLAB_REPO,
    store.syncMeta?.arranger_git_sha || "main",
    ARRANGER_TF_CONF_PATH
  )
);

const tfConfTitle = computed(
  () => `Registered Terraform stacks at ${syncedAt()}.`
);

const stacksCaption = computed(() => {
  if (stackFilter.value === "all") return "Every terraform stack the ontology currently knows, newest first.";
  if (stacksUsedOpeningFallback.value) {
    return `The catalog is younger than ${RECENT_DAYS} days, so the window would list everything. Showing stacks first seen after the opening sync (${stackOpeningDay.value}) instead.`;
  }
  return `Stacks the catalog first saw in the last ${RECENT_DAYS} days.`;
});

const filteredStacks = computed(() => {
  const base = stackFilter.value === "recent" ? recentStacks.value : catalogStacks.value;
  const query = stackQuery.value.trim().toLowerCase();
  const rows = query ? base.filter((row) => row.id.toLowerCase().includes(query)) : base;
  return [...rows].sort((a, b) => {
    const bySeen = String(b.first_seen_at || "").localeCompare(String(a.first_seen_at || ""));
    return bySeen || a.id.localeCompare(b.id);
  });
});

const stackPageCount = computed(() => Math.max(1, Math.ceil(filteredStacks.value.length / PAGE_SIZE)));

const stacksPage = computed(() => {
  const start = (stackPage.value - 1) * PAGE_SIZE;
  return filteredStacks.value.slice(start, start + PAGE_SIZE);
});

const stacksRangeLabel = computed(() => {
  if (!filteredStacks.value.length) return "nothing matches";
  const from = (stackPage.value - 1) * PAGE_SIZE + 1;
  const to = Math.min(stackPage.value * PAGE_SIZE, filteredStacks.value.length);
  return `${from}–${to} of ${filteredStacks.value.length.toLocaleString()}`;
});

watch([stackFilter, stackQuery], () => {
  stackPage.value = 1;
});
</script>
