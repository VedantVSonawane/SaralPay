<template>
  <!-- The circle closes, then the tick draws itself -->
  <svg class="tick size-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <circle cx="12" cy="12" r="9.5" pathLength="1" transform="rotate(-90 12 12)" />
    <path d="m7.6 12.4 3 3 5.8-6.4" pathLength="1" />
  </svg>
</template>

<style>
@keyframes draw { from { stroke-dashoffset: 1; } to { stroke-dashoffset: 0; } }
.tick > * { stroke-dasharray: 1; animation: draw 0.45s cubic-bezier(0.6, 0, 0.3, 1) both; }
.tick > path { animation-duration: 0.28s; animation-delay: 0.4s; }
</style>
