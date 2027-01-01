<script setup>
import { computed, ref } from 'vue'
import { Button } from 'frappe-ui'
import { toast } from '../motion/toast'
import { call, downloadTemplate } from '../api'
import { act, inr, store } from '../store'

const emit = defineEmits(['close'])
const file = ref(null) // { name, content }
const found = ref(null)
const error = ref('')
const busy = ref('')
const input = ref(null)
const rows = computed(() => [...found.value.rows].sort((a, b) => Boolean(b.problems.length) - Boolean(a.problems.length) || a.row - b.row))
const many = (n) => `${n} ${n === 1 ? 'employee' : 'employees'}`

async function attempt(doing, work) {
  busy.value = doing
  error.value = ''
  try {
    return await work()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = ''
  }
}
const read = (chosen) =>
  new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result.split(',')[1] ?? '')
    reader.onerror = () => reject(new Error('The file could not be read. Close it in Excel and choose it again.'))
    reader.readAsDataURL(chosen)
  })
async function check(event) {
  const chosen = event.target.files[0]
  event.target.value = '' // so that the same file can be chosen again after fixing it
  if (!chosen) return
  found.value = file.value = null
  await attempt('check', async () => {
    if (chosen.size > 2 * 1024 * 1024) throw new Error('The file is larger than 2 MB. Keep only the employee list in it.')
    const sent = { name: chosen.name, content: await read(chosen) }
    found.value = await call('imports.check', { ...sent, month: store.month })
    file.value = sent
  })
}
async function save() {
  const count = found.value.rows.length
  await attempt('save', async () => {
    await act('imports.save', file.value)
    toast.success(`${many(count)} added`)
    emit('close')
  })
}
</script>

<template>
  <section class="card" aria-labelledby="import-title">
    <h2 id="import-title" class="mb-1 font-semibold">Import employees</h2>
    <p class="mb-3 text-sm text-muted">
      Use the template, or your own Excel (.xlsx) or CSV file with headings in the first row. Only a name and basic pay are
      needed. You see every mistake before anything is saved. This adds new people; it does not change anyone already here.
      Income tax columns are for {{ store.state.tax_year }}.
    </p>
    <div class="flex flex-wrap gap-2">
      <Button label="Download template" @click="attempt('template', downloadTemplate)" :disabled="Boolean(busy)" />
      <Button :label="found ? 'Choose the file again' : 'Choose file'" :loading="busy === 'check'" :disabled="Boolean(busy)" @click="input.click()" />
      <Button label="Close" :disabled="Boolean(busy)" @click="emit('close')" />
      <input ref="input" type="file" accept=".xlsx,.csv" class="hidden" aria-label="Excel or CSV file" @change="check" />
    </div>
    <p v-if="error" role="alert" class="note note-fix mt-3">{{ error }}</p>
    <template v-if="found">
      <p v-if="found.wrong" role="status" class="note note-fix mt-3">
        {{ found.wrong }} of {{ many(found.rows.length) }} {{ found.wrong === 1 ? 'needs' : 'need' }} fixing. Nothing has been saved.
        Correct the file, save it and choose it again.
      </p>
      <p v-else role="status" class="note mt-3 bg-green-50 text-green-800">
        No mistakes in {{ file.name }}. Check the names, dates and pay below, then add them.
      </p>
      <p v-if="found.ignored.length" class="note note-check mt-2">
        <strong>Check:</strong> these columns are not used: {{ found.ignored.join(', ') }}.
      </p>
      <div class="mt-3 max-h-96 overflow-auto" tabindex="0" role="region" aria-label="Employees in the file">
        <table class="w-full text-left text-sm">
          <thead class="sticky top-0 bg-panel text-muted">
            <tr><th class="py-2 pr-3 font-medium">Row</th><th class="pr-3 font-medium">Name</th><th class="pr-3 font-medium">Joined on</th><th class="pr-3 text-right font-medium">Pay a month</th><th class="font-medium">Result</th></tr>
          </thead>
          <tbody>
            <tr v-for="r in rows" :key="r.row" class="border-t border-line align-top">
              <td class="py-2 pr-3">{{ r.row }}</td>
              <td class="py-2 pr-3">{{ r.name || 'No name' }}<div class="text-xs text-muted">{{ r.designation }}</div></td>
              <td class="whitespace-nowrap py-2 pr-3">{{ r.joined_on ? new Date(r.joined_on + 'T00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '–' }}</td>
              <td class="num py-2 pr-3">{{ inr(r.pay) }}</td>
              <td class="min-w-48 py-2">
                <p v-for="p in r.problems" :key="p" class="text-bad">{{ p }}</p>
                <p v-for="n in r.notes" :key="n" class="text-amber-800">Check: {{ n }}</p>
                <span v-if="!r.problems.length && !r.notes.length" class="text-green-800">Ready</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <Button
        v-if="!found.wrong"
        class="brand mt-4"
        variant="solid"
        :label="`Add ${many(found.rows.length)}`"
        :loading="busy === 'save'"
        :disabled="Boolean(busy)"
        @click="save"
      />
    </template>
  </section>
</template>
