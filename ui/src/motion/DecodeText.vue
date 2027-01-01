<script setup>
// Letters scramble, then resolve into the headline from left to right
import { onBeforeUnmount, ref, watch } from 'vue'
import { calm } from '../theme'

const props = defineProps({ text: { type: String, required: true } })
const shown = ref(props.text)
const letters = 'ABCDEFGHKLMNPRSTUVXYZ₹%0123456789'
let frame
watch(
  () => props.text,
  (text) => {
    cancelAnimationFrame(frame)
    if (calm()) return (shown.value = text)
    const start = performance.now()
    const time = 260 + text.length * 22
    const step = (now) => {
      const solved = Math.floor(((now - start) / time) * text.length)
      shown.value = [...text]
        .map((c, i) => (i < solved || c === ' ' ? c : letters[Math.floor(Math.random() * letters.length)]))
        .join('')
      if (solved < text.length) frame = requestAnimationFrame(step)
    }
    step(start)
  },
  { immediate: true },
)
onBeforeUnmount(() => cancelAnimationFrame(frame))
</script>

<template>
  <span class="sr-only">{{ text }}</span><span aria-hidden="true" class="block overflow-hidden whitespace-nowrap">{{ shown }}</span>
</template>
