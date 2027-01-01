<script setup>
import { reactive, ref } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import { toast } from '../motion/toast'
import ImportEmployees from './ImportEmployees.vue'
import SwipeRow from '../motion/SwipeRow.vue'
import { leavingReasons } from '../reasons'
import { act, inr, isAdmin, store } from '../store'
import { calm } from '../theme'

const firm = reactive({
  ...store.state.firm,
  epf_registered: Boolean(store.state.firm.epf_registered),
  esic_registered: Boolean(store.state.firm.esic_registered),
  pt_registered: Boolean(store.state.firm.pt_registered),
  lwf_registered: Boolean(store.state.firm.lwf_registered),
  state: store.state.firm.state || '',
  deduct_tds: Boolean(store.state.firm.deduct_tds),
  gratuity_applies: Boolean(store.state.firm.gratuity_applies),
})
const firmError = ref('')
const person = ref(null)
const error = ref('')
const form = ref(null)
const working = ref(false)
const importing = ref(false)

async function attempt(message, work, errorRef) {
  working.value = true
  errorRef.value = ''
  try {
    await work()
    toast.success(message)
    return true
  } catch (e) {
    errorRef.value = e.message
    return false
  } finally {
    working.value = false
  }
}
const saveFirm = () => attempt('Firm details saved', () => act('save_firm', { firm: { ...firm } }), firmError)

