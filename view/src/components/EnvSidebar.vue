<template>
  <div class="flex h-full flex-col">
    <div class="border-b border-slate-100 px-4 py-4">
      <div class="mb-1.5 flex justify-end">
        <button
          type="button"
          class="shrink-0 rounded-md px-1.5 py-0.5 text-[11px] font-semibold text-slate-500 transition hover:bg-slate-100 hover:text-slate-700 disabled:text-slate-400 disabled:hover:bg-transparent disabled:hover:text-slate-400"
          :disabled="!treeOpen"
          @click="collapseAll"
        >
          {{ LABELS.collapseAll }}
        </button>
      </div>
      <input
        v-model="store.envQuery"
        type="text"
        name="sidebar-filter"
        aria-label="Filter tenants, environments, services, stacks, hosts"
        autocomplete="off"
        spellcheck="false"
        placeholder="Filter tenants, environments, services, stacks, hosts…"
        class="search-field w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs outline-none focus:ring-2 focus:ring-blue-500"
      />
    </div>

    <nav class="custom-scrollbar flex-1 overflow-y-auto px-2 py-3">
      <section>
        <button
          :id="sidebarRowId(['k8s'])"
          type="button"
          class="flex w-full items-center gap-1.5 rounded-lg px-2 py-1.5 text-left transition hover:bg-slate-100"
          :aria-expanded="k8sOpen"
          title="Environments on each Kubernetes cluster. The same name under terraform is a different thing."
          @click="k8sOpen = !k8sOpen"
        >
          <svg
            class="h-3 w-3 shrink-0 text-slate-400 transition-transform"
            :class="k8sOpen ? 'rotate-90' : ''"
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
          <SidebarGlyph name="hex" class="text-slate-400" />
          <span class="min-w-0 truncate text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-400">
            k8s
          </span>
          <span class="ml-auto shrink-0 text-[10px] tabular-nums text-slate-400">
            {{ store.sidebarEnvironmentRows.reduce((sum, row) => sum + row.environments.length, 0) }}
          </span>
        </button>
        <div v-if="k8sOpen" class="pt-1 pl-4" :class="nestGuide">
          <div v-if="store.snapshotsEnabled" class="mb-1 ml-2 inline-flex rounded-lg bg-slate-100 p-0.5 text-[11px] font-semibold" role="group" aria-label="Which stands to list">
            <button
              class="rounded-md px-2.5 py-1 transition"
              :class="store.envScope === 'all' ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              :aria-pressed="store.envScope === 'all'"
              @click="store.setEnvScope('all')"
            >
              All
            </button>
            <button
              class="rounded-md px-2.5 py-1 transition"
              :class="store.envScope === 'deployed' ? 'bg-blue-100 text-blue-800' : 'text-slate-500 hover:bg-slate-200'"
              :aria-pressed="store.envScope === 'deployed'"
              title="Stands whose snapshot lists a service besides namespace"
              @click="store.setEnvScope('deployed')"
            >
              With services
            </button>
          </div>
          <div v-for="row in store.sidebarEnvironmentRows" :key="row.tenant.name" class="mb-1">
            <div class="flex items-center gap-1.5 px-2 py-1">
              <button
                type="button"
                class="flex h-3 w-3 shrink-0 items-center justify-center text-slate-400 transition hover:text-slate-600"
                :aria-expanded="isEnvOpen(row.tenant.name)"
                :aria-label="isEnvOpen(row.tenant.name) ? 'Hide environments' : 'Show environments'"
                @click="toggleEnv(row.tenant.name)"
              >
                <svg
                  class="h-3 w-3 transition-transform"
                  :class="isEnvOpen(row.tenant.name) ? 'rotate-90' : ''"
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
              <button
                :id="sidebarRowId(['k8s', row.tenant.name])"
                type="button"
                class="flex min-w-0 flex-1 items-center gap-1.5 rounded-lg px-1.5 py-0.5 text-left transition hover:bg-slate-100"
                :title="tenantDescription(row.tenant)"
                @click="toggleEnv(row.tenant.name)"
              >
                <SidebarGlyph
                  name="disks"
                  :class="statusIconClass(k8sRollup(row).status)"
                  :title="tenantRollupTitle(k8sRollup(row).status)"
                />
                <span
                  class="min-w-0 truncate text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-400"
                  :title="row.tenant.name"
                >
                  {{ row.tenant.name }}
                </span>
                <span
                  v-if="k8sRollup(row).text"
                  class="shrink-0 whitespace-nowrap text-[11px] font-medium text-red-700"
                >{{ k8sRollup(row).text }}</span>
                <span class="ml-auto shrink-0 text-[10px] tabular-nums text-slate-400">
                  {{ row.environments.length }}
                </span>
              </button>
            </div>

            <div v-if="isEnvOpen(row.tenant.name)" class="pb-1 pl-4" :class="nestGuide">
              <div v-for="env in row.environments" :key="env.name">
                <div class="flex items-center gap-1.5 px-2 py-1">
                  <button
                    type="button"
                    class="flex h-3 w-3 shrink-0 items-center justify-center text-slate-400 transition hover:text-slate-600"
                    :aria-expanded="isStandOpen(env.name)"
                    :aria-label="isStandOpen(env.name) ? 'Hide deployed services' : 'Show deployed services'"
                    @click="toggleStand(env.name)"
                  >
                    <svg
                      class="h-3 w-3 transition-transform"
                      :class="isStandOpen(env.name) ? 'rotate-90' : ''"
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
                    :id="sidebarRowId(['env', env.name])"
                    :to="keepWindow({ name: 'environment', params: { envName: env.name } })"
                    class="flex min-w-0 flex-1 items-center gap-1.5 rounded-lg px-1.5 py-0.5 text-[13px] transition hover:bg-slate-100"
                    :class="isActive(env.name) ? 'bg-blue-50 font-semibold text-blue-800' : 'text-slate-700'"
                  >
                    <SidebarGlyph
                      name="stand"
                      :class="statusIconClass(standStatus(env).status)"
                      :title="standTitle(env)"
                    />
                    <span class="shrink-0">{{ env.name }}</span>
                    <span
                      v-if="standStatusText(standStatus(env))"
                      class="shrink-0 whitespace-nowrap text-[11px] font-medium"
                      :class="standStatus(env).status === 'running' ? 'text-amber-700' : 'text-red-700'"
                    >
                      {{ standStatusText(standStatus(env)) }}
                    </span>
                    <VacantBadge v-if="environmentIsVacant(env)" :days="vacantTtlDays(env)" compact class="ml-auto shrink-0" />
                    <span
                      class="max-w-[45%] shrink-0 truncate text-[10px] font-medium text-slate-500"
                      :class="environmentIsVacant(env) ? '' : 'ml-auto'"
                      :title="`owned_by: ${ownedBy(env)}`"
                    >
                      {{ ownedBy(env) }}
                    </span>
                  </RouterLink>
                </div>
                <div v-if="isStandOpen(env.name)" class="pb-1 pl-10" :class="nestGuide">
                  <template v-if="!store.snapshotsEnabled">
                    <p class="px-2 py-1 text-[11px] text-slate-500">Configured services</p>
                    <RouterLink
                      v-for="svc in store.servicesForEnvironment(env.name)"
                      :key="svc.name"
                      :to="keepWindow({ name: 'service-in-env', params: { envName: env.name, serviceName: svc.name } })"
                      class="block truncate rounded-lg px-2 py-1 text-xs text-slate-600 hover:bg-slate-100"
                      :class="{ 'bg-blue-50 font-semibold text-blue-800': isServiceActive(env.name, svc.name) }"
                    >{{ svc.name }}</RouterLink>
                  </template>
                  <p
                    v-else-if="standError(env.name)"
                    class="px-2 py-1 text-[11px] text-red-600"
                  >
                    {{ standError(env.name) }}
                  </p>
                  <p v-else-if="standLoading(env.name)" class="px-2 py-1" role="status">
                    <LoadingValue loading />
                  </p>
                  <p
                    v-else-if="!store.deployedApps(env.name).length && !store.deployedJobs(env.name).length"
                    class="px-2 py-1 text-[11px] text-slate-400"
                  >
                    Nothing deployed here
                  </p>
                  <template v-else>
                    <RouterLink
                      v-for="svc in withNamespaceLast(store.deployedApps(env.name))"
                      :key="svc.service"
                      :to="keepWindow({
                        name: 'service-in-env',
                        params: { envName: env.name, serviceName: svc.service },
                      })"
                      class="flex items-center gap-1.5 rounded-lg px-2 py-0.5 text-xs transition hover:bg-slate-100"
                      :class="
                        isServiceActive(env.name, svc.service)
                          ? 'bg-blue-50 font-semibold text-blue-800'
                          : isDeploying(env.name, svc.service)
                            ? 'text-amber-700'
                            : isRemoving(env.name, svc.service)
                              ? 'text-slate-400 line-through'
                              : serviceStillFailing(env.name, svc.service, store.redServices)
                                ? 'text-red-700'
                                : 'text-slate-600'
                      "
                      :title="serviceStateTitle(env.name, svc.service) || serviceRowTitle(env.name, svc.service)"
                    >
                      <SidebarGlyph
                        :name="sidebarServiceGlyph(svc.service, store.serviceTypeByName(svc.service))"
                        :class="
                          isDeploying(env.name, svc.service)
                            ? 'text-amber-500 motion-safe:animate-pulse'
                            : isRemoving(env.name, svc.service)
                              ? 'text-slate-400 motion-safe:animate-pulse'
                              : serviceStillFailing(env.name, svc.service, store.redServices)
                                ? 'text-red-500'
                                : ''
                        "
                      />
                      <span
                        class="min-w-0 truncate"
                        :class="
                          isDeploying(env.name, svc.service) || isRemoving(env.name, svc.service)
                            ? 'motion-safe:animate-pulse'
                            : ''
                        "
                      >{{ svc.service }}</span>
                      <span
                        v-if="applyLabel(svc).text"
                        class="ml-auto shrink-0 whitespace-nowrap text-[10px] tabular-nums"
                        :class="applyLabel(svc).failed ? 'font-semibold text-red-600' : 'text-slate-400'"
                        :title="applyLabel(svc).title"
                      >{{ applyLabel(svc).text }}</span>
                    </RouterLink>
                    <div v-if="store.deployedJobs(env.name).length" class="pt-0.5">
                      <button
                        type="button"
                        class="flex w-full items-center gap-1.5 rounded-lg px-2 py-0.5 text-left text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-400 transition hover:bg-slate-100"
                        :aria-expanded="isJobsOpen(env.name)"
                        :aria-label="
                          isJobsOpen(env.name) ? 'Hide jobs' : 'Show jobs'
                        "
                        @click.stop="toggleJobs(env.name)"
                      >
                        <svg
                          class="h-3 w-3 shrink-0 text-slate-400 transition-transform"
                          :class="isJobsOpen(env.name) ? 'rotate-90' : ''"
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
                        <span>Jobs</span>
                        <span class="ml-auto tabular-nums">{{ store.deployedJobs(env.name).length }}</span>
                      </button>
                      <div v-if="isJobsOpen(env.name)" class="pl-4" :class="nestGuide">
                        <RouterLink
                          v-for="svc in store.deployedJobs(env.name)"
                          :key="svc.service"
                          :to="keepWindow({
                            name: 'service-in-env',
                            params: { envName: env.name, serviceName: svc.service },
                          })"
                          class="flex items-center gap-1.5 rounded-lg px-2 py-0.5 text-xs transition hover:bg-slate-100"
                          :class="
                            isServiceActive(env.name, svc.service)
                              ? 'bg-blue-50 font-semibold text-blue-800'
                              : isDeploying(env.name, svc.service)
                                ? 'text-amber-700'
                                : isRemoving(env.name, svc.service)
                                  ? 'text-slate-400 line-through'
                                  : 'text-slate-600'
                          "
                          :title="serviceStateTitle(env.name, svc.service) || svc.service"
                        >
                          <SidebarGlyph
                            :name="sidebarServiceGlyph(svc.service, store.serviceTypeByName(svc.service))"
                            :class="
                              isDeploying(env.name, svc.service)
                                ? 'text-amber-500 motion-safe:animate-pulse'
                                : isRemoving(env.name, svc.service)
                                  ? 'text-slate-400 motion-safe:animate-pulse'
                                  : ''
                            "
                          />
                          <span
                            class="min-w-0 truncate"
                            :class="
                              isDeploying(env.name, svc.service) || isRemoving(env.name, svc.service)
                                ? 'motion-safe:animate-pulse'
                                : ''
                            "
                          >{{ svc.service }}</span>
                        </RouterLink>
                      </div>
                    </div>
                  </template>
                </div>
              </div>
            </div>
          </div>
          <p
            v-if="store.envQuery.trim() && !store.sidebarEnvironmentRows.length && store.loading.snapshotPlacements"
            class="px-2 py-3 text-center text-xs text-slate-400"
          >
            Looking up deployed services…
          </p>
          <p
            v-else-if="!store.sidebarEnvironmentRows.length"
            class="px-2 py-3 text-center text-xs text-slate-400"
          >
            No environments match
          </p>
        </div>
      </section>

      <section v-if="store.terraformStacks.length" class="mt-3 border-t border-slate-100 pt-3">
        <button
          :id="sidebarRowId(['terraform'])"
          type="button"
          class="flex w-full items-center gap-1.5 rounded-lg px-2 py-1.5 text-left transition hover:bg-slate-100"
          :aria-expanded="stacksOpen"
          title="Terraform stacks for each tenant. The same name under k8s is a cluster, not these stacks."
          @click="stacksOpen = !stacksOpen"
        >
          <svg
            class="h-3 w-3 shrink-0 text-slate-400 transition-transform"
            :class="stacksOpen ? 'rotate-90' : ''"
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
          <SidebarGlyph name="layers" class="text-slate-400" />
          <span class="min-w-0 truncate text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-400">
            terraform
          </span>
          <span class="ml-auto shrink-0 text-[10px] tabular-nums text-slate-400">
            {{ store.stackRows.reduce((sum, row) => sum + row.stacks.length, 0) }}
          </span>
        </button>
        <div v-if="stacksOpen" class="pt-1 pl-4" :class="nestGuide">
          <div v-for="row in store.stackRows" :key="`tf-${row.tenant}`" class="mb-1">
            <div class="flex items-center gap-1.5 px-2 py-1">
              <button
                type="button"
                class="flex h-3 w-3 shrink-0 items-center justify-center text-slate-400 transition hover:text-slate-600"
                :aria-expanded="isStackTenantOpen(row.tenant)"
                :aria-label="isStackTenantOpen(row.tenant) ? 'Hide stacks' : 'Show stacks'"
                @click="toggleStackTenant(row.tenant)"
              >
                <svg
                  class="h-3 w-3 transition-transform"
                  :class="isStackTenantOpen(row.tenant) ? 'rotate-90' : ''"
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
                :id="sidebarRowId(['terraform', row.tenant])"
                :to="stackTenantTo(row.tenant)"
                class="flex min-w-0 flex-1 items-center gap-1.5 rounded-lg px-1.5 py-0.5 transition hover:bg-slate-100"
                :class="isStackTenantActive(row.tenant) ? 'bg-blue-50 text-blue-800' : ''"
                :title="tenantDescription(row.tenant)"
              >
                <SidebarGlyph
                  name="building"
                  :class="statusIconClass(stackRollup(row).status)"
                  :title="tenantRollupTitle(stackRollup(row).status)"
                />
                <span
                  class="min-w-0 truncate text-[10px] font-semibold uppercase tracking-[0.2em]"
                  :class="isStackTenantActive(row.tenant) ? 'text-blue-800' : 'text-slate-400'"
                  :title="row.tenant"
                >
                  {{ row.tenant }}
                </span>
                <span
                  v-if="stackRollup(row).text"
                  class="shrink-0 whitespace-nowrap text-[11px] font-medium text-red-700"
                >{{ stackRollup(row).text }}</span>
                <span class="ml-auto shrink-0 text-[10px] tabular-nums text-slate-400">
                  {{ row.stacks.length }}
                </span>
              </RouterLink>
            </div>
            <div v-if="isStackTenantOpen(row.tenant)" class="pb-1 pl-10" :class="nestGuide">
              <RouterLink
                v-for="stack in row.stacks"
                :key="stack.id"
                :id="sidebarRowId(['terraform', row.tenant, stack.id])"
                :to="stackTo(row.tenant, stack.id)"
                class="flex items-center gap-1.5 rounded-lg px-2 py-0.5 text-[13px] transition hover:bg-slate-100"
                :class="isStackActive(row.tenant, stack.id) ? 'bg-blue-50 font-semibold text-blue-800' : 'text-slate-700'"
                :title="stack.description || stack.id"
              >
                <SidebarGlyph
                  name="stack"
                  :class="statusIconClass(stackLamp(stack, row.tenant))"
                  :title="stackLampTitle(stackLamp(stack, row.tenant))"
                />
                <span class="min-w-0 truncate">{{ stack.id }}</span>
                <DriftBadge
                  v-for="badge in stackDriftBadges(row.tenant, stack.id)"
                  :key="badge.kind"
                  :badge="badge"
                  compact
                  class="shrink-0"
                />
                <span
                  v-if="stackApply(stack, row.tenant).text"
                  class="ml-auto shrink-0 whitespace-nowrap text-[10px] tabular-nums"
                  :class="
                    stackApply(stack, row.tenant).failed
                      ? 'font-semibold text-red-600'
                      : stackLamp(stack, row.tenant) === 'running'
                        ? 'font-semibold text-amber-700'
                        : 'text-slate-400'
                  "
                  :title="stackApply(stack, row.tenant).title"
                >{{ stackApply(stack, row.tenant).text }}</span>
              </RouterLink>
            </div>
          </div>
          <p v-if="!store.stackRows.length" class="px-2 py-3 text-center text-xs text-slate-400">
            No stacks match
          </p>
        </div>
      </section>
      <section v-if="store.ansibleInventories.length" class="mt-3 border-t border-slate-100 pt-3">
        <button
          :id="sidebarRowId(['ansible'])"
          type="button"
          class="flex w-full items-center gap-1.5 rounded-lg px-2 py-1.5 text-left transition hover:bg-slate-100"
          :aria-expanded="inventoriesOpen"
          title="Ansible inventories. The lamp is the last apply against the inventory; a check does not paint it."
          @click="inventoriesOpen = !inventoriesOpen"
        >
          <svg
            class="h-3 w-3 shrink-0 text-slate-400 transition-transform"
            :class="inventoriesOpen ? 'rotate-90' : ''"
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
          <SidebarGlyph name="server" class="text-slate-400" />
          <span class="min-w-0 truncate text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-400">
            ansible
          </span>
          <span class="ml-auto shrink-0 text-[10px] tabular-nums text-slate-400">
            {{ inventoryList.length }}
          </span>
        </button>
        <div v-if="inventoriesOpen" class="pt-1 pl-4" :class="nestGuide">
          <div v-for="inventory in inventoryList" :key="`ans-${inventory.name}`">
            <div class="flex items-center gap-1.5 px-2 py-1">
              <button
                v-if="inventory.hosts.length"
                type="button"
                class="flex h-3 w-3 shrink-0 items-center justify-center text-slate-400 transition hover:text-slate-600"
                :aria-expanded="isInventoryOpen(inventory.name)"
                :aria-label="isInventoryOpen(inventory.name) ? 'Hide nodes' : 'Show nodes'"
                @click="toggleInventory(inventory.name)"
              >
                <svg
                  class="h-3 w-3 transition-transform"
                  :class="isInventoryOpen(inventory.name) ? 'rotate-90' : ''"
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
              <span v-else class="h-3 w-3 shrink-0" aria-hidden="true"></span>
              <RouterLink
                :id="sidebarRowId(['ansible', inventory.name])"
                :to="inventoryTo(inventory.name)"
                class="flex min-w-0 flex-1 items-center gap-1.5 rounded-lg px-1.5 py-0.5 text-[13px] transition hover:bg-slate-100"
                :class="isInventoryActive(inventory.name) ? 'bg-blue-50 font-semibold text-blue-800' : 'text-slate-700'"
                :title="inventory.description || inventory.name"
              >
                <SidebarGlyph
                  name="hosts"
                  :class="statusIconClass(inventory.status)"
                  :title="inventoryLampTitle(inventory.status)"
                />
                <span class="shrink-0">{{ inventory.name }}</span>
                <span
                  v-if="inventoryStatusText(inventory)"
                  class="shrink-0 whitespace-nowrap text-[11px] font-medium"
                  :class="inventory.status === 'running' ? 'text-amber-700' : 'text-red-700'"
                >{{ inventoryStatusText(inventory) }}</span>
                <span
                  class="ml-auto max-w-[45%] shrink-0 truncate text-[10px] font-medium text-slate-500"
                  :title="inventory.dynamic ? 'Hosts come from NetBox, not from the inventory file' : undefined"
                >{{ inventory.dynamic ? "netbox" : countPhrase(inventory.hosts.length, "node", "nodes") }}</span>
              </RouterLink>
            </div>
            <div v-if="isInventoryOpen(inventory.name)" class="pb-1 pl-10" :class="nestGuide">
              <RouterLink
                v-for="host in inventory.hosts"
                :key="host.name"
                :to="hostTo(inventory.name, host.name)"
                class="flex items-center gap-1.5 rounded-lg px-2 py-0.5 text-xs transition hover:bg-slate-100"
                :class="
                  isHostActive(inventory.name, host.name)
                    ? 'bg-blue-50 font-semibold text-blue-800'
                    : host.status === 'failed'
                      ? 'text-red-700'
                      : 'text-slate-600'
                "
                :title="hostTitle(host)"
              >
                <SidebarGlyph
                  name="server"
                  :class="statusIconClass(host.status)"
                />
                <span class="min-w-0 truncate">{{ host.name }}</span>
                <span
                  v-if="hostConverge(host).text"
                  class="ml-auto shrink-0 whitespace-nowrap text-[10px] tabular-nums"
                  :class="convergeTextClass(host.status)"
                  :title="hostConverge(host).title"
                >{{ hostConverge(host).text }}</span>
              </RouterLink>
            </div>
          </div>
          <p v-if="!inventoryList.length" class="px-2 py-3 text-center text-xs text-slate-400">
            No inventories match
          </p>
        </div>
      </section>
    </nav>
  </div>
