import preset from 'frappe-ui/tailwind'
import colors from 'tailwindcss/colors'

export default {
  presets: [preset],
  content: ['./index.html', './src/**/*.{vue,js}', './node_modules/frappe-ui/src/**/*.{vue,js,ts}'],
  // Frappe's preset replaces Tailwind's palette and leaves slate out
  theme: { extend: { colors: { slate: colors.slate } } },
}
