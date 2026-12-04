// The words on the share image (plan 07, layout 1 of mockups/share-image/):
// Marble Mountain's estimate and verdict, when the data was refreshed, and
// the Copernicus notice for the satellite photo. src/pages/share.astro lays
// them out; src/client/sharePage.ts fills them in.

import type { ParkData } from "./dataShapes";
import { formatInches, formatMoment, MOMENT_STYLE } from "./format";
import { parkShortName } from "./pageText";
import { copernicusNotice, type SatelliteSummary } from "./satelliteView";
import { toVerdict, VERDICT_LABEL } from "./verdict";

export interface ShareImageText {
  place: string;
  depth: string;
  unit: string;
  verdict: string;
  refreshed: string;
  credit: string;
}

export function shareImageText(
  park: ParkData,
  generatedUtc: string,
  summary: SatelliteSummary,
): ShareImageText {
  return {
    place: parkShortName(park),
    depth: formatInches(park.now),
    unit: "in",
    verdict: VERDICT_LABEL[toVerdict(park.verdict)],
    refreshed: formatMoment(generatedUtc, MOMENT_STYLE.REFRESHED),
    credit: copernicusNotice(summary),
  };
}
