import { defineConfig } from 'vite';
import { dirname, resolve } from 'path';
import { fileURLToPath } from 'url';
import tailwindcss from '@tailwindcss/vite';

const __dirname = dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  plugins: [
    tailwindcss(),
  ],
  base: '/static/dist/',
  build: {
    manifest: 'manifest.json',
    outDir: resolve(__dirname, 'static/dist'),
    rollupOptions: {
      input: {
        main: resolve(__dirname, 'frontend/src/js/main.js'),
      },
      output: {
        entryFileNames: 'assets/[name]-[hash].js',
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash].[ext]',
      },
    },
    emptyOutDir: false,
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    origin: 'http://localhost:5173',
    cors: true,
  },
});
