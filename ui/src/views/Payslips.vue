<script setup>
import { computed, ref, watch } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import { call } from '../api'
import PersonCarousel from '../motion/PersonCarousel.vue'
import { locked, monthName, people, result, slipOf, store } from '../store'

const chosen = ref(people.value[0]?.id ?? '')
const options = computed(() => people.value.map((p) => ({ label: p.employee_name, value: p.id })))
const cards = computed(() => people.value.map((p) => ({ id: p.id, name: p.employee_name, role: p.designation, net: slipOf(p.id)?.net ?? null })))
const page = ref('')
const loading = ref(false) // the last payslip stays until the next one is ready, so the page does not jump
const error = ref('')
const frame = ref(null)

let latest = 0
watch(
  [chosen, result],
  async () => {
    const turn = ++latest
    error.value = ''
    if (!chosen.value || !result.value) return (page.value = '')
    loading.value = true
    try {
      const html = await call('payslip', { month: store.month, employee: chosen.value })
      if (turn === latest) page.value = html
    } catch (e) {
      if (turn === latest) [page.value, error.value] = ['', e.message]
    }
    if (turn === latest) loading.value = false
  },
  { immediate: true },
)
</script>

<template>
  <div v-if="!options.length" class="card">No one to pay in {{ monthName(store.month) }}. Add employees in Set up.</div>
  <template v-else>
    <PersonCarousel v-if="cards.length > 1" v-model="chosen" class="mb-3" :people="cards" />
    <div class="mb-3 flex flex-wrap items-end gap-3">
      <FormControl v-model="chosen" class="w-64" type="select" label="Employee" :options="options" />
      <Button label="Print or save as PDF" :disabled="!page || loading || !locked" @click="frame.contentWindow.print()" />
      <p v-if="!locked" class="pb-1 text-sm text-muted">Preview only. Approve the pay run to print.</p>
    </div>
    <p v-if="error" role="alert" class="note note-fix">{{ error }}</p>
    <!-- Scripts stay blocked; same-origin and modals are needed only to print. -->
    <iframe
      v-if="page"
      ref="frame"
      :class="loading && 'opacity-50'"
      title="Payslip"
      sandbox="allow-same-origin allow-modals"
      class="h-[1500px] w-full rounded-lg border border-line bg-white"
      :srcdoc="page"
    />
  </template>
</template>
