// What a link to a page shows when it is pasted into a text, Slack, Facebook
// or X (plan 07): the Open Graph tags and X's card tag, all pointing at the
// one share image the refresh publishes beside the data: Mount St. Helens'
// (MOUNTAIN_ID) on every page until each mountain has its own (plan 08, left out). BaseLayout.astro
// writes them into every page's <head>.

import { MOUNTAIN_ID } from "./groundSettings";
import { dataUrl } from "./pageText";
import { SITE_URL } from "./settings";
import { SHARE_IMAGE } from "./shareImageSettings";

export const LINK_PREVIEW_KEY = {
  TITLE: "og:title",
  DESCRIPTION: "og:description",
  URL: "og:url",
  TYPE: "og:type",
  SITE_NAME: "og:site_name",
  IMAGE: "og:image",
  IMAGE_WIDTH: "og:image:width",
  IMAGE_HEIGHT: "og:image:height",
  IMAGE_TYPE: "og:image:type",
  IMAGE_ALT: "og:image:alt",
  TWITTER_CARD: "twitter:card",
} as const;
type LinkPreviewKey = (typeof LINK_PREVIEW_KEY)[keyof typeof LINK_PREVIEW_KEY];

// Open Graph readers look for property="og:...", X's for name="twitter:...".
const ATTRIBUTE = { PROPERTY: "property", NAME: "name" } as const;
type Attribute = (typeof ATTRIBUTE)[keyof typeof ATTRIBUTE];

const OG_TYPE_WEBSITE = "website";
const TWITTER_CARD_LARGE_IMAGE = "summary_large_image";

export interface LinkPreviewTag {
  attribute: Attribute;
  key: LinkPreviewKey;
  content: string;
}

export interface LinkPreviewPage {
  title: string;
  description: string;
  // The page's path under the site, as its canonical address uses it.
  path: string;
  // The name of the site the page is on: its mountain's title (mountainWords.ts).
  siteName: string;
}

export function linkPreviewTags(page: LinkPreviewPage): LinkPreviewTag[] {
  const openGraph = (key: LinkPreviewKey, content: string): LinkPreviewTag => ({
    attribute: ATTRIBUTE.PROPERTY,
    key,
    content,
  });
  return [
    openGraph(LINK_PREVIEW_KEY.TITLE, page.title),
    openGraph(LINK_PREVIEW_KEY.DESCRIPTION, page.description),
    openGraph(LINK_PREVIEW_KEY.URL, `${SITE_URL}/${page.path}`),
    openGraph(LINK_PREVIEW_KEY.TYPE, OG_TYPE_WEBSITE),
    openGraph(LINK_PREVIEW_KEY.SITE_NAME, page.siteName),
    openGraph(LINK_PREVIEW_KEY.IMAGE, dataUrl(SITE_URL, MOUNTAIN_ID, SHARE_IMAGE.FILE)),
    openGraph(LINK_PREVIEW_KEY.IMAGE_WIDTH, String(SHARE_IMAGE.WIDTH)),
    openGraph(LINK_PREVIEW_KEY.IMAGE_HEIGHT, String(SHARE_IMAGE.HEIGHT)),
    openGraph(LINK_PREVIEW_KEY.IMAGE_TYPE, SHARE_IMAGE.TYPE),
    openGraph(LINK_PREVIEW_KEY.IMAGE_ALT, SHARE_IMAGE.ALT),
    {
      attribute: ATTRIBUTE.NAME,
      key: LINK_PREVIEW_KEY.TWITTER_CARD,
      content: TWITTER_CARD_LARGE_IMAGE,
    },
  ];
}
