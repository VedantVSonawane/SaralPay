<script setup>
// Overlapping initials that fan out when you point at them
import { computed } from 'vue'

const props = defineProps({ names: { type: Array, required: true } })
defineEmits(['open'])
const most = 6
const shown = computed(() => props.names.slice(0, props.names.length > most ? most - 1 : most))
const initials = (name) => name.trim().split(/\s+/).filter((_, i, all) => !i || i === all.length - 1).map((w) => w[0]).join('').toUpperCase()
const tones = ['#1e40af', '#0f766e', '#6d28d9', '#9a3412', '#9d174d', '#155e75']
const tone = (name) => tones[[...name].reduce((sum, c) => sum + c.codePointAt(0), 0) % tones.length]
</script>

<template>
  <button type="button" class="faces" :aria-label="`Open the pay run for ${names.join(', ')}`" @click="$emit('open')">
    <span v-for="(name, i) in shown" :key="i" class="face" :style="{ background: tone(name), '--i': i }" :title="name">{{ initials(name) }}</span>
    <span v-if="names.length > shown.length" class="face" :style="{ background: '#334155', '--i': shown.length }">+{{ names.length - shown.length }}</span>
  </button>
</template>

<style>
.faces { display: inline-flex; padding-right: 3.5rem; margin-right: -3.5rem; border-radius: 999px; }
.face {
  display: grid; place-items: center; width: 2rem; height: 2rem; border-radius: 999px; margin-left: -0.4rem;
  color: #fff; font-size: 0.8125rem; font-weight: 600; box-shadow: 0 0 0 2px var(--panel);
  transition: transform 0.42s cubic-bezier(0.25, 1.3, 0.4, 1); transition-delay: calc(var(--i) * 18ms);
}
.face:first-child { margin-left: 0; }
.faces:is(:hover, :focus-visible) .face { transform: translateX(calc(var(--i) * 0.6rem)); }
</style>
