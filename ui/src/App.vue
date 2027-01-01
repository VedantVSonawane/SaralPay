<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Button } from 'frappe-ui'
import DecodeText from './motion/DecodeText.vue'
import ToastStack from './motion/ToastStack.vue'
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
import { switchTheme, theme } from './theme'

const views = { Dashboard, 'Set up': Onboarding, Attendance, 'Pay run': PayRun, Payslips, 'Final settlement': Settlement, Registers, 'Salary check': Salary, People, 'My profile': Profile }
const shown = computed(() => Object.keys(views).filter((name) => name !== 'People' || isAdmin.value))
// The page is in the address, so Refresh and Back keep your place
const slug = (name) => name.toLowerCase().replace(/ /g, '-')
const fromAddress = () => Object.keys(views).find((name) => slug(name) === location.hash.slice(1)) ?? 'Dashboard'
const page = ref(fromAddress())
const menu = ref(false)
function open(name) {
  menu.value = false
  if (name !== page.value) location.hash = slug(name)
}
const follow = () => {
  page.value = fromAddress()
  window.scrollTo(0, 0)
}
watch(page, (name) => (document.title = `${name} · SaralPay`), { immediate: true })

// While another month loads, the page keeps its height instead of jumping up and back down
const body = ref(null)
const height = ref(0)
watch(() => store.ready, (ready) => {
  if (!ready) height.value = body.value?.offsetHeight ?? 0
  else nextTick(() => (height.value = 0))
}, { flush: 'pre' })

const warn = (event) => unsaved.value && event.preventDefault()
onMounted(() => {
  window.addEventListener('beforeunload', warn)
  window.addEventListener('hashchange', follow)
  load()
})
onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', warn)
  window.removeEventListener('hashchange', follow)
})
</script>

<template>
  <div class="min-h-screen md:flex">
    <nav class="bg-gradient-to-b from-[#0F172A] to-[#14213F] p-3 md:sticky md:top-0 md:h-screen md:w-56 md:shrink-0 md:overflow-y-auto" aria-label="Main">
      <div class="flex min-h-full flex-col gap-1">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2 px-2 py-1 text-lg font-bold text-white">
            <img :src="'/assets/saralpay/logo.svg'" alt="" width="24" height="24" />SaralPay
          </div>
          <button class="rounded-lg px-3 py-2 text-sm text-[#CBD5E1] md:hidden" :aria-expanded="menu" aria-controls="pages" @click="menu = !menu">
            {{ menu ? 'Close' : 'Menu' }}
          </button>
        </div>
        <div id="pages" class="flex-1 flex-col gap-1 md:flex" :class="menu ? 'flex' : 'hidden'">
          <button
            v-for="name in shown"
            :key="name"
            class="nav-item"
            :class="page === name && '!bg-accent !text-white'"
            :aria-current="page === name ? 'page' : undefined"
            @click="open(name)"
          >
            {{ name }}
          </button>
          <div class="mt-3 border-t border-white/10 pt-3 md:mt-auto">
            <button class="nav-item flex items-center gap-2" role="switch" :aria-checked="theme === 'dark'" @click="switchTheme">
              <svg class="size-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path v-if="theme === 'dark'" d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
                <template v-else><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19m0-14-1.4 1.4M6.4 17.6 5 19" /></template>
              </svg>
              Dark mode
            </button>
            <div v-if="store.state" class="px-3 pt-2 text-sm text-[#CBD5E1]">
              <div class="truncate" :title="store.state.user.name">{{ store.state.user.name }}</div>
              <button class="link py-1 hover:text-white" @click="signOut">Sign out</button>
            </div>
          </div>
        </div>
      </div>
    </nav>
    <main class="min-w-0 flex-1 p-4 md:p-6">
      <h1 class="text-2xl font-semibold"><DecodeText :text="page" /></h1>
      <p v-if="page === 'Dashboard' || page === 'Pay run'" class="mt-1 text-sm text-muted">
        Not for real payroll yet: no accountant has checked the legal rules.
      </p>
      <div v-if="store.error" role="alert" class="note note-fix mt-3 flex flex-wrap items-center gap-3">
        <span>{{ store.error }}</span>
        <Button label="Reload saved data" @click="load" />
      </div>
      <div ref="body" class="mt-4" :style="{ minHeight: height ? `${height}px` : undefined }">
        <div v-if="store.ready" :key="page" class="page"><component :is="views[page]" @go="open" /></div>
        <p v-else-if="!store.error" class="text-sm text-muted" aria-live="polite">Loading…</p>
      </div>
    </main>
    <ToastStack />
  </div>
</template>

<style>
.nav-item { @apply w-full whitespace-nowrap rounded-lg px-3 py-2 text-left text-sm text-[#CBD5E1] hover:bg-white/10; }
</style>
