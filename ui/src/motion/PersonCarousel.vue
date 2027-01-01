<script setup>
// The chosen person stays sharp in the centre, and their neighbours shrink and blur behind
import { computed } from 'vue'
import { inr } from '../store'

const props = defineProps({ people: { type: Array, required: true } }) // [{ id, name, role, net }]
const chosen = defineModel({ type: String })
const at = computed(() => Math.max(props.people.findIndex((p) => p.id === chosen.value), 0))
const near = computed(() => props.people.map((p, i) => ({ ...p, away: i - at.value })).filter((p) => Math.abs(p.away) <= 2))
const go = (by) => (chosen.value = props.people[Math.min(Math.max(at.value + by, 0), props.people.length - 1)].id)
const look = (away) => ({
  transform: `translateX(calc(-50% + ${away * 68}%)) scale(${1 - Math.abs(away) * 0.16})`,
  filter: away ? `blur(${Math.abs(away) * 1.5}px)` : undefined,
  opacity: 1 - Math.abs(away) * 0.3,
  zIndex: 5 - Math.abs(away),
})
</script>

<template>
  <div class="carousel" role="group" aria-label="Choose an employee" @keydown.left.prevent="go(-1)" @keydown.right.prevent="go(1)">
    <button type="button" class="carousel-step left-0" aria-label="Previous employee" :disabled="at === 0" @click="go(-1)">‹</button>
    <TransitionGroup name="side">
      <button
        v-for="p in near"
        :key="p.id"
        type="button"
        class="card carousel-card"
        :style="look(p.away)"
        :aria-current="p.away ? undefined : 'true'"
        :aria-label="p.away ? `Show ${p.name}` : `${p.name}, net pay ${p.net === null ? 'not worked out' : inr(p.net)}`"
        :tabindex="Math.abs(p.away) > 1 ? -1 : 0"
        @click="chosen = p.id"
      >
        <span class="block truncate font-semibold">{{ p.name }}</span>
        <span class="block truncate text-sm text-muted">{{ p.role || 'No designation' }}</span>
        <span class="mt-2 block text-xl font-bold">{{ p.net === null ? '–' : inr(p.net) }}</span>
      </button>
    </TransitionGroup>
    <button type="button" class="carousel-step right-0" aria-label="Next employee" :disabled="at === people.length - 1" @click="go(1)">›</button>
  </div>
</template>

<style>
.carousel { position: relative; height: 8.5rem; overflow: hidden; }
.carousel-card { position: absolute; left: 50%; top: 0.75rem; width: min(17rem, 62vw); text-align: left; transition: transform 0.45s cubic-bezier(0.2, 0.9, 0.25, 1), filter 0.45s, opacity 0.45s; }
.carousel-step { position: absolute; top: 50%; z-index: 10; width: 2.25rem; height: 2.25rem; margin-top: -1.125rem; border-radius: 999px; font-size: 1.25rem; line-height: 1; background: var(--panel); color: var(--fg); border: 1px solid var(--line); box-shadow: 0 8px 18px -10px rgb(var(--glow) / 0.5); }
.carousel-step:disabled { opacity: 0.4; }
.side-enter-from, .side-leave-to { opacity: 0 !important; }
</style>
