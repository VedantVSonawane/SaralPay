<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Button, FrappeUIProvider } from 'frappe-ui'
import Onboarding from './views/Onboarding.vue'
import Dashboard from './views/Dashboard.vue'
import Attendance from './views/Attendance.vue'
import PayRun from './views/PayRun.vue'
import People from './views/People.vue'
import Profile from './views/Profile.vue'
import Salary from './views/Salary.vue'
import Payslips from './views/Payslips.vue'
import Settlement from './views/Settlement.vue'
import Registers from './views/Registers.vue'
import { signOut } from './api'
import { isAdmin, load, store, unsaved } from './store'

const views = { Dashboard, 'Set up': Onboarding, Attendance, 'Pay run': PayRun, Payslips, 'Final settlement': Settlement, Registers, 'Salary check': Salary, People, 'My profile': Profile }
const shown = computed(() => Object.keys(views).filter((name) => name !== 'People' || isAdmin.value))
const page = ref('Dashboard')

const warn = (event) => unsaved.value && event.preventDefault()
onMounted(() => {
  window.addEventListener('beforeunload', warn)
  load()
})
onBeforeUnmount(() => window.removeEventListener('beforeunload', warn))
</script>

<template>
  <FrappeUIProvider>
    <div class="min-h-screen md:flex">
      <nav class="flex gap-1 overflow-x-auto bg-[#0F172A] p-3 md:w-56 md:shrink-0 md:flex-col" aria-label="Main">
        <div class="mr-3 px-2 py-1 text-lg font-bold text-white">SaralPay</div>
        <button
          v-for="name in shown"
          :key="name"
          class="whitespace-nowrap rounded-lg px-3 py-2 text-left text-sm text-slate-300 hover:bg-white/10"
          :class="page === name && '!bg-[#1E40AF] !text-white'"
          :aria-current="page === name ? 'page' : undefined"
          @click="page = name"
        >
          {{ name }}
        </button>
        <div v-if="store.state" class="flex items-center gap-2 px-3 text-sm text-slate-300 md:mt-auto md:block md:py-3">
          <div class="whitespace-nowrap">{{ store.state.user.name }}</div>
          <button class="whitespace-nowrap underline underline-offset-4 hover:text-white" @click="signOut">Sign out</button>
        </div>
      </nav>
      <main class="min-w-0 flex-1 p-4 md:p-6">
        <h1 class="mb-1 text-xl font-semibold text-[#0F172A]">{{ page }}</h1>
        <p class="mb-4 text-sm text-slate-600">
          In development. No accountant has checked the legal rules yet, so do not use this for real payroll.
        </p>
        <div v-if="store.error" role="alert" class="note note-fix mb-3 flex flex-wrap items-center gap-3">
          <span>{{ store.error }}</span>
          <Button label="Reload saved data" @click="load" />
        </div>
        <component :is="views[page]" v-if="store.ready" @go="page = $event" />
        <p v-else-if="!store.error" class="text-sm text-slate-600">Loading…</p>
      </main>
    </div>
  </FrappeUIProvider>
</template>
