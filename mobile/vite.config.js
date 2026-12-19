import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// photos and JSON data are read from the desktop project (../assets, ../img, ../data),
// so the dev server must be allowed to serve files one level above mobile/
const projectRoot = fileURLToPath(new URL('..', import.meta.url))

export default defineConfig({
  plugins: [vue()],
  server: {
    fs: { allow: [projectRoot] }
  }
})
