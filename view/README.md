# Arranger View

A read-only Vue dashboard for the Arranger catalog, operation journal, statistics
and findings. It uses the [Arranger API](../api/README.md) at `/api/v1`.

## Run locally

Start the API with a populated PostgreSQL database. In a separate terminal,
run these commands from the repository root with Node.js 24 and npm.

```sh
cd view
npm ci
npm run dev
```

Open [Arranger View](http://127.0.0.1:5173/). Vite proxies `/api` to
`http://127.0.0.1:8000`. Set `ARRANGER_API_PORT` when the API listens on a
different local port, for example `ARRANGER_API_PORT=8080 npm run dev`.

## Explore the layered example

With [the layered project](../examples/layered_project.py) loaded into the API,
use the following pages to inspect the configuration and operations.

- [Catalog](http://127.0.0.1:5173/catalog?tab=stacks) lists both Terraform stacks.
- [kubernetes-app](http://127.0.0.1:5173/tenant/example/stacks/kubernetes-app?scope=all)
  links to `kind-cluster` under **Depends on**. Follow **Used by** to navigate back.
  Choose **All** in the operations panel to include Terraform synthesis.
- Open [web in preview](http://127.0.0.1:5173/env/preview/services/web)
  and [web in review](http://127.0.0.1:5173/env/review/services/web) to compare
  the two environments.
- [Journal](http://127.0.0.1:5173/operations) and
  [Statistics](http://127.0.0.1:5173/stats) count Terraform `synth` and
  Kubernetes `generate` as read-only operations. Neither deploys infrastructure.

When the API reports `k8s_snapshots: false`, the catalog shows **Configured**
placements from PostgreSQL. Live deployment information requires Kubernetes
snapshots. GitLab, SSO and an S3 bucket are optional.

## Test and build

```sh
npm test
npm run build
```

Serve the contents of `dist/` at the site root. Proxy `/api/` to the API and
return `index.html` for client-side routes such as `/catalog` and `/env/preview`.
Protect both the UI and API at the reverse proxy before sharing private data.

The browser loads `/config.js` before the application. To override public settings
without rebuilding, serve a file like this one in place of `dist/config.js`.

```js
window.__ARRANGER_VIEW__ = {
  arrangerRepo: "https://github.com/simplolab/arranger",
  refreshSeconds: 30,
  syncStaleMinutes: 1440,
};
```

Anyone with access to the page can read these settings. Keep database and
integration credentials on the server.
