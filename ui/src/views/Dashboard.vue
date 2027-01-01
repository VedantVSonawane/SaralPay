<script setup>
import { computed, reactive, ref } from 'vue'
import { Badge, Button, FormControl } from 'frappe-ui'
import { toast } from '../motion/toast'
import { downloadBankList, downloadFiles, downloadTds } from '../api'
import FaceStack from '../motion/FaceStack.vue'
import RollingNumber from '../motion/RollingNumber.vue'
import SortableCards from '../motion/SortableCards.vue'
import { act, inr, monthName, isAdmin, locked, needFixing, people, result, status, store } from '../store'

defineEmits(['go'])
const downloading = ref(false)
const system = computed(() => store.state.system)
const backupProblem = computed(() => {
  if (!system.value) return ''
  if (system.value.backup_hours === null) return 'No backup has been made yet.'
  return system.value.backup_hours >= 48 ? `The last backup is ${Math.floor(system.value.backup_hours / 24)} days old.` : ''
})
const totals = computed(() => result.value?.totals)
const show = (key) => (totals.value ? inr(totals.value[key]) : '–')
const day = (date) => new Date(date + 'T00:00').toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' })
const bank = computed(() => store.state.bank)
async function download(get) {
  downloading.value = true
  try {
    await get(store.month)
  } catch (error) {
    toast.error(error.message)
  }
  downloading.value = false
}

const challanFields = computed(() => [
  ['epf_challan', 'EPF challan (TRRN)'], ['esic_challan', 'ESIC challan number'],
  ['tds_challan', 'Income tax (TDS) challan'], ['tds_deposited_on', 'Income tax deposited on', 'date'],
  ...(store.state.firm.state ? [['pt_challan', 'Profession Tax challan'], ['lwf_challan', 'Labour Welfare Fund receipt']] : []),
])
const challans = reactive(Object.fromEntries(['epf_challan', 'esic_challan', 'pt_challan', 'lwf_challan', 'tds_challan', 'tds_deposited_on'].map((f) => [f, store.state[f]])))
async function saveChallans() {
  try {
    await act('save_challans', { challans: { ...challans } })
    toast.success('Challan numbers saved')
  } catch (error) {
    toast.error(error.message)
  }
}

const titles = {
  files: 'Payslips and filing files', dues: 'To pay to the government', bank: 'Bank payment list', challans: 'Challan numbers',
  tds: 'Quarterly income tax statement (Form 138)', charges: 'Worked out on the firm’s totals', history: 'History',
}
const has = computed(() => ({
  files: result.value, dues: result.value?.dues?.length, bank: result.value, challans: locked.value,
  tds: isAdmin.value && store.state.firm.deduct_tds, charges: result.value?.firm_charges.length, history: store.state.history.length,
}))
// Each person's own order, kept in their browser
const saved = () => {
  try {
    return JSON.parse(localStorage.getItem('saralpay-dashboard')) ?? []
  } catch {
    return []
  }
}
const order = ref([...new Set([...saved().filter((id) => id in titles), ...Object.keys(titles)])])
const cards = computed(() => order.value.filter((id) => has.value[id]).map((id) => ({ id, title: titles[id] })))
function arrange(ids) {
  const next = [...ids]
  order.value = order.value.map((id) => (has.value[id] ? next.shift() : id)) // hidden cards keep their places
  try {
    localStorage.setItem('saralpay-dashboard', JSON.stringify(order.value))
  } catch {
    // private windows may refuse; the order then lasts until the page closes
  }
}
</script>

