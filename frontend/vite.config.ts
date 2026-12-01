import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import path from "node:path"
import { fileURLToPath } from "node:url"
import { defineConfig } from "vite"

const rootDirectory = path.dirname(fileURLToPath(import.meta.url))
const port = Number(process.env.PORT ?? 8443)

export default defineConfig(({ mode }) => {
  const isAdminPreview = mode === "admin-preview"

  return {
    base: isAdminPreview ? "/admin-preview/" : "/app/",
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        "@": path.resolve(rootDirectory, "src"),
      },
    },
    server: {
      host: "0.0.0.0",
      port,
      strictPort: true,
    },
    preview: {
      host: "0.0.0.0",
      port,
    },
    ...(isAdminPreview
      ? {
          build: {
            outDir: "dist-admin-preview",
            rollupOptions: {
              input: path.resolve(rootDirectory, "admin-preview.html"),
            },
          },
        }
      : {}),
  }
})