const blank = {
  employee_name: '', epf_member: true, eps_member: true, epf_on_actual_wages: false, has_disability: false,
  pt_exempt: false, lwf_excluded: false, old_regime: false,
  esic_covered_at_period_start: 'Not recorded', bank_last4: '', esic_leaving_reason: '',
  gender: '', category: '', employment_type: '', pan_last4: '', aadhaar_last4: '',
}
const bankAgain = ref('')
const checks = ['epf_member', 'eps_member', 'epf_on_actual_wages', 'has_disability', 'pt_exempt', 'lwf_excluded', 'old_regime']
function edit(existing) {
  person.value = { ...blank, ...existing, bank_account: '', pan: '', aadhaar: '' }
  for (const key of ['esic_leaving_reason', 'gender', 'category', 'employment_type']) person.value[key] ||= ''
  bankAgain.value = ''
  for (const key of checks) person.value[key] = Boolean(person.value[key])
  for (const [key] of [...pay, ...taxFields]) person.value[key] ||= ''
  taxBefore = taxOf(person.value)
  error.value = ''
  setTimeout(() => form.value?.scrollIntoView({ behavior: calm() ? 'auto' : 'smooth' }))
}
// The box being typed in reports a last change as it goes, so let it finish first
function closeForm() {
  document.activeElement?.blur()
  person.value = null
}
async function save() {
  if (person.value.bank_account && person.value.bank_account !== bankAgain.value) {
    error.value = 'The two bank account numbers do not match.'
    return
  }
  const p = { ...person.value }
  for (const [key] of pay) p[key] = Number(p[key]) || 0
  // Sent only when changed, because saving them replaces any details kept for another tax year
  const changed = taxOf(p) !== taxBefore
  for (const key of ['old_regime', ...taxFields.map(([k]) => k)]) {
    if (changed) p[key] = Number(p[key]) || 0
    else delete p[key]
  }
  if (await attempt(`${p.employee_name} saved`, () => act('save_employee', { employee: p }), error)) closeForm()
}
const listError = ref('')
const removing = ref('')
async function remove(p) {
  await attempt(`${p.employee_name} removed`, () => act('remove_employee', { employee: p.id }), listError)
  removing.value = ''
}
const fields = [
  ['employee_name', 'Full name, as on the UAN'], ['family_name', 'Father’s or spouse’s name'], ['designation', 'Designation'], ['department', 'Department'],
  ['date_of_birth', 'Date of birth', 'date'], ['joined_on', 'Joined on', 'date'], ['left_on', 'Last working day', 'date'],
  ['uan', 'UAN (12 digits)'], ['esic_number', 'ESIC number (10 digits)'], ['ifsc', 'IFSC of the bank branch'],
]
const pay = [
  ['basic', 'Basic (₹ a month)'], ['da', 'Dearness allowance (₹)'], ['hra', 'HRA (₹)'],
  ['special', 'Special allowance (₹)'], ['advance_outstanding', 'Advance outstanding (₹)'], ['advance_instalment', 'Monthly instalment (₹)'],
]
const taxFields = [
  ['outside_salary', 'Taxable pay since 1 April not in SaralPay (₹)'], ['outside_tds', 'Income tax deducted from that pay (₹)'],
  ['other_income', 'Other income they declared (₹)'], ['other_tds', 'Tax deducted from other income (₹)'],
]
const claims = ['tax_claims', 'Exemptions and deductions accepted for the year (₹)']
taxFields.push(claims)
const taxOf = (p) => JSON.stringify([Boolean(p.old_regime), ...taxFields.map(([key]) => Number(p[key]) || 0)])
let taxBefore = ''
const firmFields = [
  ['employer_name', 'Name of the employer'], ['owner_name', 'Name of the owner'],
  ['pan_tan', 'PAN or TAN of the employer'], ['lin', 'Labour Identification Number (LIN)'],
]
const choices = (...values) => [{ label: 'Not recorded', value: '' }, ...values.map((v) => ({ label: v, value: v }))]
const genders = choices('Female', 'Male', 'Transgender')
const registerChoices = [
  ['category', 'Skill category', choices('Highly Skilled', 'Skilled', 'Semi skilled', 'Unskilled')],
  ['employment_type', 'Type of employment', choices('Permanent', 'Temporary', 'Fixed Term', 'Trainee', 'Badli')],
]
const registerFields = [
  ['surname', 'Surname'], ['place_of_birth', 'Place of birth'], ['nationality', 'Nationality'], ['education', 'Education level'],
  ['posting', 'Details of posting'], ['promotion', 'Promotion'], ['mobile', 'Mobile number'], ['bank_name', 'Bank name'],
  ['service_book', 'Service book number'], ['identification_mark', 'Mark of identification'], ['nominee', 'Nominee'],
  ['family_details', 'Details of family'], ['present_address', 'Present address'], ['permanent_address', 'Permanent address'],
  ['remarks', 'Remarks'],
]
const covered = [
  { label: 'Not recorded', value: 'Not recorded' }, { label: 'Yes', value: 'Yes' }, { label: 'No', value: 'No' },
]
</script>

