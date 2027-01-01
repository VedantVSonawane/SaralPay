import { nextTick, ref } from 'vue'

export const calm = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches
const root = document.documentElement
export const theme = ref(root.dataset.theme || 'light') // the page sets it before anything is drawn

export function switchTheme(event) {
  const next = theme.value === 'dark' ? 'light' : 'dark'
  const apply = () => {
    theme.value = root.dataset.theme = next
    try {
      localStorage.setItem('saralpay-theme', next)
    } catch {
      // private windows may refuse; the choice then lasts until the page closes
    }
    return nextTick()
  }
  if (!document.startViewTransition || calm()) return apply()
  const box = event.currentTarget.getBoundingClientRect()
  const [x, y] = [box.left + box.width / 2, box.top + box.height / 2]
  const reach = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))
  root.style.setProperty('--ink-x', `${x}px`)
  root.style.setProperty('--ink-y', `${y}px`)
  root.style.setProperty('--ink-full', `${reach * 2.9}px`) // the blot's narrowest part must still cover the far corner
  document.startViewTransition(apply)
}
