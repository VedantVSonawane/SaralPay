import preset from 'frappe-ui/tailwind'

const named = (...names) => Object.fromEntries(names.map((name) => [name, `var(--${name})`]))
export default {
  presets: [preset],
  content: ['./index.html', './src/**/*.{vue,js}', './node_modules/frappe-ui/src/**/*.{vue,js,ts}'],
  theme: {
    extend: {
      // Defined in src/index.css, once for light and once for dark
      colors: named('page', 'panel', 'soft', 'line', 'fg', 'muted', 'accent', 'accent-ink', 'bad', 'bad-soft', 'check', 'check-soft', 'good'),
      // Small text is never thin, and nothing is under 13px
      fontSize: {
        '2xs': ['13px', { lineHeight: '1.35', fontWeight: '500' }],
        xs: ['13px', { lineHeight: '1.4', fontWeight: '500' }],
        sm: ['14px', { lineHeight: '1.5', fontWeight: '450' }],
        base: ['14px', { lineHeight: '1.3', fontWeight: '450' }],
      },
    },
  },
}