</template>

<script setup>
import { LABELS } from "@/utils/labels";
import { computed, nextTick, ref, watch } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useCatalogStore } from "@/stores/catalogStore";
import DriftBadge from "@/components/DriftBadge.vue";
import LoadingValue from "@/components/LoadingValue.vue";
import SidebarGlyph from "@/components/SidebarGlyph.vue";
import VacantBadge from "@/components/VacantBadge.vue";
import { driftBadges, environmentIsVacant, environmentOwner, environmentStandStatus, formatTime, relativeTime, stackLamp, stackLampTitle, vacantTtlDays } from "@/utils/format";
import { serviceApplyLabel, stackApplyLabel } from "@/utils/sidebarServiceApply";
import { sidebarServiceGlyph, withNamespaceLast } from "@/utils/sidebarGlyph";
import { standDotTitle } from "@/utils/standLamp";
import { deployingServices, removingServices, runningStandChange } from "@/utils/standChange";
import { stackPageTo, stackTenantPageTo } from "@/utils/stackPage";
import { keepPageWindow } from "@/utils/opsDays";
import { tenantRollup, tenantRollupTitle } from "@/utils/tenantRollup";
import { ansibleHostPageTo, ansibleInventoryPageTo, hostConvergeLabel, hostTitle, inventoryLampTitle, inventoryRows, inventoryStatusText } from "@/utils/ansibleInventory";
import { sidebarRowId } from "@/utils/pagePath";
import { sidebarFocusRequest } from "@/utils/sidebarFocus";
import { serviceStillFailing } from "@/utils/redPairs";

