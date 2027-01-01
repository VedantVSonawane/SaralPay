<script setup>
import { computed, reactive, ref } from 'vue'
import { Badge, Button, Dialog, FormControl, TextInput } from 'frappe-ui'
import { toast } from '../motion/toast'
import ExplainLines from './ExplainLines.vue'
import DrawnTick from '../motion/DrawnTick.vue'
import { leavingReasons, zeroDayReasons } from '../reasons'
import { act, changeMonth, inr, isAdmin, leaving, locked, needFixing, people, slipOf, stages, status, store, unsaved } from '../store'

defineEmits(['go'])
const inputs = [
  ['unpaid_days', 'Unpaid days'],
  ['overtime_hours', 'Overtime hours'],
  ['bonus', 'Statutory bonus'],
  ['arrears', 'Arrears'],
  ['reimbursement', 'Reimbursement'],
]
const pick = (slip, code) => slip.deductions.filter((x) => x.code === code)
const total = (lines) => lines.reduce((sum, x) => sum + Number(x.amount), 0)
const columns = {
  Gross: { value: (s) => s.gross, lines: (s) => s.earnings },
  EPF: {
    value: (s) => total(pick(s, 'EPF_EE')),
    lines: (s) => [s.wages, ...pick(s, 'EPF_EE'), ...s.employer.filter((x) => x.code !== 'LWF_ER')],
  },
  ESIC: { value: (s) => total(pick(s, 'ESIC_EE')), lines: (s) => [s.wages, ...pick(s, 'ESIC_EE')] },
  'PT, LWF': {
    value: (s) => total([...pick(s, 'PT'), ...pick(s, 'LWF_EE')]),
    lines: (s) => [...pick(s, 'PT'), ...pick(s, 'LWF_EE'), ...s.employer.filter((x) => x.code === 'LWF_ER')],
  },
  'Income tax': { value: (s) => total(pick(s, 'TDS')), lines: (s) => pick(s, 'TDS') },
  Advance: { value: (s) => total(pick(s, 'ADVANCE')), lines: (s) => pick(s, 'ADVANCE') },
  'Net pay': {
    value: (s) => s.net,
    lines: (s) => [{ label: 'Gross pay', amount: s.gross, why: 'All earnings this month.', rules: [] }, ...s.deductions],
  },
}
const none = {
  EPF: 'No EPF was deducted. This person is not an EPF member, has no wages this month, or the firm is not registered.',
  ESIC: 'No ESIC was deducted. Wages are above the ceiling, there are no wages this month, or the firm is not registered.',
  'PT, LWF':
    'No Profession Tax or Labour Welfare Fund was deducted. Pay is within the tax-free limit, the person is exempt, or the firm is not registered.',
  'Income tax': 'Income tax was not worked out, because it is turned off in Set up or the month is before April 2026.',
  Advance: 'No advance was recovered this month.',
}

const explaining = ref(null)
const open = ref(false)
function explain(slip, column) {
  const lines = columns[column].lines(slip)
  const empty = none[column] && Number(columns[column].value(slip)) === 0 && !lines.some((x) => /_E[ER]$|^TDS$/.test(x.code))
  explaining.value = { title: `${column}: ${slip.name}`, lines: empty ? [] : lines, empty: none[column] }
  open.value = true
}

const confirming = ref(false)
const working = ref(false)
const next = computed(() => stages[stages.indexOf(status.value) + 1])
const leavers = computed(() => store.state.esic_leavers)
const leaversToFix = computed(() => !locked.value && leavers.value.some((x) => x.problems.length))
const canMove = computed(
  () => !working.value && !store.error && people.value.length > 0 && (locked.value || (needFixing.value === 0 && !leaversToFix.value)),
)
async function change(action) {
  working.value = true
  confirming.value = false
  try {
    await act('change_status', { action })
    toast.success(`Pay run is now ${status.value.toLowerCase()}`)
  } catch (error) {
    toast.error(error.message)
  }
  working.value = false
}
const blockers = computed(() => {
  if (!isAdmin.value || locked.value) return ''
  if (!people.value.length) return 'There is no one to pay in this month.'
  const reasons = []
  if (needFixing.value) reasons.push(`fix the items marked “Fix” for ${needFixing.value} ${needFixing.value === 1 ? 'person' : 'people'}`)
  if (leaversToFix.value) reasons.push('complete Leaving ESIC below')
  return reasons.length ? `Before you can approve: ${reasons.join(', and ')}.` : ''
})
const advance = () => change(locked.value ? 'mark_paid' : 'approve')

