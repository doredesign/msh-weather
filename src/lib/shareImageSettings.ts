// The share image's settings (plan 07), in a module of their own because
// settings.ts is at its length limit. The share image is the picture a link
// to the site shows: the 3D view from a fixed angle, made each refresh by
// scripts/share-image.mjs and published beside the data, at the size Open
// Graph previews use.
export const SHARE_IMAGE = {
  FILE: "share.jpg",
  // The page the image is a screenshot of, linked from nowhere.
  PATH: "share/",
  // JPEG quality, 0 to 100, for scripts/share-image.mjs.
  QUALITY: 85,
  TYPE: "image/jpeg",
  WIDTH: 1200,
  HEIGHT: 630,
  // What the page signals on <html data-share> once it is drawn, or has failed.
  STATE_ATTRIBUTE: "data-share",
  READY: "ready",
  FAILED: "failed",
  ERROR_ATTRIBUTE: "data-share-error",
  ALT: "Mount St. Helens in 3D from recent satellite passes, with the snow estimate at Marble Mountain Sno-Park",
} as const;
