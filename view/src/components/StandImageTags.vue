<template>
  <div v-if="lines.length" class="mt-3 inline-block max-w-full rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2">
    <div class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Images</div>
    <div
      v-for="line in lines"
      :key="line.name || 'tags'"
      class="mt-1.5 flex flex-wrap items-center gap-x-1.5 gap-y-1"
    >
      <span v-if="line.name" class="inline-flex shrink-0 items-center gap-1">
        <span
          class="rounded border border-slate-300 bg-white px-1.5 py-px font-mono text-[11px] font-semibold leading-4 text-slate-800"
        >{{ line.name }}</span>
        <CopyName :value="line.name" icon-only />
      </span>
      <span
        v-if="line.primary"
        class="shrink-0 rounded bg-blue-50 px-1.5 py-px font-mono text-[11px] font-medium leading-4 text-blue-700"
      >
        <a
          v-if="tagHref(line.primary)"
          :href="tagHref(line.primary)"
          target="_blank"
          rel="noopener noreferrer"
          class="hover:underline"
          :title="tagTitle(line.primary)"
        >{{ line.primary }}</a>
        <span v-else>{{ line.primary }}</span>
      </span>
      <template v-if="line.rest.length">
        <button
          type="button"
          class="shrink-0 rounded border border-dashed border-slate-300 px-1 py-px font-mono text-[11px] leading-4 text-slate-500 hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-sky-400"
          :popovertarget="moreId(line)"
          popovertargetaction="toggle"
          :aria-label="`${line.rest.length} more image tags`"
          :title="line.rest.join('\n')"
        >
          +{{ line.rest.length }}
        </button>
        <div
          :id="moreId(line)"
          popover="auto"
          role="tooltip"
          class="m-0 rounded-md border border-slate-200 bg-white px-3 py-2 text-left font-mono text-[11px] text-slate-700 shadow-sm"
          style="position-area: bottom span-right; position-try-fallbacks: flip-block"
        >
          <div v-for="tag in line.rest" :key="tag">
            <a
              v-if="tagHref(tag)"
              :href="tagHref(tag)"
              target="_blank"
              rel="noopener noreferrer"
              class="hover:underline"
              :title="tagTitle(tag)"
            >{{ tag }}</a>
            <span v-else>{{ tag }}</span>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";
import CopyName from "@/components/CopyName.vue";
import { gitlabHrefForImageTag, gitlabRepoForService, imageGitSha } from "@/utils/format";
import { isGitShaTag, isSemverTag } from "@/utils/gitlabRef";
import { standImageLines } from "@/utils/standTags";

const props = defineProps({
  tags: { type: Array, default: () => [] },
  serviceName: { type: String, default: null },
  images: { type: Array, default: () => [] },
  repos: { type: Array, default: () => [] },
});

const lines = computed(() => standImageLines(props.images, props.tags));

function repo() {
  return gitlabRepoForService(props.repos, props.serviceName);
}

function tagHref(tag) {
  if (!isGitShaTag(tag) && !isSemverTag(tag)) return "";
  return gitlabHrefForImageTag(repo(), tag, props.tags);
}

function tagTitle(tag) {
  const href = tagHref(tag);
  const sha = imageGitSha(props.tags);
  if (href && sha) return `Source at ${sha}`;
  if (href) return `Source at ${tag}`;
  return undefined;
}

function moreId(line) {
  const name = line.name || props.serviceName || "image";
  return `more-image-tags-${name}`.replace(/[^\w-]/g, "_");
}
</script>