const fromAttendance = (id) => store.entries[id].attendance.some(Boolean)
const unmarked = (id) => store.state.attendance[id]?.unmarked ?? 0

const uans = reactive({})
const saveUan = (person) => saveDetail({ id: person.id, uan: uans[person.id] })
async function saveDetail(employee) {
  try {
    await act('save_employee', { employee })
  } catch (error) {
    toast.error(error.message)
  }
}
function move(event, row, column) {
  const step = { ArrowUp: -1, ArrowDown: 1, Enter: 1 }[event.key]
  if (!step) return
  event.preventDefault()
  document.querySelector(`[data-cell="${row + step}-${column}"] input, input[data-cell="${row + step}-${column}"]`)?.focus()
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
    <div class="flex gap-2 pb-1">
      <Badge v-for="(stage, i) in stages" :key="stage" :label="stage" :theme="i <= stages.indexOf(status) ? 'blue' : 'gray'" />
    </div>
    <p class="pb-1 text-sm text-muted" aria-live="polite">
      {{ locked ? '' : store.saving || unsaved ? 'Saving…' : 'All changes saved' }}
    </p>
    <div v-if="isAdmin" class="ml-auto flex gap-2">
      <Button v-if="status === 'Approved'" label="Return to draft" :disabled="working" @click="change('return_to_draft')" />
      <Button
        v-if="next"
        class="brand"
        variant="solid"
        :label="`Mark ${next.toLowerCase()}`"
        :disabled="!canMove"
        @click="confirming = true"
      />
    </div>
    <p v-else class="ml-auto pb-1 text-sm text-muted">An admin approves and pays.</p>
  </div>
  <p v-if="locked" class="mb-3 flex items-center gap-2 text-sm text-good">
    <DrawnTick :key="status" />{{ status === 'Paid' ? 'Paid. These amounts are final.' : 'Approved. The amounts are locked.' }}
  </p>
  <p v-else-if="blockers" class="mb-3 text-sm text-bad">{{ blockers }}</p>
  <p v-else-if="needFixing" class="mb-3 text-sm text-bad">
    Fix the items marked “Fix” for {{ needFixing }} {{ needFixing === 1 ? 'person' : 'people' }} before an admin can approve.
  </p>

  <p v-if="leaving.length" class="note note-check mb-3">
    <strong>Leaving this month:</strong> {{ leaving.map((p) => p.employee_name).join(', ') }}. Their pay includes a final
    settlement. <button class="link" @click="$emit('go', 'Final settlement')">Open Final settlement</button>
  </p>

  <section v-if="leavers.length" class="card mb-3">
    <h2 class="font-semibold">Leaving ESIC</h2>
    <p class="mb-2 text-sm text-muted">
      Their last working day was last month, so this month’s ESIC file tells ESIC that they have left.
    </p>
    <div v-for="x in leavers" :key="x.id ?? x.name" class="flex flex-wrap items-center justify-between gap-3 border-t border-line py-2 text-sm">
      <div>
        <span class="font-medium">{{ x.name }}</span>, last day {{ x.last_day }}
        <p v-for="problem in x.problems" :key="problem" class="text-bad">{{ problem }}</p>
      </div>
      <span v-if="locked">{{ leavingReasons.find((r) => r.value === x.reason)?.label }}</span>
      <FormControl
        v-else
        :model-value="x.reason"
        class="w-48"
        type="select"
        :options="leavingReasons"
        :aria-label="`Why ${x.name} left`"
        @update:model-value="saveDetail({ id: x.id, esic_leaving_reason: $event })"
      />
    </div>
  </section>

  <div v-if="!people.length" class="card">No one to pay in this month. Add employees in Set up.</div>
  <div v-else class="card isolate overflow-auto !p-0" :aria-busy="store.saving">
    <table class="w-full min-w-[1160px] text-sm">
      <thead class="bg-soft">
        <tr>
          <th class="left-0 z-10 w-60 md:sticky bg-soft p-2 text-left">Employee</th>
          <th v-for="[key, label] in inputs" :key="key" class="num p-2">{{ label }}</th>
          <th v-for="(_, name) in columns" :key="name" class="num p-2">{{ name }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(person, i) in people" :key="person.id" class="border-t border-line align-top">
          <td class="left-0 z-10 w-60 md:sticky min-w-60 space-y-2 bg-panel p-2">
            <div class="font-medium">{{ person.employee_name }}</div>
            <p
              v-for="w in slipOf(person.id)?.warnings"
              :key="w.code"
              class="note text-xs"
              :class="w.blocking ? 'note-fix' : 'note-check'"
            >
              <strong>{{ w.blocking ? 'Fix' : 'Check' }}:</strong> {{ w.message }}
            </p>
            <p v-if="unmarked(person.id)" class="note note-check text-xs">
              <strong>Check:</strong> {{ unmarked(person.id) }} {{ unmarked(person.id) === 1 ? 'day is' : 'days are' }} not
              marked in Attendance, and counted as paid.
            </p>
            <TextInput
              v-if="slipOf(person.id)?.warnings.some((w) => w.code === 'UAN')"
              v-model="uans[person.id]"
              placeholder="12-digit UAN, then Enter"
              :aria-label="`UAN for ${person.employee_name}`"
              @keydown.enter="saveUan(person)"
            />
            <FormControl
              v-if="Number(slipOf(person.id)?.paid_days) === 0"
              v-model="store.entries[person.id].esic_zero_days_reason"
              type="select"
              label="ESIC reason for no paid days"
              :options="zeroDayReasons"
              :disabled="locked"
            />
          </td>
          <td v-for="([key, label], j) in inputs" :key="key" class="w-24 p-1">
            <TextInput
              v-model="store.entries[person.id][key]"
              type="number"
              min="0"
              step="any"
              placeholder="0"
              :data-cell="`${i}-${j}`"
              :aria-label="`${label} for ${person.employee_name}`"
              :disabled="locked || (key === 'unpaid_days' && fromAttendance(person.id))"
              @keydown="move($event, i, j)"
            />
          </td>
          <td v-for="(column, name) in columns" :key="name" class="num whitespace-nowrap p-2">
            <button
              v-if="slipOf(person.id)"
              class="explain"
              :class="name === 'Net pay' && 'font-semibold'"
              :aria-label="`Explain ${name} for ${person.employee_name}, ${inr(column.value(slipOf(person.id)))}`"
              @click="explain(slipOf(person.id), name)"
            >
              {{ inr(column.value(slipOf(person.id))) }}
            </button>
            <span v-else>–</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <p class="mt-2 text-sm text-muted">
    Select any amount to see how it was worked out. Unpaid days come from Attendance for anyone marked there.
  </p>

  <Dialog v-model="open" :options="{ title: explaining?.title }">
    <template #body-content>
      <ExplainLines v-if="explaining?.lines.length" :lines="explaining.lines" />
      <p v-else class="text-sm">{{ explaining?.empty }}</p>
    </template>
  </Dialog>
  <Dialog
    v-model="confirming"
    :options="{
      title: `Mark as ${next?.toLowerCase()}?`,
      message:
        !locked
          ? 'Amounts stay locked unless you return the pay run to draft.'
          : 'This records that you have paid everyone and reduces advance balances. SaralPay does not move money. It cannot be undone.',
      actions: [{ label: `Mark ${next?.toLowerCase()}`, variant: 'solid', onClick: advance }],
    }"
  />
</template>
