import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from "@tailwindcss/vite";
import tsconfigPaths from "vite-tsconfig-paths";

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss(), tsconfigPaths()],
  server: {
    host: '0.0.0.0',
    port: 3000,
    allowedHosts: ['itbd-autohub.eastus.cloudapp.azure.com', 'autohub.itbd.dev'],
    proxy: {
      '/api': {
        target: 'http://agent-authentication:4000',
        changeOrigin: true,
        secure: false,
      }
    }
  }
})