const store = useCatalogStore();
const nestGuide =
  "relative before:pointer-events-none before:absolute before:inset-y-0 before:left-[14px] before:w-px before:bg-slate-200 before:content-['']";
const route = useRoute();
const envExpanded = ref(new Set());
const standExpanded = ref(new Set());
const jobsExpanded = ref(new Set());
const jobsHidden = ref(new Set());
const stackExpanded = ref(new Set());
const k8sOpen = ref(true);
const stacksOpen = ref(false);
const inventoriesOpen = ref(false);
const inventoryExpanded = ref(new Set());
/** Set by Collapse all. The same place leaves the tree folded; another place clears it. */
const treeHeld = ref(false);
const inventoryList = computed(() => inventoryRows(store.ansibleInventories, store.envQuery));
const treeOpen = computed(
  () =>
    k8sOpen.value ||
    stacksOpen.value ||
    inventoriesOpen.value ||
    envExpanded.value.size > 0 ||
    standExpanded.value.size > 0 ||
    jobsExpanded.value.size > 0 ||
    stackExpanded.value.size > 0 ||
    inventoryExpanded.value.size > 0
);

if (store.envScope === "deployed") store.ensureSnapshotPlacements();

watch(
  () =>
    [
      route.name,
      route.params.envName,
      route.params.tenant,
      route.params.stackId,
      route.params.inventory,
      route.params.host,
      route.query.kind,
      route.query.stack,
      route.query.tenant,
      route.query.inventory,
    ].join("|"),
  () => {
    treeHeld.value = false;
  }
);

