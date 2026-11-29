import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import path from "node:path";

// The shell is built into the app's public folder and served by Frappe at /assets/abenext_studio/studio/.
// www/studio.py reads the manifest to load the hashed files, so the HTML entry stays server-rendered and authenticated.
export default defineConfig({
	// Absolute /assets/... URLs are served by Frappe, not bundled by Vite.
	plugins: [vue({ template: { transformAssetUrls: { includeAbsolute: false } } })],
	base: "/assets/abenext_studio/studio/",
	resolve: { alias: { "@": path.resolve(__dirname, "src") } },
	build: {
		outDir: path.resolve(__dirname, "../abenext_studio/public/studio"),
		emptyOutDir: true,
		manifest: true,
		target: "es2020",
		rollupOptions: { input: path.resolve(__dirname, "src/main.js") },
	},
	server: {
		port: 8080,
		proxy: { "^/(app|api|assets|files|login|studio)": "http://127.0.0.1:8000" },
	},
	test: { environment: "jsdom", include: ["tests/**/*.test.js"] },
});