<template>
  <div class="space-y-4">
    <form class="card" @submit.prevent="saveFirm">
      <h2 class="mb-3 font-semibold">Your firm</h2>
      <p v-if="!isAdmin" class="mb-3 text-sm text-muted">Only an admin can change these.</p>
      <div class="grid gap-3 sm:grid-cols-2">
        <FormControl v-model="firm.firm_name" label="Firm name" :disabled="!isAdmin" />
        <FormControl v-model="firm.address" label="Address" :disabled="!isAdmin" />
        <FormControl v-model="firm.headcount" type="number" min="0" label="People working in the firm" :disabled="!isAdmin" />
        <FormControl
          v-model="firm.epf_rate"
          type="select"
          label="EPF rate"
          :options="[{ label: '12%', value: '12' }, { label: '10%', value: '10' }]"
          :disabled="!isAdmin"
        />
        <FormControl
          v-model="firm.state"
          type="select"
          label="State"
          :options="[{ label: 'Not chosen: national rules only', value: '' }, { label: 'Maharashtra', value: 'Maharashtra' }]"
          :disabled="!isAdmin"
        />
        <FormControl v-for="[key, label] in firmFields" :key="key" v-model="firm[key]" :label="label" :disabled="!isAdmin" />
        <FormControl v-model="firm.epf_registered" type="checkbox" label="Registered for EPF" :disabled="!isAdmin" />
        <FormControl v-model="firm.esic_registered" type="checkbox" label="Registered for ESIC" :disabled="!isAdmin" />
        <FormControl v-model="firm.deduct_tds" type="checkbox" label="Deduct income tax (TDS) from salaries" :disabled="!isAdmin" />
        <FormControl
          v-model="firm.gratuity_applies"
          type="checkbox"
          label="Gratuity applies: 10 or more people on any day in the past year"
          :disabled="!isAdmin"
        />
        <template v-if="firm.state">
          <FormControl v-model="firm.pt_registered" type="checkbox" label="Registered for Profession Tax (PTRC)" :disabled="!isAdmin" />
          <FormControl v-model="firm.lwf_registered" type="checkbox" label="Registered for the Labour Welfare Fund" :disabled="!isAdmin" />
        </template>
      </div>
      <p v-if="firmError" role="alert" class="mt-3 text-sm text-bad">{{ firmError }}</p>
      <Button v-if="isAdmin" class="mt-4" type="submit" label="Save firm details" :disabled="working" />
    </form>

    <ImportEmployees v-if="importing" @close="importing = false" />
    <section class="card">
      <div class="mb-2 flex flex-wrap items-center justify-between gap-3">
        <h2 class="font-semibold">Employees</h2>
        <div class="flex flex-wrap gap-2">
          <Button label="Import from Excel or CSV" @click="importing = true" />
          <Button label="Add employee" @click="edit()" />
        </div>
      </div>
      <p class="mb-2 text-sm text-muted">Changes do not affect pay runs that are already approved or paid.</p>
      <p v-if="listError" role="alert" class="note note-fix mb-2">{{ listError }}</p>
      <p v-if="!store.state.employees.length" class="text-sm text-muted">No employees yet.</p>
      <TransitionGroup name="fold">
        <div v-for="p in store.state.employees" :key="p.id" class="fold">
          <div class="border-t border-line">
            <SwipeRow :label="p.employee_name" class="py-2 text-sm">
              <div class="font-medium">{{ p.employee_name }}</div>
              <div class="text-muted">
                {{ p.designation || 'No designation' }}, basic {{ inr(p.basic) }}<span v-if="p.left_on">, last day {{ p.left_on }}</span>
              </div>
              <template #actions>
                <template v-if="removing !== p.id">
                  <Button :label="`Edit ${p.employee_name}`" @click="edit(p)">Edit</Button>
                  <Button v-if="isAdmin" :label="`Remove ${p.employee_name}`" @click="removing = p.id">Remove</Button>
                </template>
                <template v-else>
                  <Button theme="red" variant="solid" label="Delete for good" :disabled="working" @click="remove(p)" />
                  <Button label="Keep" @click="removing = ''" />
                </template>
              </template>
            </SwipeRow>
          </div>
        </div>
      </TransitionGroup>
    </section>

    <form v-if="person" ref="form" class="card" @submit.prevent="save">
      <h2 class="mb-3 font-semibold">{{ person.id ? `Edit ${person.employee_name}` : 'New employee' }}</h2>
      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <FormControl v-for="[key, label, type] in fields" :key="key" v-model="person[key]" :label="label" :type="type || 'text'" />
        <FormControl
          v-model="person.bank_account"
          label="Bank account number"
          autocomplete="off"
          :placeholder="person.bank_last4 ? `Saved, ending ${person.bank_last4}. Type to replace` : ''"
        />
        <FormControl v-if="person.bank_account" v-model="bankAgain" label="Bank account number again" autocomplete="off" />
        <FormControl
          v-if="person.left_on"
          v-model="person.esic_leaving_reason"
          type="select"
          label="Why they left, for ESIC"
          :options="leavingReasons"
        />
        <FormControl v-model="person.gender" type="select" label="Gender" :options="genders" />
      </div>
      <h3 class="mb-2 mt-5 text-sm font-semibold">Monthly pay and advance</h3>
      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <FormControl v-for="[key, label] in pay" :key="key" v-model="person[key]" :label="label" type="number" min="0" step="any" />
      </div>
      <h3 class="mb-2 mt-5 text-sm font-semibold">Contributions and taxes</h3>
      <div class="grid gap-3 sm:grid-cols-2">
        <FormControl v-model="person.epf_member" type="checkbox" label="EPF member" />
        <FormControl v-model="person.eps_member" type="checkbox" label="Pension (EPS) member" />
        <FormControl v-model="person.epf_on_actual_wages" type="checkbox" label="Contribute on full wages, above the ceiling" />
        <FormControl v-model="person.has_disability" type="checkbox" label="Person with disability (higher ESIC ceiling)" />
        <template v-if="firm.state">
          <FormControl
            v-model="person.pt_exempt"
            type="checkbox"
            label="Exempt from Profession Tax, such as by a disability certificate"
          />
          <FormControl
            v-model="person.lwf_excluded"
            type="checkbox"
            label="Not in the Labour Welfare Fund: manager, supervisor above ₹3,500, or apprentice"
          />
        </template>
        <FormControl v-model="person.esic_covered_at_period_start" type="select" label="Covered by ESIC on the last 1 April or 1 October?" :options="covered" />
      </div>
      <template v-if="firm.deduct_tds">
        <h3 class="mb-1 mt-5 text-sm font-semibold">Income tax for {{ store.state.tax_year }}</h3>
        <p class="mb-2 text-sm text-muted">
          Everyone is in the default regime unless they opt out. Enter pay and tax from a previous employer, or from months before
          you used SaralPay, as shown on their Form 130 or old payslips.
        </p>
      </template>
      <h3 v-else class="mb-2 mt-5 text-sm font-semibold">Income tax</h3>
      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <FormControl
          v-model="person.pan"
          label="PAN"
          autocomplete="off"
          :placeholder="person.pan_last4 ? `Saved, ending ${person.pan_last4}. Type to replace` : 'Stored encrypted'"
        />
        <template v-if="firm.deduct_tds">
          <FormControl
            v-for="[key, label] in taxFields.filter((f) => f !== claims || person.old_regime)"
            :key="key"
            v-model="person[key]"
            :label="label"
            type="number"
            min="0"
            step="any"
          />
          <FormControl v-model="person.old_regime" type="checkbox" label="Opted out of the default regime (old regime)" />
        </template>
      </div>
      <p v-if="firm.deduct_tds && person.old_regime" class="mt-2 text-sm text-muted">
        Include HRA exemption, their own EPF, insurance and home loan interest, after checking the proof in their Form 124. The standard
        deduction and Profession Tax are taken off automatically.
      </p>
      <details class="mt-5">
        <summary class="cursor-pointer text-sm font-semibold">More details for the employee register (optional)</summary>
        <div class="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <FormControl v-for="[key, label, options] in registerChoices" :key="key" v-model="person[key]" type="select" :label="label" :options="options" />
          <FormControl v-for="[key, label] in registerFields" :key="key" v-model="person[key]" :label="label" />
          <FormControl
            v-for="[key, label] in [['aadhaar', 'Aadhaar number']]"
            :key="key"
            v-model="person[key]"
            :label="label"
            autocomplete="off"
            :placeholder="person[`${key}_last4`] ? `Saved, ending ${person[`${key}_last4`]}. Type to replace` : 'Stored encrypted'"
          />
        </div>
      </details>
      <p v-if="error" role="alert" class="mt-3 text-sm text-bad">{{ error }}</p>
      <div class="mt-4 flex gap-2">
        <Button class="brand" variant="solid" type="submit" label="Save employee" :disabled="working" />
        <Button label="Cancel" @click="closeForm" />
      </div>
    </form>
  </div>
</template>