watch(
  () => (route.name === "ansible-host" || route.name === "ansible-inventory" ? route.params.inventory : ""),
  (name) => {
    if (!name) return;
    if (treeHeld.value) return;
    inventoriesOpen.value = true;
    setIn(inventoryExpanded, name, true);
  },
  { immediate: true }
);

function countPhrase(count, singular, plural) {
  return `${count} ${count === 1 ? singular : plural}`;
}

/** The status colour on a row's own icon. A selected row stays blue in its name, not in this icon. */
function statusIconClass(status) {
  if (status === "failed") return "text-red-500";
  if (status === "running") return "text-amber-500";
  if (status === "ok") return "text-emerald-500";
  return "text-slate-400";
}

function ownedBy(env) {
  return environmentOwner(env).name;
}

/** The time on the right of a leaf row: red when failed, amber while running. */
function convergeTextClass(status) {
  if (status === "failed") return "font-semibold text-red-600";
  if (status === "running") return "font-semibold text-amber-700";
  return "text-slate-400";
}

function standStatus(env) {
  return environmentStandStatus(env, store);
}

function standStatusText(stand) {
  if (stand?.status === "running") return "running";
  if (stand?.status !== "failed") return "";
  const failing = stand?.failing?.length || 0;
  return failing > 0 ? `${failing} failing` : "failed";
}

