<script setup>
// Messages sit in a pile. Pointing at it, or moving the keyboard into it, spreads them out and stops the clock
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import DrawnTick from './DrawnTick.vue'
import { toasts } from './toast'

const open = ref(false)
const heights = ref({})
const items = {}
const measure = () => nextTick(() => (heights.value = Object.fromEntries(Object.entries(items).map(([id, el]) => [id, el.offsetHeight]))))
watch(() => toasts.length, (n) => { measure(); if (!n) open.value = false })
const clock = setInterval(() => {
  if (open.value || document.hidden) return
  for (const t of [...toasts]) if ((t.left -= 0.25) <= 0) close(t.id)
}, 250)
onBeforeUnmount(() => clearInterval(clock))
function close(id) {
  const i = toasts.findIndex((t) => t.id === id)
  if (i >= 0) toasts.splice(i, 1)
  delete items[id]
}
const keep = (id) => (el) => { if (el) items[id] = el }
const places = computed(() => {
  let lift = 0
  const at = {}
  ;[...toasts].reverse().forEach((t, depth) => {
    at[t.id] = open.value
      ? { transform: `translateY(${-lift}px)`, zIndex: 50 - depth }
      : { transform: `translateY(${-depth * 9}px) scale(${1 - depth * 0.05})`, opacity: depth > 2 ? 0 : 1, zIndex: 50 - depth }
    lift += (heights.value[t.id] ?? 48) + 8
  })
  return at
})
</script>

<template>
  <div
    class="stack"
    :style="{ height: open ? `${toasts.reduce((sum, t) => sum + (heights[t.id] ?? 48) + 8, 0)}px` : undefined }"
    @mouseenter="open = true"
    @mouseleave="open = false"
    @focusin="open = true"
    @focusout="open = false"
  >
    <TransitionGroup name="toast">
      <div v-for="t in toasts" :key="t.id" class="toast-place" :style="places[t.id]">
        <div :ref="keep(t.id)" class="toast" :role="t.kind === 'error' ? 'alert' : 'status'">
          <DrawnTick v-if="t.kind === 'success'" class="text-good" />
          <strong v-else class="text-bad">Problem</strong>
          <span class="min-w-0 flex-1">{{ t.message }}</span>
          <button class="rounded px-1 text-muted hover:text-fg" aria-label="Close message" @click="close(t.id)">✕</button>
        </div>
      </div>
    </TransitionGroup>
  </div>
</template>

<style>
.stack { position: fixed; z-index: 2147483000; right: 1rem; bottom: 1rem; width: min(24rem, calc(100vw - 2rem)); }
.toast-place { position: absolute; right: 0; bottom: 0; width: 100%; transform-origin: bottom; transition: transform 0.38s cubic-bezier(0.2, 0.9, 0.25, 1), opacity 0.25s; }
.toast { @apply flex items-center gap-3 rounded-lg border border-line bg-panel px-3 py-2.5 text-sm text-fg; box-shadow: 0 14px 34px -12px rgb(var(--glow) / 0.45); }
.toast-enter-from { opacity: 0 !important; transform: translateY(1.5rem) !important; }
.toast-leave-to { opacity: 0 !important; }
</style>
