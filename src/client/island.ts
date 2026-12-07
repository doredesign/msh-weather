// Reads a JSON island the build wrote into the page (JsonIsland.astro): the
// values are the site's own config, worked out at build time, so the shape is
// the type the page wrote it as, which the caller names.

import { byId } from "./dom";

const read = new Map<string, unknown>();

export function readIsland(id: string): unknown {
  if (!read.has(id)) {
    const json = byId(id).dataset["json"];
    if (json === undefined) throw new Error(`The page's #${id} holds no JSON`);
    read.set(id, JSON.parse(json));
  }
  return read.get(id);
}
