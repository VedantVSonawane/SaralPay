// Calls the SaralPay app on Frappe. The signed-in session and its roles decide what is allowed.
const base = '/api/method/saralpay.api.'
const address = (method) => (method.includes('.') ? `/api/method/saralpay.${method}` : base + method)

function messageFrom(body, status) {
  try {
    const messages = JSON.parse(body._server_messages).map((m) => JSON.parse(m).message)
    const plain = new DOMParser().parseFromString(messages.join(' '), 'text/html').body.textContent
    if (plain) return plain
  } catch {
    // no message from the server, so use a general one below
  }
  if (status === 401) return 'You are signed out. Refresh the page to sign in.'
  if (status === 403) return 'Your role does not allow this, or you are signed out. Refresh the page to check.'
  return `SaralPay had an unexpected problem (code ${status}), so nothing was changed. Try again, and if it happens again tell whoever runs SaralPay.`
}

// A request that never ends would leave someone waiting without knowing whether their change was saved
const limit = { call: 30_000, download: 120_000 }
const noAnswer = (error) =>
  new Error(
    error.name === 'TimeoutError'
      ? 'SaralPay took too long to answer. Refresh the page to see whether your change was saved.'
      : 'Cannot reach SaralPay. Check that it is running.',
  )

export async function call(method, args = {}) {
  let response, body
  try {
    response = await fetch(address(method), {
      signal: AbortSignal.timeout(method.startsWith('imports.') ? limit.download : limit.call),
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        'X-Frappe-CSRF-Token': window.csrf_token,
      },
      body: JSON.stringify(args),
    })
    body = JSON.parse((await response.text()) || '{}')
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw noAnswer(error)
    body = {}
  }
  if (!response.ok) throw new Error(messageFrom(body, response.status))
  return body.message
}

async function download(method, month, name) {
  let response, file
  try {
    response = await fetch(`${address(method)}?month=${month}`, {
      headers: { Accept: 'application/json' },
      signal: AbortSignal.timeout(limit.download),
    })
    file = await response.blob()
  } catch (error) {
    throw noAnswer(error)
  }
  if (!response.ok) throw new Error(messageFrom(JSON.parse((await file.text()) || '{}'), response.status))
  const link = document.createElement('a')
  link.href = URL.createObjectURL(file)
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}

export const downloadFiles = (month) => download('files', month, `saralpay-${month}.zip`)
export const downloadTds = (month) => download('tds_file', month, `form-138-worksheet-${month}.xls`)
export const downloadBankList = (month) => download('bank_file', month, `bank-payments-${month}.xls`)

export const downloadTemplate = () => download('imports.template', '', 'saralpay-employees.xlsx')

export async function signOut() {
  await fetch('/api/method/logout', {
    method: 'POST',
    headers: { 'X-Frappe-CSRF-Token': window.csrf_token },
    signal: AbortSignal.timeout(limit.call),
  }).catch(() => {}) // the sign-in page shows whether it worked
  window.location.href = '/login?redirect-to=/saralpay'
}
