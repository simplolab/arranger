<template>
  <li class="relative text-xs transition hover:bg-slate-100">
    <RouterLink
      :to="{ name: 'service-in-env', params: { envName, serviceName: service.service } }"
      class="absolute inset-0"
      :aria-label="service.service"
    />
    <div class="pointer-events-none relative z-10 items-center py-1" :class="gridClass">
      <CopyName
        :value="service.service"
        class="font-medium"
        :class="
          deploying
            ? 'motion-safe:animate-pulse text-amber-700'
            : removing
              ? 'motion-safe:animate-pulse text-slate-400 line-through'
              : 'text-slate-800'
        "
      />
      <span
        class="flex min-w-0 flex-nowrap items-center gap-1 overflow-hidden"
        aria-label="image tags"
      >
        <span
          v-for="tag in tags"
          :key="tag"
          class="shrink-0 rounded bg-blue-50 px-1.5 py-px font-mono text-[11px] font-medium leading-4 text-blue-700"
        >
          <a
            v-if="imageTagHref(tag)"
            :href="imageTagHref(tag)"
            target="_blank"
            rel="noopener noreferrer"
            class="pointer-events-auto hover:underline"
            :title="imageTagTitle(tag)"
          >{{ tag }}</a>
          <span v-else :title="imageTagsTitle(service.image_tags) || undefined">{{ tag }}</span>
        </span>
        <template v-if="hiddenTags.length">
          <button
            type="button"
            class="pointer-events-auto relative z-10 shrink-0 rounded border border-dashed border-slate-300 px-1 py-px font-mono text-[11px] leading-4 text-slate-500 hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-sky-400"
            :popovertarget="moreId"
            popovertargetaction="toggle"
            :aria-label="`${hiddenTags.length} more image tags`"
          >
            +{{ hiddenTags.length }}
          </button>
          <div
            :id="moreId"
            popover="auto"
            role="tooltip"
            class="pointer-events-auto m-0 rounded-md border border-slate-200 bg-white px-3 py-2 text-left font-mono text-[11px] text-slate-700 shadow-sm"
            style="position-area: bottom span-right; position-try-fallbacks: flip-block"
          >
            <div v-for="tag in hiddenTags" :key="tag">{{ tag }}</div>
          </div>
        </template>
      </span>
      <span
        v-if="arrangerShort"
        class="shrink-0 justify-self-end rounded bg-slate-100 px-1.5 py-px font-mono text-[11px] font-medium leading-4 text-slate-600"
        aria-label="arranger"
      >
        <a
          v-if="arrangerUrl"
          :href="arrangerUrl"
          target="_blank"
          rel="noopener noreferrer"
          class="pointer-events-auto hover:underline"
          :title="`Source at ${service.arranger_git_ref}`"
        >{{ arrangerShort }}</a>
        <span v-else :title="service.arranger_git_ref || undefined">{{ arrangerShort }}</span>
      </span>
    </div>
  </li>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";
import CopyName from "@/components/CopyName.vue";
import { useCatalogStore } from "@/stores/catalogStore";
import {
  ARRANGER_GITLAB_REPO,
  gitlabHrefForImageTag,
  gitlabRepoFromUrls,
  gitlabTreeHref,
  hiddenImageTags,
  imageGitSha,
  imageTagsTitle,
  shortGitRef,
  visibleImageTags,
} from "@/utils/format";

const props = defineProps({
  service: { type: Object, required: true },
  envName: { type: String, required: true },
  gridClass: { type: String, required: true },
  /** A running apply on this stand is rolling this service out: the name pulses amber. */
  deploying: { type: Boolean, default: false },
  /** A running delete is removing this service: grey, struck through, pulsing. */
  removing: { type: Boolean, default: false },
});

const store = useCatalogStore();

const tags = computed(() => visibleImageTags(props.service.image_tags, props.envName));
const hiddenTags = computed(() => hiddenImageTags(props.service.image_tags, props.envName));
const moreId = computed(() => `more-tags-${props.envName}-${props.service.service}`.replace(/[^\w-]/g, "_"));

const arrangerShort = computed(() => shortGitRef(props.service.arranger_git_ref));
const arrangerUrl = computed(() =>
  gitlabTreeHref(ARRANGER_GITLAB_REPO, props.service.arranger_git_ref)
);

function serviceRepo() {
  const row = store.services.find((item) => item.name === props.service.service);
  return gitlabRepoFromUrls(row?.repo_urls);
}

function imageTagHref(tag) {
  return gitlabHrefForImageTag(serviceRepo(), tag, props.service.image_tags);
}

function imageTagTitle(tag) {
  const sha = imageGitSha(props.service.image_tags);
  const where = sha ? `Source at ${sha}` : `Source at ${tag}`;
  const list = imageTagsTitle(props.service.image_tags);
  return list ? `${where}\n${list}` : where;
}
</script>
