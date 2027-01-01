<script setup>
import { computed, ref } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import { changeMonth, daysInMonth, locked, people, store, unsaved } from '../store'

const marks = [
  ['P', 'present'], ['HD', 'half day, other half unpaid'], ['A', 'absent, unpaid'], ['L', 'paid leave'],
  ['WO', 'weekly off'], ['PH', 'public holiday'],
]
const names = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
const days = computed(() =>
  Array.from({ length: daysInMonth.value }, (_, i) => {
    const date = `${store.month}-${String(i + 1).padStart(2, '0')}`
    return { date, number: i + 1, weekday: new Date(date + 'T00:00').getDay() }
  }),
)
const inService = (person, { date }) =>
  (!person.joined_on || date >= person.joined_on) && (!person.left_on || date <= person.left_on)
const total = (id) => store.state.attendance[id]

const weeklyOff = ref('0')
const offChoices = [{ label: 'None', value: '' }, ...names.map((label, i) => ({ label, value: String(i) }))]
function fill() {
  const now = new Date()
  const today = [now.getFullYear(), now.getMonth() + 1, now.getDate()].map((n) => String(n).padStart(2, '0')).join('-')
  for (const person of people.value) {
    for (const [i, day] of days.value.entries()) {
      const row = store.entries[person.id].attendance
      if (!row[i] && day.date <= today && inService(person, day)) row[i] = String(day.weekday) === weeklyOff.value ? 'WO' : 'P'
    }
  }
}

// A block copied from Excel fills the cells to the right and below
function paste(event, row, column) {
  const text = event.clipboardData.getData('text')
  if (!/[\t\n]/.test(text.trim())) return
  event.preventDefault()
  text.replace(/\r/g, '').replace(/\n$/, '').split('\n').forEach((line, r) => {
    const person = people.value[row + r]
    line.split('\t').forEach((mark, c) => {
      const day = days.value[column + c]
      if (person && day && inService(person, day)) store.entries[person.id].attendance[column + c] = mark.trim()
    })
  })
}
function move(event, row, column) {
  const [down, right] = { ArrowUp: [-1, 0], ArrowDown: [1, 0], Enter: [1, 0] }[event.key] ?? []
  if (down === undefined) return
  event.preventDefault()
  event.target.blur()
  document.querySelector(`[data-day="${row + down}-${column + right}"]`)?.focus()
}
</script>

<template>
  <div class="mb-3 flex flex-wrap items-end gap-3">
    <FormControl
      :model-value="store.month"
      class="w-44"
      type="month"
      label="Wage month"
      min="2025-12"
      @update:model-value="changeMonth"
    />
    <template v-if="!locked && people.length">
      <FormControl v-model="weeklyOff" class="w-36" type="select" label="Weekly off" :options="offChoices" />
      <Button label="Fill empty days up to today" @click="fill" />
    </template>
    <p class="pb-1 text-sm text-slate-600" aria-live="polite">
      {{ locked ? `Locked, because the pay run is ${store.state.status.toLowerCase()}.` : store.saving || unsaved ? 'Saving…' : 'All changes saved' }}
    </p>
  </div>
  <p class="mb-3 text-sm text-slate-600">
    Type a mark for each day, or times such as 9:00-18:00 if the person was present:
    <span v-for="([mark, meaning], i) in marks" :key="mark"><strong>{{ mark }}</strong> {{ meaning }}{{ i < marks.length - 1 ? ', ' : '.' }}</span>
    You can also paste a block from Excel. Filling marks people present, so correct anyone who was not.
  </p>

  <div v-if="!people.length" class="card">No one is employed in this month. Add employees in Set up.</div>
  <div v-else class="card isolate overflow-auto !p-0">
    <table class="text-sm">
      <thead class="bg-slate-100">
        <tr>
          <th class="left-0 z-10 min-w-36 bg-slate-100 p-2 text-left md:sticky">Employee</th>
          <th class="num p-2">Worked</th>
          <th class="num p-2">Unpaid</th>
          <th class="num p-2">Not marked</th>
          <th v-for="day in days" :key="day.date" class="p-1 text-center text-xs" :class="!day.weekday && 'text-red-700'">
            {{ day.number }}<br />{{ names[day.weekday].slice(0, 3) }}
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(person, r) in people" :key="person.id" class="border-t border-[#E2E8F0]">
          <td class="left-0 z-10 bg-white p-2 font-medium md:sticky">{{ person.employee_name }}</td>
          <template v-if="total(person.id)">
            <td class="num p-2">{{ total(person.id).worked }}</td>
            <td class="num p-2">{{ store.entries[person.id].unpaid_days || 0 }}</td>
            <td class="num p-2">{{ total(person.id).unmarked }}</td>
          </template>
          <td v-else colspan="3" class="p-2 text-xs text-slate-600">{{ locked ? '' : 'Nothing marked' }}</td>
          <td v-for="(day, c) in days" :key="day.date" class="p-0.5">
            <input
              :value="store.entries[person.id].attendance[c]"
              class="w-24 rounded border-0 bg-slate-100 px-1 py-1.5 text-center text-xs uppercase disabled:text-slate-700"
              :class="!inService(person, day) && '!bg-white'"
              :data-day="`${r}-${c}`"
              :aria-label="`${person.employee_name}, ${day.number} ${names[day.weekday]}`"
              :disabled="locked || !inService(person, day)"
              @change="store.entries[person.id].attendance[c] = $event.target.value"
              @paste="paste($event, r, c)"
              @keydown="move($event, r, c)"
            />
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
