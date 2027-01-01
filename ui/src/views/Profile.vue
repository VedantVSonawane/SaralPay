<script setup>
import { onMounted, reactive, ref } from 'vue'
import { Button, FormControl } from 'frappe-ui'
import { toast } from '../motion/toast'
import { call } from '../api'
import { load } from '../store'

const me = ref(null)
const name = ref('')
const error = ref('')
const busy = ref(false)
const password = reactive({ old: '', new: '', again: '' })

async function run(method, args, done) {
  busy.value = true
  error.value = ''
  try {
    const answer = await call(method, args)
    if (answer?.email) { // changing a password answers with something else
      me.value = answer
      name.value = answer.name
    }
    if (done) toast.success(done)
    return true
  } catch (e) {
    error.value = e.message
    return false
  } finally {
    busy.value = false
  }
}
onMounted(() => run('people.profile'))

async function saveName() {
  if (await run('people.save_name', { name: name.value }, 'Name saved')) load()
}
async function changePassword() {
  if (password.new !== password.again) {
    error.value = 'The two new passwords are different.'
    return
  }
  // Changing the password starts a new session, so the page has to load again
  if (await run('people.change_password', { old: password.old, new: password.new })) window.location.reload()
}
</script>

<template>
  <p v-if="error" role="alert" class="note note-fix mb-3">{{ error }}</p>
  <template v-if="me">
    <section class="card mb-4">
      <h2 class="mb-3 font-semibold">About you</h2>
      <form class="flex flex-wrap items-end gap-3" @submit.prevent="saveName">
        <FormControl v-model="name" label="Name" autocomplete="name" required />
        <Button type="submit" label="Save name" :disabled="busy || name === me.name" />
      </form>
      <p class="mt-3 text-sm text-muted">{{ me.email }}. Access: {{ me.access.toLowerCase() }}.</p>
    </section>
    <section class="card mb-4">
      <h2 class="mb-3 font-semibold">Password</h2>
      <form class="flex flex-wrap items-end gap-3" @submit.prevent="changePassword">
        <FormControl v-model="password.old" type="password" label="Current password" autocomplete="current-password" required />
        <FormControl v-model="password.new" type="password" label="New password" autocomplete="new-password" required />
        <FormControl v-model="password.again" type="password" label="New password again" autocomplete="new-password" required />
        <Button type="submit" label="Change password" :disabled="busy" />
      </form>
      <p class="mt-3 text-sm text-muted">This also signs you out on every other device.</p>
    </section>
    <section class="card">
      <h2 class="mb-2 font-semibold">Signing in</h2>
      <p class="mb-3 text-sm text-muted">
        {{ me.two_step ? 'Two-step sign-in is on: each time you sign in, we email you a code.' : 'Two-step sign-in is off. Ask whoever runs SaralPay to turn it on.' }}
        {{ me.other_devices ? `You are also signed in on ${me.other_devices} other ${me.other_devices === 1 ? 'device' : 'devices'}.` : 'You are not signed in anywhere else.' }}
      </p>
      <Button v-if="me.other_devices" label="Sign out other devices" :disabled="busy" @click="run('people.sign_out_others', {}, 'Signed out everywhere else')" />
    </section>
  </template>
</template>
