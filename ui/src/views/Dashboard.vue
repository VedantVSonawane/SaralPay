<script setup>
import { computed, reactive, ref } from 'vue'
import { Badge, Button, FormControl, toast } from 'frappe-ui'
import { downloadBankList, downloadFiles, downloadTds } from '../api'
import { act, inr, isAdmin, locked, needFixing, people, result, status, store } from '../store'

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
</script>

<template>
  <p v-if="backupProblem" class="note note-check mb-3">
    <strong>Check:</strong> {{ backupProblem }} Ask whoever runs SaralPay to look at the backup service.
  </p>
  <div v-if="system?.waiting" class="note note-check mb-3 flex flex-wrap items-center gap-3">
    <span>{{ system.waiting }} {{ system.waiting === 1 ? 'person is' : 'people are' }} waiting for you to approve their account.</span>
    <Button label="Open People" @click="$emit('go', 'People')" />
  </div>
  <p v-if="system?.errors" class="note note-check mb-3">
    <strong>Check:</strong> SaralPay recorded {{ system.errors }} {{ system.errors === 1 ? 'error' : 'errors' }} in the past 7
    days. Ask whoever runs SaralPay to read the Error Log.
  </p>
  <div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
    <div class="card">
      <p class="text-sm text-slate-600">Net pay</p>
      <p class="text-2xl font-bold">{{ show('net') }}</p>
      <p class="text-xs text-slate-600">{{ people.length }} employees, {{ store.month }}</p>
    </div>
    <div class="card">
      <p class="text-sm text-slate-600">Deducted from employees</p>
      <p class="text-2xl font-bold">{{ show('deducted') }}</p>
      <p class="text-xs text-slate-600">EPF, ESIC, taxes and advances</p>
    </div>
    <div class="card">
      <p class="text-sm text-slate-600">Employer contributions</p>
      <p class="text-2xl font-bold">{{ show('employer') }}</p>
      <p class="text-xs text-slate-600">On top of pay</p>
    </div>
    <div class="card">
      <p class="mb-2 text-sm text-slate-600">Pay run</p>
      <Badge size="lg" :theme="locked ? 'green' : 'orange'" :label="status" />
      <p v-if="needFixing" class="mt-2 text-xs text-red-700">{{ needFixing }} to fix before approval</p>
    </div>
  </div>
  <Button class="brand my-4" variant="solid" label="Open pay run" @click="$emit('go', 'Pay run')" />
  <section v-if="result" class="card">
    <h2 class="font-semibold">Payslips and filing files</h2>
    <p class="mb-3 text-sm text-slate-600">
      One ZIP with payslips, the EPF ECR, the ESIC file and contribution totals.
    </p>
    <ul v-if="result.filing_problems.length" class="mb-3 space-y-2">
      <li v-for="problem in result.filing_problems" :key="problem" class="note note-fix">{{ problem }}</li>
    </ul>
    <p v-for="w in result.warnings" :key="w.code" class="note note-check mb-3">{{ w.message }}</p>
    <Button label="Download ZIP" :disabled="!locked || downloading" :loading="downloading" @click="download(downloadFiles)" />
    <p v-if="!locked" class="mt-2 text-sm text-slate-600">Available after the pay run is approved.</p>
    <p v-else-if="result.filing_problems.length" class="mt-2 text-sm text-red-700">
      A filing file with a problem is left out of the ZIP.
    </p>
  </section>
  <section v-if="result?.dues?.length" class="card mt-4">
    <h2 class="mb-2 font-semibold">To pay to the government</h2>
    <div v-for="d in result.dues" :key="d.name" class="flex justify-between gap-4 border-t border-[#E2E8F0] py-2 text-sm">
      <div>{{ d.name }}<p class="text-xs text-slate-600">By {{ day(d.due) }}. {{ d.note }}</p></div>
      <span class="num">{{ inr(d.total) }}</span>
    </div>
  </section>
  <section v-if="result" class="card mt-4">
    <h2 class="font-semibold">Bank payment list</h2>
    <p v-if="!bank" class="text-sm text-slate-600">
      This pay run was approved before SaralPay made bank payment lists.
    </p>
    <template v-else>
      <p class="mb-3 text-sm text-slate-600">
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
      <p v-if="!isAdmin" class="text-sm text-slate-600">Only an admin can download it, because it has full account numbers.</p>
      <p v-else-if="!locked" class="mt-2 text-sm text-slate-600">
        Available after approval, which also locks the bank details used.
      </p>
      <p v-else class="mt-2 text-sm text-slate-600">
        Uses the bank details as they were at approval. The file has full account numbers, so delete it once you have paid.
      </p>
    </template>
  </section>
  <section v-if="locked" class="card mt-4">
    <h2 class="mb-2 font-semibold">Challan numbers</h2>
    <p class="mb-3 text-sm text-slate-600">Record these after paying on each government portal.</p>
    <div class="flex flex-wrap items-end gap-3">
      <FormControl v-for="[key, label, type] in challanFields" :key="key" v-model="challans[key]" :label="label" :type="type || 'text'" />
      <Button label="Save numbers" @click="saveChallans" />
    </div>
  </section>
  <section v-if="isAdmin && store.state.firm.deduct_tds" class="card mt-4">
    <h2 class="font-semibold">Quarterly income tax statement (Form 138)</h2>
    <p class="mb-3 text-sm text-slate-600">
      {{ store.state.tds_quarter.name }}, to file by {{ day(store.state.tds_quarter.due) }}. This worksheet has the figures to enter
      in the tax department's own software. It has full PANs, so delete it once you have filed.
    </p>
    <Button label="Download worksheet" :disabled="downloading" @click="download(downloadTds)" />
  </section>
  <section v-if="result?.firm_charges.length" class="card mt-4">
    <h2 class="mb-2 font-semibold">Worked out on the firm's totals</h2>
    <div v-for="line in result.firm_charges" :key="line.code" class="flex justify-between gap-4 border-t border-[#E2E8F0] py-2 text-sm">
      <div>{{ line.label }}<p class="text-xs text-slate-600">{{ line.why }}</p></div>
      <span class="num">{{ inr(line.amount) }}</span>
    </div>
  </section>
  <section v-if="store.state.history.length" class="card mt-4">
    <h2 class="mb-2 font-semibold">History</h2>
    <p v-for="(event, i) in store.state.history" :key="i" class="border-t border-[#E2E8F0] py-2 text-sm">
      {{ event.when }}: {{ event.who }} changed this pay run from {{ event.from.toLowerCase() }} to {{ event.to.toLowerCase() }}.
    </p>
  </section>
</template>
