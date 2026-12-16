import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // El gateway solo acepta este origen (CORS), así que el puerto es fijo.
  server: { port: 5173, strictPort: true },
});
