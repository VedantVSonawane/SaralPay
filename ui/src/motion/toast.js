import { reactive } from 'vue'

export const toasts = reactive([])
let next = 0
const add = (kind) => (message) => {
  toasts.push({ id: ++next, kind, message: String(message), left: kind === 'error' ? 10 : 5 }) // seconds
  if (toasts.length > 6) toasts.shift()
}
export const toast = { success: add('success'), error: add('error') }