/** A k8s tenant row: the dot and `N failing` rolled up from its stands, like an inventory from its nodes. */
function k8sRollup(row) {
  return tenantRollup(row.environments.map((env) => standStatus(env).status));
}

/** A terraform tenant row, rolled up from its stacks. */
function stackRollup(row) {
  return tenantRollup(row.stacks.map((stack) => stackLamp(stack, row.tenant)));
}

function standTitle(env) {
  return standDotTitle(env, standStatus(env));
}

function serviceRowTitle(environment, service) {
  if (!serviceStillFailing(environment, service, store.redServices)) return service;
  return `${service} — last apply failed`;
}

/** "16h ago" or "failed 2h ago" for a stand's service row; empty when the index has no time. */
function applyLabel(row) {
  return serviceApplyLabel(row, relativeTime, formatTime);
}

/** Last deploy or destroy of this stack in this tenant, already on the stack row. */
function stackApply(stack, tenant) {
  return stackApplyLabel(
    stack?.last_by_tenant?.[tenant]?.last_mutating_operation,
    relativeTime,
    formatTime,
    stackLamp(stack, tenant)
  );
}

/** Nightly scan findings for this stack in this tenant. Unscanned stacks show none. */
function stackDriftBadges(tenant, stackId) {
  return driftBadges(store.driftForStack(tenant, stackId));
}

