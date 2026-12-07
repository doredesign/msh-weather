// The tags a link preview is built from (plan 07), as the built pages carry
// them. A link to the site pasted into a text, Slack or Facebook showed no
// picture: the pages had no Open Graph tags at all.

import { expect, test } from "@playwright/test";

import { MOUNTAIN_ID } from "../src/lib/groundSettings";
import { LINK_PREVIEW_KEY } from "../src/lib/linkPreview";
import { SITE_URL } from "../src/lib/settings";
import { SHARE_IMAGE } from "../src/lib/shareImageSettings";
import { LONE_BUTTE_PATH, MAIN_PAGE_PATH } from "./stHelensPage";

const SHARE_IMAGE_URL = `${SITE_URL}/data/${MOUNTAIN_ID}/${SHARE_IMAGE.FILE}`;
const PAGES = [
  { name: "the main page", path: `/${MAIN_PAGE_PATH}` },
  { name: "Lone Butte's page", path: `/${LONE_BUTTE_PATH}` },
] as const;

for (const { name, path } of PAGES) {
  test(`${name} names the share image, by its full address, for link previews`, async ({
    page,
  }) => {
    await page.goto(path);
    const head = page.locator("head");
    await expect(head.locator(`meta[property="${LINK_PREVIEW_KEY.IMAGE}"]`)).toHaveAttribute(
      "content",
      SHARE_IMAGE_URL,
    );
    await expect(head.locator(`meta[property="${LINK_PREVIEW_KEY.IMAGE_WIDTH}"]`)).toHaveAttribute(
      "content",
      String(SHARE_IMAGE.WIDTH),
    );
    await expect(head.locator(`meta[property="${LINK_PREVIEW_KEY.URL}"]`)).toHaveAttribute(
      "content",
      `${SITE_URL}${path}`,
    );
    await expect(head.locator(`meta[name="${LINK_PREVIEW_KEY.TWITTER_CARD}"]`)).toHaveAttribute(
      "content",
      "summary_large_image",
    );
  });
}
