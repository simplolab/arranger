import { cleanImageTags, isGitShaTag, isSemverTag } from "./gitlabRef.js";

/** A moving tag. It names whatever was pushed last, not this build. */
const FLOATING_TAGS = new Set(["latest", "undefined"]);

/** Tags worth showing: versions first, then git shas, then the rest in snapshot order. `latest` is left out. */
export function standTagList(tags) {
  const all = cleanImageTags(tags).filter((tag) => !FLOATING_TAGS.has(tag.toLowerCase()));
  return [
    ...all.filter(isSemverTag),
    ...all.filter((tag) => !isSemverTag(tag) && isGitShaTag(tag)),
    ...all.filter((tag) => !isSemverTag(tag) && !isGitShaTag(tag)),
  ];
}

/**
 * One pill and the rest. The pill is the version, else the git sha, else the
 * first tag. That is the order the stand list has always used.
 */
export function standTagFold(tags) {
  const all = standTagList(tags);
  const primary = all.find(isSemverTag) || all.find(isGitShaTag) || all[0] || null;
  return { primary, rest: primary ? all.filter((tag) => tag !== primary) : [] };
}

/**
 * One line per image name on this stand. The snapshot stores one tag list
 * for the service, so the pills sit on the first name (the image this stand
 * runs).
 */
export function standImageLines(images, tags) {
  const names = [];
  for (const name of Array.isArray(images) ? images : []) {
    if (typeof name === "string" && name && !names.includes(name)) names.push(name);
  }
  const fold = standTagFold(tags);
  if (!names.length) {
    if (!fold.primary) return [];
    return [{ name: "", ...fold }];
  }
  return names.map((name, index) =>
    index === 0 ? { name, ...fold } : { name, primary: null, rest: [] }
  );
}
