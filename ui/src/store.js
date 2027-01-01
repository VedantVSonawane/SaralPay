import { computed, reactive, watch } from 'vue'
import { call } from './api'

export const stages = ['Draft', 'Approved', 'Paid']
export const inr = (v) =>
  '₹' + Number(v).toLocaleString('en-IN', { minimumFractionDigits: Number(v) % 1 ? 2 : 0, maximumFractionDigits: 2 })
export const percent = (v) => `${+(Number(v) * 100).toFixed(4)}%`

const now = new Date()
const thisMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`

export const store = reactive({
  month: thisMonth,
  ready: false, // the chosen month has loaded
  state: null, // the last answer from the server
  entries: {}, // this month's entries, as typed
  error: '',
  saving: false,
})

const entryFields = ['unpaid_days', 'overtime_hours', 'bonus', 'arrears', 'reimbursement', 'esic_zero_days_reason']
const isMoney = (field) => field !== 'esic_zero_days_reason'

export const result = computed(() => store.state?.result)
export const status = computed(() => store.state?.status ?? 'Draft')
export const locked = computed(() => status.value !== 'Draft')
export const isAdmin = computed(() => Boolean(store.state?.user.is_admin))
export const people = computed(() => {
  const inMonth = new Set(store.state?.in_month)
  return store.state?.employees.filter((p) => inMonth.has(p.id)) ?? []
})
export const slipOf = (id) => result.value?.payslips.find((s) => s.id === id)
export const needFixing = computed(
  () => result.value?.payslips.filter((s) => s.warnings.some((w) => w.blocking)).length ?? 0,
)

const clean = (entries) =>
  Object.fromEntries(
    Object.entries(entries).map(([id, entry]) => [
      id,
      Object.fromEntries(entryFields.map((f) => [f, isMoney(f) ? Number(entry[f]) || 0 : entry[f] || ''])),
    ]),
  )
const signature = () => JSON.stringify(clean(store.entries))
let savedSignature = ''
export const unsaved = computed(() => store.ready && signature() !== savedSignature)

// keepTyped: leave what the person typed since the request was sent
function accept(state, keepTyped = false) {
  const typed = store.entries
  const entries = {}
  for (const id of state.in_month) {
    const saved = state.entries[id] ?? {}
    entries[id] = Object.fromEntries(entryFields.map((f) => [f, saved[f] || '']))
  }
  store.entries = entries
  savedSignature = signature()
  if (keepTyped) for (const id of state.in_month) if (typed[id]) store.entries[id] = typed[id]
  store.state = state
  store.error = state.error
  store.ready = true
}

let loading = 0
export async function load() {
  const turn = ++loading
  clearTimeout(timer)
  store.ready = false
  store.error = ''
  try {
    const state = await call('get_state', { month: store.month })
    if (turn === loading) accept(state)
  } catch (e) {
    if (turn === loading) store.error = e.message
  }
}

// One request at a time, so a save never uses an out-of-date version.
let queue = Promise.resolve()
function request(method, args, keepTyped) {
  const work = queue.then(async () => {
    const month = store.month
    const state = await call(method, { month, version: store.state?.version ?? '', ...args() })
    if (month === store.month) accept(state, keepTyped)
  })
  queue = work.catch(() => {})
  return work
}

let timer
export async function saveEntries() {
  clearTimeout(timer)
  if (!unsaved.value) return true
  store.saving = true
  try {
    await request('save_entries', () => ({ entries: clean(store.entries) }), true)
    return true
  } catch (e) {
    store.error = `Not saved. ${e.message}`
    return false
  } finally {
    store.saving = false
  }
}
watch(
  () => store.ready && signature(),
  (value) => {
    clearTimeout(timer)
    if (value && value !== savedSignature && !locked.value) timer = setTimeout(saveEntries, 500)
  },
)

// These throw on failure, so the form or button that called them can show why.
const argsFor = (method, args) =>
  ['save_firm', 'save_employee', 'remove_employee', 'save_challans'].includes(method) ? { version: undefined, ...args } : args
export async function act(method, args = {}) {
  if (!locked.value && !(await saveEntries())) throw new Error(store.error)
  await request(method, () => argsFor(method, args), true)
}

export async function changeMonth(month) {
  if (!month || month === store.month) return
  if (!locked.value && !(await saveEntries())) return
  store.month = month
  await load()
}
