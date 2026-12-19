function isBuild(op) {
  return String(op?.event_type || "").split(".")[0] === "build";
}

function imageName(op) {
  const name = op?.payload?.image_name || op?.payload?.image;
  return typeof name === "string" ? name.trim() : "";
}

/** ECR name the build actually pushed, when the finish payload kept it. */
function pushedImageName(op) {
  const name = op?.payload?.result?.image_name;
  return typeof name === "string" ? name.trim() : "";
}

function catalogImages(service) {
  const images = new Set();
  for (const name of Array.isArray(service?.image_names) ? service.image_names : []) {
    if (typeof name === "string" && name.trim()) images.add(name.trim());
  }
  return images;
}

/**
 * Builds of this service's catalog images, in the order given.
 *
 * A build is often journaled under the service that was asked for
 * (`payload.image_name`) while the image it pushed is `payload.result.image_name`.
 * Those pushed builds are the ones the service runs. Builds recorded under
 * this service's own name stay only when the catalog image has no build here.
 * No catalog images: the feed is unchanged.
 *
 * @param {Array<object>} builds
 * @param {Iterable<string>} imageNames
 */
export function preferCatalogImageBuilds(builds, imageNames) {
  const rows = builds || [];
  const images = new Set();
  for (const name of imageNames || []) {
    if (typeof name === "string" && name.trim()) images.add(name.trim());
  }
  if (!images.size) return rows;
  const matched = rows.filter((op) => images.has(imageName(op)) || images.has(pushedImageName(op)));
  return matched.length ? matched : rows;
}

function newer(candidate, current) {
  if (!candidate) return current;
  if (!current) return candidate;
  return Date.parse(candidate.occurred_at) > Date.parse(current.occurred_at) ? candidate : current;
}

/**
 * Newest build in `builds` for each catalog service.
 *
 * A build is journaled under the service that was asked for
 * (`payload.image_name`), which is often not the Docker image
 * (`image_names`, or `payload.result.image_name`). Every service that
 * catalogs one image shares the newest of those builds. A build of a
 * different image does not replace it. When that image has no build in the
 * feed, a build that names the service is used instead.
 *
 * @param {Array<{name: string, image_names?: string[]}>} services
 * @param {Array<object>} builds newest or oldest; the clock decides
 * @returns {Map<string, object>}
 */
export function lastBuildByService(services, builds) {
  const known = new Set();
  const imagesOf = new Map();
  const servicesOfImage = new Map();
  for (const service of services || []) {
    if (!service?.name) continue;
    known.add(service.name);
    const images = catalogImages(service);
    imagesOf.set(service.name, images);
    for (const image of images) {
      if (!servicesOfImage.has(image)) servicesOfImage.set(image, new Set());
      servicesOfImage.get(image).add(service.name);
    }
  }

  const byImage = new Map();
  const byService = new Map();
  for (const op of builds || []) {
    if (!isBuild(op)) continue;
    const at = Date.parse(op.occurred_at);
    if (!Number.isFinite(at)) continue;
    const recorded = imageName(op);
    const pushed = pushedImageName(op);
    const hit = new Set();
    for (const name of [recorded, pushed]) {
      if (!name) continue;
      if (servicesOfImage.has(name)) hit.add(name);
      for (const image of imagesOf.get(name) || []) hit.add(image);
    }
    for (const image of hit) byImage.set(image, newer(op, byImage.get(image)));

    const named = new Set();
    for (const name of op.payload?.services || []) {
      if (known.has(name)) named.add(name);
    }
    for (const row of op.payload?.manifest_state_records || []) {
      if (row?.service && known.has(row.service)) named.add(row.service);
    }
    if (recorded && known.has(recorded)) named.add(recorded);
    for (const name of named) byService.set(name, newer(op, byService.get(name)));
  }

  const latest = new Map();
  for (const name of known) {
    let chosen = null;
    for (const image of imagesOf.get(name)) {
      chosen = newer(byImage.get(image), chosen);
    }
    if (!chosen) chosen = byService.get(name) || null;
    if (chosen) latest.set(name, chosen);
  }
  return latest;
}
