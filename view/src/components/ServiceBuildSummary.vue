<template>
  <section class="card px-5 py-4" aria-labelledby="recent-builds-title">
    <h2 id="recent-builds-title" class="text-sm font-semibold text-slate-800">
      Recent builds ({{ recentBuilds.length }})
      <InfoTip class="ml-1">The last {{ MAX_RECENT }} successful builds of the image this service runs, from the last {{ BUILD_WINDOW_DAYS }} days. A build journaled under another service is listed when it pushed that image. Failed builds are not listed.</InfoTip>
    </h2>

    <p v-if="!windowedBuilds.length" class="mt-3 text-xs text-slate-400">
      No successful builds in the last {{ BUILD_WINDOW_DAYS }} days
    </p>

    <div
      v-else
      class="custom-scrollbar mt-3 overflow-x-auto"
      role="region"
      aria-labelledby="recent-builds-title"
      tabindex="0"
    >
      <table class="w-max max-w-full text-xs">
        <thead>
          <tr class="text-left text-[10px] uppercase tracking-wider text-slate-400">
            <th scope="col" class="whitespace-nowrap py-1 pr-6 font-semibold">Image</th>
            <th scope="col" class="whitespace-nowrap py-1 pr-6 font-semibold">Tag</th>
            <th scope="col" class="whitespace-nowrap py-1 pr-6 font-semibold">When</th>
            <th scope="col" class="whitespace-nowrap py-1 font-semibold">Logs</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="op in recentBuilds"
            :key="op.operation_id"
            class="border-t border-slate-100 transition"
            :class="selectedId === op.operation_id ? 'bg-blue-50/80' : 'hover:bg-slate-100'"
          >
            <th scope="row" class="whitespace-nowrap py-1.5 pr-6 text-left font-medium">
              <button
                type="button"
                class="text-left"
                @click="$emit('open', op.operation_id)"
              >
                <span class="font-mono text-[11px] font-medium text-slate-800">
                  {{ buildImageName(op) || buildTagFold(op).primary || "build" }}
                </span>
              </button>
            </th>
            <td class="whitespace-nowrap py-1.5 pr-6">
              <span v-if="buildImageName(op) && buildTagFold(op).primary" class="flex flex-nowrap items-center gap-1">
                <span class="shrink-0 rounded bg-blue-50 px-1.5 py-px font-mono text-[11px] font-medium leading-4 text-blue-700">
                  <a
                    v-if="tagHref(buildTagFold(op).primary, op)"
                    :href="tagHref(buildTagFold(op).primary, op)"
                    :title="gitlabAtTitle(buildTagFold(op).primary, buildImageTags(op))"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="hover:underline"
                  >{{ buildTagFold(op).primary }}</a>
                  <span v-else>{{ buildTagFold(op).primary }}</span>
                </span>
                <template v-if="buildTagFold(op).rest.length">
                  <button
                    type="button"
                    class="shrink-0 rounded border border-dashed border-slate-300 px-1 py-px font-mono text-[11px] leading-4 text-slate-500 hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-sky-400"
                    :popovertarget="moreId(op)"
                    popovertargetaction="toggle"
                    :aria-label="`${buildTagFold(op).rest.length} more image tags`"
                    :title="buildTagFold(op).rest.join('\n')"
                  >
                    +{{ buildTagFold(op).rest.length }}
                  </button>
                  <div
                    :id="moreId(op)"
                    popover="auto"
                    role="tooltip"
                    class="m-0 rounded-md border border-slate-200 bg-white px-3 py-2 text-left font-mono text-[11px] text-slate-700 shadow-sm"
                    style="position-area: bottom span-right; position-try-fallbacks: flip-block"
                  >
                    <div v-for="tag in buildTagFold(op).rest" :key="tag">
                      <a
                        v-if="tagHref(tag, op)"
                        :href="tagHref(tag, op)"
                        :title="gitlabAtTitle(tag, buildImageTags(op))"
                        target="_blank"
                        rel="noopener noreferrer"
                        class="hover:underline"
                      >{{ tag }}</a>
                      <span v-else>{{ tag }}</span>
                    </div>
                  </div>
                </template>
              </span>
              <span v-else class="text-slate-400">—</span>
            </td>
            <td class="whitespace-nowrap py-1.5 pr-6 text-slate-600">
              <button
                type="button"
                class="text-left hover:text-blue-700 hover:underline"
                @click="$emit('open', op.operation_id)"
              >
                {{ relativeTime(op.occurred_at) }}
              </button>
            </td>
            <td class="whitespace-nowrap py-1.5">
              <span class="flex flex-wrap items-center gap-1">
                <CodebuildPills :op="op" />
              </span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { computed } from "vue";
import CodebuildPills from "@/components/CodebuildPills.vue";
import InfoTip from "@/components/InfoTip.vue";
import { gitlabHrefForImageTag, gitlabRepoForService, buildImageName, buildImageTags, catalogImageNames, displayStatus, isWithinDays, relativeTime } from "@/utils/format";
import { preferCatalogImageBuilds } from "@/utils/catalogLastBuild";
import { gitlabAtTitle, isGitShaTag, isSemverTag } from "@/utils/gitlabRef";

const BUILD_WINDOW_DAYS = 30;
const MAX_RECENT = 5;

const props = defineProps({
  builds: { type: Array, default: () => [] },
  selectedId: { type: String, default: null },
  repos: { type: Array, default: () => [] },
  serviceName: { type: String, default: "" },
});

defineEmits(["open"]);

const windowedBuilds = computed(() => {
  const succeeded = props.builds.filter(
    (op) => isWithinDays(op, BUILD_WINDOW_DAYS) && displayStatus(op) === "succeeded"
  );
  return preferCatalogImageBuilds(succeeded, catalogImageNames(props.repos));
});
const recentBuilds = computed(() => windowedBuilds.value.slice(0, MAX_RECENT));

function buildTagFold(op) {
  const tags = buildImageTags(op);
  return { primary: tags[0] || null, rest: tags.slice(1) };
}

function tagHref(tag, op) {
  if (!isGitShaTag(tag) && !isSemverTag(tag)) return "";
  return gitlabHrefForImageTag(
    gitlabRepoForService(props.repos, props.serviceName),
    tag,
    buildImageTags(op)
  );
}

function moreId(op) {
  return `more-build-tags-${op.operation_id || "build"}`.replace(/[^\w-]/g, "_");
}
</script>
