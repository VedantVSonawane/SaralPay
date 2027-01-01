<script setup>
// Cards you can rearrange: the held card lifts, its shadow grows and the others part around it.
// Works by mouse, by touch and with the arrow keys on a card's handle.
import { nextTick, ref } from 'vue'

const props = defineProps({ items: { type: Array, required: true } }) // [{ id, title }]
const emit = defineEmits(['order'])
const cards = {}
const held = ref('')
const offsets = ref({})
const settling = ref(false)
const said = ref('')
let drag = null
const keep = (id) => (el) => (el ? (cards[id] = el) : delete cards[id])
const moved = (from, to) => {
  const ids = props.items.map((x) => x.id)
  ids.splice(to, 0, ...ids.splice(from, 1))
  return ids
}

function down(event, index) {
  if (event.button) return
  event.preventDefault()
  event.currentTarget.focus()
  event.currentTarget.setPointerCapture(event.pointerId)
  const boxes = props.items.map(({ id }) => {
    const box = cards[id].getBoundingClientRect()
    return { id, top: box.top + scrollY, height: box.height }
  })
  const gap = boxes.length > 1 ? boxes[1].top - boxes[0].top - boxes[0].height : 0
  drag = { index, to: index, boxes, gap, start: event.clientY + scrollY }
  held.value = boxes[index].id
}
function move(event) {
  if (!drag) return
  if (event.clientY < 60) scrollBy(0, -14)
  else if (event.clientY > innerHeight - 60) scrollBy(0, 14)
  const { boxes, index, gap } = drag
  const by = event.clientY + scrollY - drag.start
  const me = boxes[index]
  // It takes another card's place once its leading edge passes that card's middle
  drag.to = index
  boxes.forEach((box, i) => {
    const middle = box.top + box.height / 2
    if (i > index && me.top + me.height + by > middle) drag.to = i
    if (i < index && me.top + by < middle && i < drag.to) drag.to = i
  })
  offsets.value = Object.fromEntries(
    boxes.map((box, i) => {
      if (i === index) return [box.id, by]
      const apart = me.height + gap
      return [box.id, i > index && i <= drag.to ? -apart : i < index && i >= drag.to ? apart : 0]
    }),
  )
}
async function up() {
  if (!drag) return
  const { boxes, index, to, gap } = drag
  drag = null
  const passed = to > index ? boxes.slice(index + 1, to + 1) : boxes.slice(to, index)
  const landing = passed.reduce((sum, box) => sum + box.height + gap, 0) * (to > index ? 1 : -1)
  settling.value = true
  offsets.value = { ...offsets.value, [boxes[index].id]: landing }
  setTimeout(async () => {
    if (to !== index) emit('order', moved(index, to))
    offsets.value = {}
    held.value = ''
    await nextTick()
    requestAnimationFrame(() => (settling.value = false))
  }, 230)
}
async function key(event, index) {
  const to = index + ({ ArrowUp: -1, ArrowDown: 1 }[event.key] ?? 0)
  if (to === index || to < 0 || to >= props.items.length) return
  event.preventDefault()
  const { id, title } = props.items[index]
  emit('order', moved(index, to))
  said.value = `${title} is now ${to + 1} of ${props.items.length}`
  await nextTick()
  cards[id].querySelector('.grip').focus()
}
</script>

<template>
  <div class="space-y-4">
    <section
      v-for="(item, i) in items"
      :key="item.id"
      :ref="keep(item.id)"
      class="card sortable"
      :class="[held && 'sortable-live', held === item.id && 'sortable-held', settling && held === item.id && 'sortable-drop']"
      :style="{ transform: offsets[item.id] ? `translateY(${offsets[item.id]}px)` : undefined }"
    >
      <div class="flex items-start justify-between gap-3">
        <h2 class="font-semibold">{{ item.title }}</h2>
        <button
          type="button"
          class="grip -mr-1 rounded px-1.5 text-muted hover:bg-soft"
          :aria-label="`Move ${item.title}. Drag it, or use the up and down arrow keys`"
          @pointerdown="down($event, i)"
          @pointermove="move"
          @pointerup="up"
          @pointercancel="up"
          @keydown="key($event, i)"
        >
          <svg class="size-4" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M5 3h2v2H5zM9 3h2v2H9zM5 7h2v2H5zM9 7h2v2H9zM5 11h2v2H5zM9 11h2v2H9z" /></svg>
        </button>
      </div>
      <slot :id="item.id" />
    </section>
    <p class="sr-only" aria-live="polite">{{ said }}</p>
  </div>
</template>

<style>
.grip { cursor: grab; touch-action: none; }
.sortable-live { transition: transform 0.25s cubic-bezier(0.2, 0.9, 0.25, 1), box-shadow 0.2s, scale 0.2s; }
.sortable-held { position: relative; z-index: 20; scale: 1.015; transition: box-shadow 0.2s, scale 0.2s; box-shadow: 0 26px 50px -16px rgb(var(--glow) / 0.5), 0 0 0 1px rgb(var(--glow) / 0.25); }
.sortable-held .grip { cursor: grabbing; }
.sortable-drop { scale: 1; transition: transform 0.22s ease-out, box-shadow 0.22s, scale 0.22s; }
</style>
