<template>
  <div class="relative inline-flex min-w-56 shrink-0 text-xs font-semibold">
    <input
      type="text"
      role="combobox"
      name="by"
      :aria-label="label"
      :aria-expanded="open ? 'true' : 'false'"
      :aria-controls="listId"
      aria-autocomplete="list"
      :aria-activedescendant="activeOptionId"
      autocomplete="off"
      spellcheck="false"
      placeholder="All users"
      :value="text"
      class="w-full rounded-lg border border-slate-200 bg-white py-2 pl-3 pr-3 text-xs font-semibold text-slate-900 outline-none placeholder:text-slate-900 focus:ring-2 focus:ring-blue-500"
      :class="text ? 'font-mono' : ''"
      @focus="open = true"
      @input="onInput"
      @keydown.down.prevent="move(1)"
      @keydown.up.prevent="move(-1)"
      @keydown.enter.prevent="choose"
      @keydown.esc.prevent="cancel"
      @blur="cancel"
    />
    <ul
      v-if="open"
      :id="listId"
      role="listbox"
      :aria-label="`${label} names`"
      class="absolute left-0 top-full z-20 mt-1 max-h-72 w-full min-w-64 overflow-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg"
    >
      <li
        v-for="(option, index) in options"
        :id="optionId(index)"
        :key="option.value || '__all'"
        role="option"
        :aria-selected="index === active ? 'true' : 'false'"
        class="flex cursor-pointer items-center justify-between gap-3 px-3 py-1.5"
        :class="index === active ? 'bg-blue-50 text-blue-800' : 'text-slate-700'"
        @mousedown.prevent="pick(option.value)"
        @mouseenter="active = index"
      >
        <span class="truncate" :class="option.value ? 'font-mono' : ''">{{ option.label }}</span>
        <span v-if="option.detail" class="shrink-0 text-[11px] font-normal text-slate-400">
          {{ option.detail }}
        </span>
      </li>
      <li v-if="!options.length" class="px-3 py-2 font-normal text-slate-400">No names match</li>
    </ul>
  </div>
</template>

<script setup>
import { computed, nextTick, ref, watch } from "vue";
import { channelLabel, filterUsers } from "@/utils/userDirectory";

const props = defineProps({
  /** The chosen name as the journal shows it, or empty for every user. */
  modelValue: { type: String, default: "" },
  /** `GET /users` rows for the journal's window. Null until the first answer. */
  users: { type: Array, default: null },
  label: { type: String, default: "User" },
});
const emit = defineEmits(["update:modelValue"]);

/** The list is capped: a filter narrows it, and the cap keeps the menu light. */
const MAX_OPTIONS = 50;
const ALL_USERS = { value: "", label: "All users" };
const listId = `user-combobox-${Math.random().toString(36).slice(2, 8)}`;

const open = ref(false);
/** What the reader typed. Null while the input shows the chosen name. */
const draft = ref(null);
const active = ref(0);

const text = computed(() => (draft.value === null ? props.modelValue : draft.value));

const options = computed(() => {
  const query = draft.value ?? "";
  const rows = filterUsers(props.users || [], query)
    .slice(0, MAX_OPTIONS)
    .map((user) => ({
      value: user.name,
      label: user.name,
      detail: [channelLabel(user.channel), `${user.operations} ops`].filter(Boolean).join(" · "),
    }));
  return query.trim() ? rows : [ALL_USERS, ...rows];
});

const activeOptionId = computed(() =>
  open.value && options.value[active.value] ? optionId(active.value) : undefined
);

function optionId(index) {
  return `${listId}-${index}`;
}

function onInput(event) {
  draft.value = event.target.value;
  open.value = true;
  active.value = 0;
}

function move(step) {
  const count = options.value.length;
  if (!count) return;
  open.value = true;
  active.value = (active.value + step + count) % count;
  nextTick(() => {
    document.getElementById(optionId(active.value))?.scrollIntoView({ block: "nearest" });
  });
}

function pick(value) {
  open.value = false;
  draft.value = null;
  if (value !== props.modelValue) emit("update:modelValue", value);
}

/** Enter takes the highlighted row, or the one name the reader typed exactly. */
function choose() {
  if (open.value && options.value[active.value]) {
    pick(options.value[active.value].value);
    return;
  }
  const typed = (draft.value ?? "").trim().toLowerCase();
  const exact = typed && (props.users || []).find((user) => user.name.toLowerCase() === typed);
  if (exact) pick(exact.name);
  else cancel();
}

/** Escape and blur drop the typing and show the chosen name again. */
function cancel() {
  open.value = false;
  draft.value = null;
}

watch(
  () => props.modelValue,
  () => {
    draft.value = null;
  }
);
</script>
