import { describe, expect, it } from "vitest";

import { LINK_PREVIEW_KEY, linkPreviewTags } from "./linkPreview";
import { siteTitle } from "./mountainWords";
import { SITE_URL } from "./settings";
import { SHARE_IMAGE } from "./shareImageSettings";
import { LONE_BUTTE, ST_HELENS } from "./testing/mountains";

const SITE_TITLE = siteTitle(ST_HELENS);
const LONE_BUTTE_PATH = LONE_BUTTE.path ?? "";

const TITLE = "Lone Butte Sno-Park snow";
const DESCRIPTION = "Snow at Lone Butte.";

function contentOf(tags: ReturnType<typeof linkPreviewTags>, key: string): string | undefined {
  return tags.find((tag) => tag.key === key)?.content;
}

describe("the link preview tags", () => {
  const tags = linkPreviewTags({
    title: TITLE,
    description: DESCRIPTION,
    path: LONE_BUTTE_PATH,
    siteName: SITE_TITLE,
  });

  // A link pasted into a text, Slack or Facebook showed no picture: the page
  // had no Open Graph tags at all (plan 07).
  it("point every page at the share image, by its full address", () => {
    expect(contentOf(tags, LINK_PREVIEW_KEY.IMAGE)).toBe(
      `${SITE_URL}/data/mt-st-helens/${SHARE_IMAGE.FILE}`,
    );
    expect(contentOf(tags, LINK_PREVIEW_KEY.IMAGE_WIDTH)).toBe(String(SHARE_IMAGE.WIDTH));
    expect(contentOf(tags, LINK_PREVIEW_KEY.IMAGE_HEIGHT)).toBe(String(SHARE_IMAGE.HEIGHT));
    expect(contentOf(tags, LINK_PREVIEW_KEY.IMAGE_TYPE)).toBe(SHARE_IMAGE.TYPE);
    expect(contentOf(tags, LINK_PREVIEW_KEY.IMAGE_ALT)).toBe(SHARE_IMAGE.ALT);
  });

  it("carry the page's own title, description and address", () => {
    expect(contentOf(tags, LINK_PREVIEW_KEY.TITLE)).toBe(TITLE);
    expect(contentOf(tags, LINK_PREVIEW_KEY.DESCRIPTION)).toBe(DESCRIPTION);
    expect(contentOf(tags, LINK_PREVIEW_KEY.URL)).toBe(`${SITE_URL}/${LONE_BUTTE_PATH}`);
    expect(contentOf(tags, LINK_PREVIEW_KEY.SITE_NAME)).toBe(SITE_TITLE);
    expect(contentOf(tags, LINK_PREVIEW_KEY.TYPE)).toBe("website");
  });

  it("ask X for the large picture card", () => {
    expect(contentOf(tags, LINK_PREVIEW_KEY.TWITTER_CARD)).toBe("summary_large_image");
  });

  // Open Graph is read from property="og:...", X's card from name="twitter:...".
  it("name each tag by the attribute its reader looks for", () => {
    for (const tag of tags) {
      const isTwitter = tag.key.startsWith("twitter:");
      expect(tag.attribute).toBe(isTwitter ? "name" : "property");
    }
  });

  it("give the main page the site's own address", () => {
    const main = linkPreviewTags({
      title: SITE_TITLE,
      description: DESCRIPTION,
      path: "",
      siteName: SITE_TITLE,
    });
    expect(contentOf(main, LINK_PREVIEW_KEY.URL)).toBe(`${SITE_URL}/`);
  });
});
