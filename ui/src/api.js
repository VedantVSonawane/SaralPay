// Calls the SaralPay app on Frappe. The signed-in session and its roles decide what is allowed.
const base = '/api/method/saralpay.api.'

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
  return 'SaralPay could not finish that. Try again.'
}

export async function call(method, args = {}) {
  let response
  try {
    response = await fetch(base + method, {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        'X-Frappe-CSRF-Token': window.csrf_token,
      },
      body: JSON.stringify(args),
    })
  } catch {
    throw new Error('Cannot reach SaralPay. Check that it is running.')
  }
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(messageFrom(body, response.status))
  return body.message
}

async function download(method, month, name) {
  const response = await fetch(`${base}${method}?month=${month}`, { headers: { Accept: 'application/json' } })
  if (!response.ok) throw new Error(messageFrom(await response.json().catch(() => ({})), response.status))
  const link = document.createElement('a')
  link.href = URL.createObjectURL(await response.blob())
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}

export const downloadFiles = (month) => download('files', month, `saralpay-${month}.zip`)
export const downloadTds = (month) => download('tds_file', month, `form-138-worksheet-${month}.xls`)
export const downloadBankList = (month) => download('bank_file', month, `bank-payments-${month}.xls`)

export async function signOut() {
  await fetch('/api/method/logout', { method: 'POST', headers: { 'X-Frappe-CSRF-Token': window.csrf_token } })
  window.location.href = '/login?redirect-to=/saralpay'
}
