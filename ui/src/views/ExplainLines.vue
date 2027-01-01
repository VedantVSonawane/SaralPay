<script setup>
import { inr, percent, result } from '../store'

const props = defineProps({ lines: { type: Array, required: true }, rules: { type: Object, default: null } })
const rule = (id) => (props.rules ?? result.value?.rules)?.[id]
</script>

<template>
  <div v-for="(line, i) in lines" :key="i" class="border-t border-[#E2E8F0] py-3 first:border-0 first:pt-0">
    <div class="flex justify-between gap-4 font-medium"><span>{{ line.label }}</span><span class="num">{{ inr(line.amount) }}</span></div>
    <p class="mt-1 text-sm text-slate-700">{{ line.why }}</p>
    <dl v-if="line.rules.length" class="mt-2 space-y-1 text-sm text-slate-600">
      <template v-if="line.rate">
        <div class="mr-4 inline-flex gap-1"><dt>Wage base:</dt><dd>{{ inr(line.base) }}</dd></div>
        <div class="inline-flex gap-1"><dt>Rate:</dt><dd>{{ percent(line.rate) }}</dd></div>
      </template>
      <div v-for="id in line.rules" :key="id">
        <dt class="inline">Rule: </dt>
        <dd class="inline">{{ rule(id)?.source }}
          ({{ rule(id)?.status === 'checked' ? 'checked against official sources, not yet by an accountant' : 'not yet verified' }})</dd>
      </div>
    </dl>
  </div>
</template>
