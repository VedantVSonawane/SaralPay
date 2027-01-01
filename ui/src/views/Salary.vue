<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { FormControl } from 'frappe-ui'
import { call } from '../api'
import RollingNumber from '../motion/RollingNumber.vue'
import { inr, monthName, store } from '../store'
import ExplainLines from './ExplainLines.vue'

const pay = reactive({ basic: '12000', da: '', hra: '14000', special: '4000' })
const slip = ref(null)
const rules = ref(null)
const error = ref('')
const warning = computed(() => slip.value?.warnings.find((w) => w.code === 'WAGE_STRUCTURE'))
const parts = [['basic', 'Basic'], ['da', 'Dearness allowance'], ['hra', 'HRA'], ['special', 'Special allowance']]

let timer
let latest = 0
watch(
  () => JSON.stringify([pay, store.month]),
  () => {
    const turn = ++latest
    clearTimeout(timer)
    timer = setTimeout(async () => {
      try {
        const answer = await call('salary_check', { month: store.month, ...pay })
        if (turn === latest) [slip.value, rules.value, error.value] = [answer.payslips[0], answer.rules, '']
      } catch (e) {
        if (turn === latest) [slip.value, error.value] = [null, e.message]
      }
    }, 250)
  },
  { immediate: true },
)
</script>

<template>
  <div class="grid items-start gap-4 lg:grid-cols-2">
    <div class="card space-y-3">
      <p class="text-sm text-muted">Try a monthly salary for a full month, {{ monthName(store.month) }}. This does not change any employee.<template v-if="store.state.firm.state"> Profession Tax uses the rate for men.</template><template v-if="store.state.firm.deduct_tds"> Income tax assumes twelve equal months in the default regime.</template></p>
      <FormControl v-for="[key, label] in parts" :key="key" v-model="pay[key]" type="number" min="0" step="any" :label="`${label} (₹)`" />
    </div>
    <div class="card">
      <p v-if="error" role="alert" class="text-sm text-bad">{{ error }}</p>
      <template v-else-if="slip">
        <p v-if="warning" class="note note-check mb-3">{{ warning.message }}</p>
        <div class="mb-3 flex justify-between border-b border-line pb-3 text-lg font-semibold">
          <span>Take-home pay</span><RollingNumber :value="inr(slip.net)" name="take-home" />
        </div>
        <ExplainLines :rules="rules" :lines="[slip.wages, ...slip.deductions, ...slip.employer]" />
      </template>
    </div>
  </div>
</template>
