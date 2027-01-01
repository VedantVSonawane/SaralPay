import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import frappeui from 'frappe-ui/vite'

export default defineConfig({
  plugins: [
    frappeui({ lucideIcons: true, frappeProxy: false, jinjaBootData: false, buildConfig: false }),
    vue(),
  ],
  optimizeDeps: { exclude: ['frappe-ui'], include: ['feather-icons'] },
  // Frappe serves the built files from here, and reads their names from the manifest
  base: '/assets/saralpay/ui/',
  build: { manifest: true },
})
