import { execFileSync } from "node:child_process";
import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import tailwindcss from "@tailwindcss/vite";

function git(...args) {
  try {
    return execFileSync("git", args, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
  } catch {
    return "unknown";
  }
}

process.env.VITE_GIT_SHA = git("rev-parse", "HEAD");
// The release number is the tag, nothing in the repo holds it: `v0.4.1` on the
// tagged commit, `v0.4.1-3-gabc1234` past it. Shown without the `v`.
process.env.VITE_APP_VERSION = git("describe", "--tags", "--match", "v[0-9]*").replace(/^v/, "");
// creatordate is the tagger date of an annotated tag, the commit date of a lightweight one.
const releaseTag = git("describe", "--tags", "--abbrev=0", "--match", "v[0-9]*");
process.env.VITE_APP_VERSION_DATE =
  releaseTag === "unknown"
    ? "unknown"
    : git("for-each-ref", "--format=%(creatordate:short)", `refs/tags/${releaseTag}`);

export default defineConfig({
  plugins: [vue(), tailwindcss()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:" + (Number(process.env.ARRANGER_API_PORT) || 8000),
        changeOrigin: true,
      },
    },
  },
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
});
