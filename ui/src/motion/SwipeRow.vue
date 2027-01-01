<script setup>
// On a phone the row slides left and its actions stretch in behind it. On a wide screen the actions stay beside it.
// The More button does the same as a swipe, for keyboards and for anyone who does not guess it.
import { ref } from 'vue'

const props = defineProps({ label: { type: String, required: true } })
const shift = ref(0)
const dragging = ref(false)
const actions = ref(null)
let start = null
const wide = () => window.matchMedia('(min-width: 768px)').matches
const room = () => actions.value.firstElementChild.scrollWidth
function down(event) {
  if (wide() || event.target.closest('button, a, input, select')) return
  start = { x: event.clientX, from: shift.value }
}
function move(event) {
  if (!start) return
  const dx = event.clientX - start.x
  if (!dragging.value && Math.abs(dx) < 8) return
  if (!dragging.value) event.currentTarget.setPointerCapture(event.pointerId)
  dragging.value = true
  const to = Math.min(0, start.from + dx)
  const most = -room()
  shift.value = to < most ? most + (to - most) * 0.35 : to // it pulls back a little past the end
}
function up() {
  if (dragging.value) shift.value = shift.value < -room() / 2 ? -room() : 0
  start = null
  dragging.value = false
}
const toggle = () => (shift.value = shift.value ? 0 : -room())
defineExpose({ close: () => (shift.value = 0) })
</script>

<template>
  <div class="swipe" @keydown.esc="shift = 0">
    <div
      class="swipe-front"
      :class="dragging && 'swipe-drag'"
      :style="{ transform: shift ? `translateX(${shift}px)` : undefined }"
      @pointerdown="down"
      @pointermove="move"
      @pointerup="up"
      @pointercancel="up"
    >
      <div class="min-w-0 flex-1"><slot /></div>
      <button type="button" class="rounded px-2 py-1 text-muted md:hidden" :aria-expanded="Boolean(shift)" :aria-label="`${shift ? 'Hide' : 'Show'} actions for ${props.label}`" @click="toggle">
        {{ shift ? 'Less' : 'More' }}
      </button>
    </div>
    <div ref="actions" class="swipe-actions" :class="[dragging && 'swipe-drag', !shift && 'swipe-shut']" :style="{ '--open': `${-shift}px` }">
      <div class="flex h-full items-center gap-2 pl-2"><slot name="actions" /></div>
    </div>
  </div>
</template>

<style>
.swipe { position: relative; display: flex; align-items: center; }
.swipe-front { display: flex; flex: 1; min-width: 0; align-items: center; gap: 0.5rem; background: var(--panel); }
@media (max-width: 767.98px) {
  .swipe { overflow: hidden; }
  .swipe-front { touch-action: pan-y; transition: transform 0.35s cubic-bezier(0.2, 0.9, 0.25, 1); position: relative; z-index: 1; }
  .swipe-actions { position: absolute; inset: 0 0 0 auto; width: var(--open); overflow: hidden; transition: width 0.35s cubic-bezier(0.2, 0.9, 0.25, 1); }
  .swipe-actions > div { min-width: max-content; }
  .swipe-actions > div > * { flex: 1 0 auto; }
  .swipe-shut { visibility: hidden; transition: width 0.35s, visibility 0s 0.35s; }
  .swipe-drag { transition: none !important; }
}
</style>
