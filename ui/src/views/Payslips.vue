<script setup>
import { computed, ref, watch } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import { call } from '../api'
import { locked, people, result, store } from '../store'

const chosen = ref(people.value[0]?.id ?? '')
const options = computed(() => people.value.map((p) => ({ label: p.employee_name, value: p.id })))
const page = ref('')
const error = ref('')
const frame = ref(null)

let latest = 0
watch(
  [chosen, result],
  async () => {
    const turn = ++latest
    page.value = error.value = ''
    if (!chosen.value || !result.value) return
    try {
      const html = await call('payslip', { month: store.month, employee: chosen.value })
      if (turn === latest) page.value = html
    } catch (e) {
      if (turn === latest) error.value = e.message
    }
  },
  { immediate: true },
)
</script>

<template>
  <div v-if="!options.length" class="card">No one to pay in {{ store.month }}. Add employees in Set up.</div>
  <template v-else>
    <div class="mb-3 flex flex-wrap items-end gap-3">
      <FormControl v-model="chosen" class="w-64" type="select" label="Employee" :options="options" />
      <Button label="Print or save as PDF" :disabled="!page || !locked" @click="frame.contentWindow.print()" />
      <p v-if="!locked" class="pb-1 text-sm text-slate-600">Preview only. Approve the pay run to print.</p>
    </div>
    <p v-if="error" role="alert" class="note note-fix">{{ error }}</p>
    <!-- Scripts stay blocked; same-origin and modals are needed only to print. -->
    <iframe
      v-if="page"
      ref="frame"
      title="Payslip"
      sandbox="allow-same-origin allow-modals"
      class="h-[1500px] w-full rounded-lg border border-[#E2E8F0] bg-white"
      :srcdoc="page"
    />
  </template>
</template>