/** ArrangerConf.TENANTS description, already on the catalog tenant row. */
function tenantDescription(tenant) {
  const text =
    typeof tenant === "string"
      ? store.tenants.find((row) => row.name === tenant)?.description
      : tenant?.description;
  const trimmed = String(text || "").trim();
  return trimmed || undefined;
}

function isActive(envName) {
  return route.params.envName === envName;
}

function isServiceActive(envName, serviceName) {
  return (
    route.name === "service-in-env" &&
    route.params.envName === envName &&
    route.params.serviceName === serviceName
  );
}

/** Every service and job the stand lists, which an `all-services` run marks as a whole. */
function standServiceNames(envName) {
  return [...store.deployedApps(envName), ...store.deployedJobs(envName)].map((svc) => svc.service);
}

/** Services each stand's running apply is rolling out, from the stand list the page already polls. */
const deployingByStand = computed(() => {
  const byStand = new Map();
  for (const env of store.environments) {
    if (!runningStandChange(env)) continue;
    const names = deployingServices(env, Date.now(), standServiceNames(env.name));
    if (names.size) byStand.set(env.name, names);
  }
  return byStand;
});

/** Services each stand's running delete is removing: grey, struck through, never red. */
const removingByStand = computed(() => {
  const byStand = new Map();
  for (const env of store.environments) {
    if (!runningStandChange(env)) continue;
    const names = removingServices(env, Date.now(), standServiceNames(env.name));
    if (names.size) byStand.set(env.name, names);
  }
  return byStand;
});

