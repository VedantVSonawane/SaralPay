<script setup>
import { computed, ref, watch } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import { call } from '../api'
import { settlementReasons } from '../reasons'
import { changeMonth, inr, leaving, locked, result, saveEntries, slipOf, store } from '../store'

defineEmits(['go'])
const chosen = ref(leaving.value[0]?.id ?? '')
watch(leaving, (people) => {
  if (!people.some((p) => p.id === chosen.value)) chosen.value = people[0]?.id ?? ''
})
const person = computed(() => leaving.value.find((p) => p.id === chosen.value))
const entry = computed(() => store.entries[chosen.value])
const slip = computed(() => slipOf(chosen.value))
const settled = computed(() => slip.value?.settlement)
const warnings = computed(() => slip.value?.warnings.filter((w) => /^(SETTLEMENT|GRATUITY|ADVANCE)/.test(w.code)) ?? [])
const amount = (code) => slip.value?.earnings.filter((x) => x.code === code).reduce((sum, x) => sum + Number(x.amount), 0) ?? 0
const day = (date) => new Date(date + 'T00:00').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
const due = computed(() => [
  ['Wages', settled.value.due.wages],
  ...(amount('LEAVE') ? [['Unused leave', settled.value.due.leave]] : []),
  ...(amount('GRATUITY') ? [['Gratuity', settled.value.due.gratuity]] : []),
])

const page = ref('')
const error = ref('')
const frame = ref(null)
let latest = 0
watch(
  [chosen, result],
  async () => {
    const turn = ++latest
    page.value = error.value = ''
    // Without a reason, leave and gratuity are missing, so the statement would mislead
    if (!settled.value || !entry.value?.leaving_reason) return
    try {
      if (!locked.value && !(await saveEntries())) return
      const html = await call('settlement', { month: store.month, employee: chosen.value })
      if (turn === latest) page.value = html
    } catch (e) {
      if (turn === latest) error.value = e.message
    }
  },
  { immediate: true },
)
</script>

<template>
  <div class="mb-3 flex flex-wrap items-end gap-3">
    <FormControl
      :model-value="store.month"
      class="w-44"
      type="month"
      label="Last working month"
      min="2025-12"
      @update:model-value="changeMonth"
    />
    <FormControl
      v-if="leaving.length"
      v-model="chosen"
      class="w-64"
      type="select"
      label="Employee"
      :options="leaving.map((p) => ({ label: p.employee_name, value: p.id }))"
    />
    <Button label="Print or save as PDF" :disabled="!page" @click="frame.contentWindow.print()" />
  </div>

  <div v-if="!person" class="card">
    No one leaves in this month. To settle someone’s pay, edit them in
    <button class="underline underline-offset-4" @click="$emit('go', 'Set up')">Set up</button>, enter their last working day, then
    choose that month here.
  </div>
  <template v-else-if="entry">
    <section class="card mb-3">
      <h2 class="font-semibold">{{ person.employee_name }}, last day {{ day(person.left_on) }}</h2>
      <p class="mb-3 text-sm text-slate-600">
        The settlement is part of this month’s pay run. Enter unpaid days or other amounts on the Pay run page.
      </p>
      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <FormControl v-model="entry.leaving_reason" type="select" label="Why they left" :options="settlementReasons" :disabled="locked" />
        <FormControl v-model="entry.leave_days" type="number" min="0" step="any" label="Unused earned leave (days)" :disabled="locked" />
        <FormControl v-model="entry.settled_amount" type="number" min="0" step="any" label="Already paid (₹)" :disabled="locked" />
        <FormControl v-model="entry.settled_on" type="date" label="Paid on" :disabled="locked" />
      </div>
      <p class="mt-2 text-sm text-slate-600">
        If you pay before the month ends, enter it here. The bank payment list then has only what is left.
      </p>
      <p v-for="w in warnings" :key="w.code" class="note mt-3" :class="w.blocking ? 'note-fix' : 'note-check'">
        <strong>{{ w.blocking ? 'Fix' : 'Check' }}:</strong> {{ w.message }}
      </p>
      <dl v-if="settled && entry.leaving_reason" class="mt-4 flex flex-wrap gap-x-10 gap-y-3 text-sm">
        <div><dt class="text-slate-600">Net settlement</dt><dd class="text-xl font-bold">{{ inr(slip.net) }}</dd></div>
        <div v-if="Number(settled.paid_amount)">
          <dt class="text-slate-600">Still to pay</dt><dd class="text-xl font-bold">{{ inr(settled.to_pay) }}</dd>
        </div>
        <div v-for="[name, date] in due" :key="name"><dt class="text-slate-600">{{ name }}, pay by</dt><dd class="font-medium">{{ day(date) }}</dd></div>
      </dl>
    </section>
    <p v-if="error" role="alert" class="note note-fix">{{ error }}</p>
    <!-- Scripts stay blocked; same-origin and modals are needed only to print. -->
    <iframe
      v-if="page"
      ref="frame"
      title="Final settlement statement"
      sandbox="allow-same-origin allow-modals"
      class="h-[1600px] w-full rounded-lg border border-[#E2E8F0] bg-white"
      :srcdoc="page"
    />
  </template>
</template>
