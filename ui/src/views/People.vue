<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { Badge, Button, FormControl } from 'frappe-ui'
import { toast } from '../motion/toast'
import { call } from '../api'
import { load, store } from '../store'

const accounts = ref(null)
const error = ref('')
const busy = ref(false)
const choices = ['Accountant', 'Admin']
const blank = { full_name: '', email: '', access: 'Accountant' }
const invited = reactive({ ...blank })
const chosen = reactive({}) // the access picked for each person, before it is saved
const emailOff = computed(() => store.state.system?.email_off)
const sent = (to) => (emailOff.value ? `Link for ${to} is in the test inbox` : `Link sent to ${to}`)
const waiting = computed(() => accounts.value?.filter((a) => a.enabled && !a.access) ?? [])
const others = computed(() => accounts.value?.filter((a) => !a.enabled || a.access) ?? [])

async function run(method, args, done) {
  busy.value = true
  error.value = ''
  try {
    accounts.value = await call(method, args)
    for (const a of accounts.value) chosen[a.id] = a.access || 'Accountant'
    if (done) {
      toast.success(done)
      load() // the dashboard counts people who are waiting
    }
    return true
  } catch (e) {
    error.value = e.message
    return false
  } finally {
    busy.value = false
  }
}
onMounted(() => run('people.accounts'))

async function invite() {
  if (await run('people.invite', { ...invited }, sent(invited.email))) Object.assign(invited, blank)
}
const give = (a) => run('people.set_access', { user: a.id, access: chosen[a.id] }, `${a.name} is now an ${chosen[a.id].toLowerCase()}`)
const sendLink = (a) => run('people.send_link', { user: a.id }, sent(a.email))
const turn = (a, enabled) => run('people.set_enabled', { user: a.id, enabled }, `${a.name}’s account is ${enabled ? 'on' : 'off'}`)
</script>

<template>
  <p v-if="error" role="alert" class="note note-fix mb-3">{{ error }}</p>
  <p v-if="emailOff" class="note note-check mb-3">
    <strong>Email is not connected.</strong> Invitations, password links and sign-in codes go to a test inbox on the computer
    running SaralPay, so nobody receives them. Whoever runs SaralPay can connect a mailbox with <code>deploy/mail.ps1</code>.
  </p>
  <p v-else-if="store.state.system?.emails_failed" class="note note-check mb-3">
    <strong>Check:</strong> {{ store.state.system.emails_failed }} {{ store.state.system.emails_failed === 1 ? 'email' : 'emails' }}
    could not be sent in the past 7 days. Ask whoever runs SaralPay to check the mail settings.
  </p>
  <section v-if="waiting.length" class="card mb-4">
    <h2 class="font-semibold">Waiting for approval</h2>
    <p class="mb-2 text-sm text-muted">They signed up themselves. Approve only people you know: they will see salaries.</p>
    <div v-for="a in waiting" :key="a.id" class="flex flex-wrap items-center gap-3 border-t border-line py-3 text-sm">
      <div class="min-w-48 flex-1">
        {{ a.name }}
        <p class="text-xs text-muted">{{ a.email }}{{ a.confirmed ? '' : ' (email not confirmed yet)' }}</p>
      </div>
      <FormControl v-model="chosen[a.id]" type="select" class="w-36" :options="choices" :aria-label="`Access for ${a.name}`" />
      <Button class="brand" variant="solid" label="Approve" :disabled="busy" @click="give(a)" />
      <Button v-if="!a.confirmed" label="Send link again" :disabled="busy" @click="sendLink(a)" />
      <Button label="Refuse" :disabled="busy" @click="turn(a, false)" />
    </div>
  </section>
  <section class="card mb-4">
    <h2 class="font-semibold">Invite someone</h2>
    <p class="mb-3 text-sm text-muted">
      They get an email with a link to set a password. Accountants can do everything except approve and pay, download the bank
      list and tax worksheet, open the employee register, and manage people.
    </p>
    <form class="flex flex-wrap items-end gap-3" @submit.prevent="invite">
      <FormControl v-model="invited.full_name" label="Name" required />
      <FormControl v-model="invited.email" type="email" label="Email" required />
      <FormControl v-model="invited.access" type="select" class="w-36" :options="choices" label="Access" />
      <Button type="submit" class="brand" variant="solid" label="Send invitation" :disabled="busy" />
    </form>
  </section>
  <section v-if="accounts" class="card">
    <h2 class="mb-2 font-semibold">Accounts</h2>
    <div v-for="a in others" :key="a.id" class="flex flex-wrap items-center gap-3 border-t border-line py-3 text-sm">
      <div class="min-w-48 flex-1">
        {{ a.name }} <Badge v-if="!a.enabled" theme="gray" label="Off" />
        <p class="text-xs text-muted">
          {{ a.email }}. {{ a.last_active ? `Last active ${a.last_active}` : a.confirmed ? 'Has not signed in yet' : 'Has not set a password yet' }}
        </p>
      </div>
      <span v-if="a.id === store.state.user.email" class="text-muted">You ({{ a.access }})</span>
      <template v-else>
        <template v-if="a.enabled">
          <FormControl v-model="chosen[a.id]" type="select" class="w-36" :options="choices" :aria-label="`Access for ${a.name}`" />
          <Button label="Change access" :disabled="busy || chosen[a.id] === a.access" @click="give(a)" />
        </template>
        <Button v-if="a.enabled && !a.confirmed" label="Send again" :disabled="busy" @click="sendLink(a)" />
        <Button :label="a.enabled ? 'Turn off' : 'Turn on'" :disabled="busy" @click="turn(a, !a.enabled)" />
      </template>
    </div>
  </section>
</template>