function isDeploying(envName, serviceName) {
  return deployingByStand.value.get(envName)?.has(serviceName) || false;
}

function isRemoving(envName, serviceName) {
  return removingByStand.value.get(envName)?.has(serviceName) || false;
}

/** Hover on a service that is being rolled out or removed; empty otherwise. */
function serviceStateTitle(envName, serviceName) {
  if (isDeploying(envName, serviceName)) return "Deploying now";
  if (isRemoving(envName, serviceName)) return "Removing now";
  return "";
}

function isStandOpen(envName) {
  if (standExpanded.value.has(envName)) return true;
  const query = store.envQuery.trim().toLowerCase();
  if (!query) return false;
  return store
    .deployedServices(envName)
    .some((row) => row.service.toLowerCase().includes(query));
}

function standLoading(envName) {
  return !store.k8sStateErrors[envName] && !(envName in store.k8sStateByEnv);
}

function standError(envName) {
  return store.k8sStateErrors[envName] || null;
}

function toggleStand(envName) {
  toggleSet(standExpanded, envName);
  if (standExpanded.value.has(envName)) {
    store.ensureEnvironmentK8sState(envName);
  }
}

function setIn(open, name, present) {
  const next = new Set(open.value);
  if (present) next.add(name);
  else next.delete(name);
  open.value = next;
}

function jobsAutoOpen(envName) {
  const query = store.envQuery.trim().toLowerCase();
  if (query && store.deployedJobs(envName).some((row) => row.service.toLowerCase().includes(query))) {
    return true;
  }
  return (
    route.name === "service-in-env" &&
    route.params.envName === envName &&
    store.deployedJobs(envName).some((row) => row.service === route.params.serviceName)
  );
}

function isJobsOpen(envName) {
  if (jobsHidden.value.has(envName)) return false;
  if (jobsExpanded.value.has(envName)) return true;
  return jobsAutoOpen(envName);
}

function toggleJobs(envName) {
  const hide = isJobsOpen(envName);
  setIn(jobsHidden, envName, hide);
  setIn(jobsExpanded, envName, !hide);
}

/** Another stand, service or stack keeps the window of the page the reader is on. */
function keepWindow(to) {
  return keepPageWindow(to, route);
}

function stackTo(tenant, stackId) {
  return keepWindow(stackPageTo(tenant, stackId));
}

function stackTenantTo(tenant) {
  return keepWindow(stackTenantPageTo(tenant));
}

/** The tenant's own page, or the journal filtered to its terraform without a stack. */
function isStackTenantActive(tenant) {
  if (route.name === "tenant-stacks") return route.params.tenant === tenant;
  return (
    route.name === "operations" &&
    route.query.kind === "terraform" &&
    !route.query.stack &&
    route.query.tenant === tenant
  );
}

function isStackActive(tenant, stackId) {
  if (route.name === "stack") {
    return route.params.tenant === tenant && route.params.stackId === stackId;
  }
  return (
    route.name === "operations" &&
    route.query.kind === "terraform" &&
    route.query.stack === stackId &&
    route.query.tenant === tenant
  );
}