<template>
  <p v-if="backupProblem" class="note note-check mb-3">
    <strong>Check:</strong> {{ backupProblem }} Ask whoever runs SaralPay to look at the backup service.
  </p>
  <div v-if="system?.waiting" class="note note-check mb-3 flex flex-wrap items-center gap-3">
    <span>{{ system.waiting }} {{ system.waiting === 1 ? 'person is' : 'people are' }} waiting for you to approve their account.</span>
    <Button label="Open People" @click="$emit('go', 'People')" />
  </div>
  <div v-if="system?.email_off || system?.emails_failed" class="note note-check mb-3 flex flex-wrap items-center gap-3">
    <span>{{ system.email_off ? 'Email is not connected, so invitations and sign-in codes reach nobody.' : 'Some emails could not be sent.' }}</span>
    <Button label="See why" @click="$emit('go', 'People')" />
  </div>
  <p v-if="system?.errors" class="note note-check mb-3">
    <strong>Check:</strong> SaralPay recorded {{ system.errors }} {{ system.errors === 1 ? 'error' : 'errors' }} in the past 7
    days. Ask whoever runs SaralPay to read the Error Log.
  </p>
  <section v-if="!store.state.employees.length" class="card mb-4">
    <h2 class="font-semibold">Start here</h2>
    <p class="mb-3 mt-1 text-sm text-muted">Enter your firm’s details, then add your employees one by one or from an Excel file.</p>
    <Button class="brand" variant="solid" label="Set up your firm" @click="$emit('go', 'Set up')" />
  </section>
  <div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
    <div class="card">
      <p class="text-sm text-muted">Net pay</p>
      <p class="text-2xl font-bold"><RollingNumber :value="show('net')" name="net" /></p>
      <p class="text-xs text-muted">{{ people.length }} {{ people.length === 1 ? 'employee' : 'employees' }}, {{ monthName(store.month) }}</p>
      <FaceStack v-if="people.length" class="mt-2" :names="people.map((p) => p.employee_name)" @open="$emit('go', 'Pay run')" />
    </div>
    <div class="card">
      <p class="text-sm text-muted">Deducted from employees</p>
      <p class="text-2xl font-bold"><RollingNumber :value="show('deducted')" name="deducted" /></p>
      <p class="text-xs text-muted">EPF, ESIC, taxes and advances</p>
    </div>
    <div class="card">
      <p class="text-sm text-muted">Employer contributions</p>
      <p class="text-2xl font-bold"><RollingNumber :value="show('employer')" name="employer" /></p>
      <p class="text-xs text-muted">On top of pay</p>
    </div>
    <div class="card">
      <p class="mb-2 text-sm text-muted">Pay run</p>
      <Badge size="lg" :theme="locked ? 'green' : 'orange'" :label="status" />
      <p v-if="needFixing" class="mt-2 text-xs text-bad">{{ needFixing }} to fix before approval</p>
    </div>
  </div>
  <Button v-if="store.state.employees.length" class="brand my-4" variant="solid" label="Open pay run" @click="$emit('go', 'Pay run')" />
  <SortableCards v-if="store.state.employees.length" v-slot="{ id }" :items="cards" @order="arrange">
    <div v-if="id === 'files'" class="mt-1">
      <p class="mb-3 text-sm text-muted">
        One ZIP with payslips, the EPF ECR, the ESIC file and contribution totals.
      </p>
      <ul v-if="result.filing_problems.length" class="mb-3 space-y-2">
        <li v-for="problem in result.filing_problems" :key="problem" class="note note-fix">{{ problem }}</li>
      </ul>
      <p v-for="w in result.warnings" :key="w.code" class="note note-check mb-3">{{ w.message }}</p>
      <Button label="Download ZIP" :disabled="!locked || downloading" :loading="downloading" @click="download(downloadFiles)" />
      <p v-if="!locked" class="mt-2 text-sm text-muted">Available after the pay run is approved.</p>
      <p v-else-if="result.filing_problems.length" class="mt-2 text-sm text-bad">
        A filing file with a problem is left out of the ZIP.
      </p>
    </div>
    <div v-else-if="id === 'dues'" class="mt-1">
      <div v-for="d in result.dues" :key="d.name" class="flex justify-between gap-4 border-t border-line py-2 text-sm">
        <div>{{ d.name }}<p class="text-xs text-muted">By {{ day(d.due) }}. {{ d.note }}</p></div>
        <span class="num">{{ inr(d.total) }}</span>
      </div>
    </div>
    <div v-else-if="id === 'bank'" class="mt-1">
      <p v-if="!bank" class="text-sm text-muted">
        This pay run was approved before SaralPay made bank payment lists.
      </p>
      <template v-else>
        <p class="mb-3 text-sm text-muted">
          {{ bank.count }} {{ bank.count === 1 ? 'person' : 'people' }} by bank transfer, {{ inr(bank.total) }} in total. SaralPay
          does not move money: use the Excel file to make the payments at your bank.
        </p>
        <div v-if="bank.unlisted.length" class="note note-check mb-3">
          <p class="font-medium">Not in the list. Add their bank details before approval, or pay them another way:</p>
          <p v-for="(u, i) in bank.unlisted" :key="i">{{ u.name }}, {{ inr(u.amount) }}: {{ u.reason }}</p>
        </div>
        <p v-if="bank.changed.length" class="note note-check mb-3">
          <strong>Check:</strong> bank details changed since the last paid month for {{ bank.changed.join(', ') }}. Ask each
          person before you pay.
        </p>
        <p v-for="check in bank.checks" :key="check" class="note note-check mb-3">{{ check }}</p>
        <Button
          v-if="isAdmin"
          label="Download bank list"
          :disabled="!locked || downloading || !bank.count"
          @click="download(downloadBankList)"
        />
        <p v-if="!isAdmin" class="text-sm text-muted">Only an admin can download it, because it has full account numbers.</p>
        <p v-else-if="!locked" class="mt-2 text-sm text-muted">
          Available after approval, which also locks the bank details used.
        </p>
        <p v-else class="mt-2 text-sm text-muted">
          Uses the bank details as they were at approval. The file has full account numbers, so delete it once you have paid.
        </p>
      </template>
    </div>
    <div v-else-if="id === 'challans'" class="mt-1">
      <p class="mb-3 text-sm text-muted">Record these after paying on each government portal.</p>
      <div class="flex flex-wrap items-end gap-3">
        <FormControl v-for="[key, label, type] in challanFields" :key="key" v-model="challans[key]" :label="label" :type="type || 'text'" />
        <Button label="Save numbers" @click="saveChallans" />
      </div>
    </div>
    <div v-else-if="id === 'tds'" class="mt-1">
      <p class="mb-3 text-sm text-muted">
        {{ store.state.tds_quarter.name }}, to file by {{ day(store.state.tds_quarter.due) }}. This worksheet has the figures to enter
        in the tax department's own software. It has full PANs, so delete it once you have filed.
      </p>
      <Button label="Download worksheet" :disabled="downloading" @click="download(downloadTds)" />
    </div>
    <div v-else-if="id === 'charges'" class="mt-1">
      <div v-for="line in result.firm_charges" :key="line.code" class="flex justify-between gap-4 border-t border-line py-2 text-sm">
        <div>{{ line.label }}<p class="text-xs text-muted">{{ line.why }}</p></div>
        <span class="num">{{ inr(line.amount) }}</span>
      </div>
    </div>
    <div v-else-if="id === 'history'" class="mt-1">
      <p v-for="(event, i) in store.state.history" :key="i" class="border-t border-line py-2 text-sm">
        {{ event.when }}: {{ event.who }} changed this pay run from {{ event.from.toLowerCase() }} to {{ event.to.toLowerCase() }}.
      </p>
    </div>
  </SortableCards>
</template>
