import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { unlinkSync, existsSync } from 'node:fs'
import { resolve } from 'node:path'

let outputDirectory

export default defineConfig({
  plugins: [react(), {
    name: 'private-offers',
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        if (request.url?.split('?')[0] === '/scan_results.json') { response.statusCode = 404; response.end(); return }
        next()
      })
    },
    configResolved(config) { outputDirectory = resolve(config.root, config.build.outDir) },
    closeBundle() { const file = resolve(outputDirectory, 'scan_results.json'); if (existsSync(file)) unlinkSync(file) },
  }],
  server: {
    proxy: {
      '/api': 'http://localhost:5001',
    },
  },
})