function inventoryTo(name) {
  return keepWindow(ansibleInventoryPageTo(name));
}

/** The group's page, or the journal filtered to it. */
function isInventoryActive(name) {
  return (
    (route.name === "ansible-inventory" && route.params.inventory === name) ||
    (route.name === "operations" && route.query.kind === "ansible" && route.query.inventory === name)
  );
}

function hostTo(inventory, host) {
  return keepWindow(ansibleHostPageTo(inventory, host));
}

function isHostActive(inventory, host) {
  return (
    route.name === "ansible-host" &&
    route.params.inventory === inventory &&
    route.params.host === host
  );
}

/** When this node last converged successfully, already on the host row. */
function hostConverge(host) {
  return hostConvergeLabel(host, relativeTime, formatTime);
}

function isInventoryOpen(name) {
  return inventoryExpanded.value.has(name);
}

function toggleInventory(name) {
  toggleSet(inventoryExpanded, name);
}

/** Last apply against this inventory, already on the inventory row. */
function isEnvOpen(tenantName) {
  // A filter that hid every row would be a dead control.
  if (store.envQuery.trim()) return true;
  return envExpanded.value.has(tenantName);
}

function isStackTenantOpen(tenantName) {
  if (store.envQuery.trim()) return true;
  return stackExpanded.value.has(tenantName);
}

function toggleSet(open, tenantName) {
  const next = new Set(open.value);
  if (next.has(tenantName)) next.delete(tenantName);
  else next.add(tenantName);
  open.value = next;
}

function toggleEnv(tenantName) {
  toggleSet(envExpanded, tenantName);
}
function toggleStackTenant(tenantName) {
  toggleSet(stackExpanded, tenantName);
}

function collapseAll() {
  k8sOpen.value = false;
  stacksOpen.value = false;
  inventoriesOpen.value = false;
  envExpanded.value = new Set();
  standExpanded.value = new Set();
  jobsExpanded.value = new Set();
  jobsHidden.value = new Set();
  stackExpanded.value = new Set();
  inventoryExpanded.value = new Set();
  treeHeld.value = true;
}

watch(
  () => store.envQuery,
  (query) => {
    if (!query.trim()) return;
    k8sOpen.value = true;
    if (store.stackRows.length) stacksOpen.value = true;
    if (store.ansibleInventories.length) inventoriesOpen.value = true;
    store.ensureSnapshotPlacements();
  }
);

watch(
  () => [
    route.name,
    route.params.tenant,
    route.params.stackId,
    route.query.stack,
    route.query.tenant,
    route.query.kind,
  ],
  () => {
    const onStackPage =
      (route.name === "stack" && route.params.stackId) || route.name === "tenant-stacks";
    const onStackFeed =
      route.name === "operations" && route.query.kind === "terraform" && route.query.stack;
    if (!onStackPage && !onStackFeed) return;
    if (treeHeld.value) return;
    const tenant = onStackPage ? route.params.tenant : route.query.tenant;
    stacksOpen.value = true;
    if (!tenant || stackExpanded.value.has(tenant)) return;
    stackExpanded.value = new Set(stackExpanded.value).add(tenant);
  },
  { immediate: true }
);

watch(sidebarFocusRequest, async (target) => {
  if (!target?.id) return;
  if (target.section === "k8s") {
    k8sOpen.value = true;
    if (target.tenant) setIn(envExpanded, target.tenant, true);
    if (target.env) {
      setIn(standExpanded, target.env, true);
      store.ensureEnvironmentK8sState(target.env);
    }
  }
  if (target.section === "terraform") {
    stacksOpen.value = true;
    if (target.tenant) setIn(stackExpanded, target.tenant, true);
  }
  if (target.section === "ansible") {
    inventoriesOpen.value = true;
    if (target.inventory && target.host) setIn(inventoryExpanded, target.inventory, true);
  }
  await nextTick();
  const row = document.getElementById(target.id);
  if (!row) return;
  row.scrollIntoView({ block: "nearest" });
  row.focus({ preventScroll: true });
});

watch(
  () => [route.params.envName, store.environments],
  ([envName]) => {
    if (!envName) return;
    if (treeHeld.value) return;
    k8sOpen.value = true;
    const tenant = store.environments.find((env) => env.name === envName)?.tenant;
    if (tenant && !envExpanded.value.has(tenant)) {
      envExpanded.value = new Set(envExpanded.value).add(tenant);
    }
    if (!standExpanded.value.has(envName)) {
      standExpanded.value = new Set(standExpanded.value).add(envName);
    }
    store.ensureEnvironmentK8sState(envName);
  },
  { immediate: true }
);
</script>
