<script setup>
import { computed, ref, toRef, watch } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import { call } from '../api'
import { changeMonth, isAdmin, locked, saveEntries, store } from '../store'

const forms = [
  { label: 'Attendance register (Form IX)', value: 'attendance' },
  { label: 'Wage register (Form IV)', value: 'wages' },
  ...(isAdmin.value ? [{ label: 'Employee register (Form I)', value: 'employees' }] : []),
]
const form = toRef(store, 'register')
const page = ref('')
const error = ref('')
const frame = ref(null)
const missing = computed(() =>
  [['employer_name', 'employer'], ['owner_name', 'owner'], ['pan_tan', 'PAN or TAN'], ['lin', 'LIN']]
    .filter(([key]) => !store.state.firm[key])
    .map(([, label]) => label),
)

let latest = 0
watch(
  form,
  async () => {
    const turn = ++latest
    page.value = error.value = ''
    try {
      if (!locked.value && !(await saveEntries())) return
      const html = await call('register', { form: form.value, month: store.month })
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
    <FormControl v-model="form" class="w-72" type="select" label="Register" :options="forms" />
    <FormControl
      v-if="form !== 'employees'"
      :model-value="store.month"
      class="w-44"
      type="month"
      label="Wage month"
      min="2025-12"
      @update:model-value="changeMonth"
    />
    <Button label="Print or save as PDF" :disabled="!page" @click="frame.contentWindow.print()" />
  </div>
  <p class="mb-3 text-sm text-slate-600">
    {{
      store.state.firm.state
        ? `These follow the ${store.state.firm.state} Wage Rules, 2026.`
        : 'These are the national forms. Most small firms must use their State’s forms, so choose your State in Set up.'
    }}
    Anything not recorded is left blank to fill in by hand.
  </p>
  <p v-if="form === 'employees'" class="note note-check mb-3">
    This register has full Aadhaar, PAN and bank account numbers. Keep printed or saved copies private.
  </p>
  <p v-if="!isAdmin" class="mb-3 text-sm text-slate-600">
    Only an admin can open the employee register, because it has full Aadhaar, PAN and bank account numbers.
  </p>
  <p v-if="missing.length" class="note note-check mb-3">
    The heading has blanks: {{ missing.join(', ') }}. An admin can enter them under Your firm in Set up.
  </p>
  <p v-if="error" role="alert" class="note note-fix">{{ error }}</p>
  <!-- Scripts stay blocked; same-origin and modals are needed only to print. -->
  <iframe
    v-if="page"
    ref="frame"
    title="Register"
    sandbox="allow-same-origin allow-modals"
    class="h-[80vh] w-full rounded-lg border border-[#E2E8F0] bg-white"
    :srcdoc="page"
  />
</template>
