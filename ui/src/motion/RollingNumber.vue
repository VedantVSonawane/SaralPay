<script>
const last = new Map() // the digits each number showed before, so that it rolls on from there
</script>
<script setup>
// Each digit rolls into place. Screen readers get the plain value.
import { computed, onMounted, ref, watch } from 'vue'

const props = defineProps({ value: { type: String, required: true }, name: { type: String, default: '' } })
const shown = ref(last.get(props.name) ?? props.value.replace(/\d/g, '0'))
const settle = () => {
  shown.value = props.value
  if (props.name) last.set(props.name, props.value)
}
onMounted(() => requestAnimationFrame(() => requestAnimationFrame(settle)))
watch(() => props.value, settle)
// Counted from the right, so the units stay the units when the number grows
const places = computed(() => {
  const now = [...shown.value]
  return [...props.value].map((char, i, all) => {
    const place = all.length - i
    return { place, char, digit: /\d/.test(char) ? Number(now[now.length - place]) || 0 : null }
  })
})
</script>

<template>
  <span class="inline-block whitespace-nowrap">
    <span class="sr-only">{{ value }}</span>
    <span aria-hidden="true" class="roll">
      <template v-for="p in places" :key="p.place">
        <span v-if="p.digit === null">{{ p.char }}</span>
        <span v-else class="roll-window">
          <span class="roll-strip" :style="{ transform: `translateY(${-p.digit * 10}%)`, transitionDelay: `${Math.min(p.place, 8) * 25}ms` }">
            <span v-for="n in 10" :key="n">{{ n - 1 }}</span>
          </span>
        </span>
      </template>
    </span>
  </span>
</template>

<style>
.roll { display: inline-flex; line-height: 1.3; }
.roll-window { height: 1.3em; overflow: hidden; }
.roll-strip { display: flex; flex-direction: column; transition: transform 0.7s cubic-bezier(0.2, 0.9, 0.25, 1); }
.roll-strip > span { height: 1.3em; }
</style>
