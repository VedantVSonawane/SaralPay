import { createApp } from 'vue'
import App from './App.vue'
import { call } from './api'
import './index.css'

// Unexpected errors go to the server's error log, so the admin hears about them. Each is sent once.
const sent = new Set()
function report(error) {
  const message = String(error?.message ?? error)
  if (sent.has(message) || sent.size >= 5) return
  sent.add(message)
  call('report_screen_error', { message, details: String(error?.stack ?? '') }).catch(() => {})
}
window.addEventListener('error', (event) => report(event.error ?? event.message))
window.addEventListener('unhandledrejection', (event) => report(event.reason))

const app = createApp(App)
app.config.errorHandler = (error) => {
  console.error(error)
  report(error)
}
app.mount('#app')
