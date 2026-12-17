import { describe, expect, it } from "vitest";

import { BASIS_LEAD, estimateBasisBlurb } from "./estimateBasis";
import { ESTIMATE_WAY, REPORT_SOURCE, REPORT_STATUS } from "./reportSettings";
import { CALIBRATION_CREDIT } from "./settings";
import {
  basisReport,
  basisStations,
  estimateBasis,
  instituteReport,
  park,
} from "./testing/fixtures";

const FS_URL = "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain";
const MSHI_URL = "https://www.mshinstitute.org/current-conditions";
const FS_USED = 'Forest Service, Dec 14: “about 8" of snow at Marble Mountain” (8 in).';
const MSHI_WORDS =
  "Mount St. Helens Institute, Dec 10, “about a foot of snow at Marble Mtn Sno-Park” (12 in).";
const GIVE_OR_TAKE = "Give or take 8 in. Not a measurement.";
const STATION_READINGS =
  "Worked out by a formula from the SNOTEL stations nearby: June Lake 14 in (Wed 4:00 AM) and Pepper Creek 9 in (Wed 4:00 AM).";

const texts = (marble: ReturnType<typeof park>): string[] =>
  estimateBasisBlurb(marble)?.lines.map((line) => line.text) ?? [];

describe("the estimate's basis, in words", () => {
  it("says nothing new for data written before reported depths (no basis)", () => {
    expect(estimateBasisBlurb(park())).toBeNull();
  });

  // Plan 09's example: Marble Mountain on 2026-12-16.
  it("starts from a fresh report, carried forward by the stations, and says why another was not used", () => {
    const blurb = estimateBasisBlurb(park({ now: 6.4, basis: estimateBasis() }));
    expect(blurb).toEqual({
      title: "About 6 in.",
      lead: BASIS_LEAD,
      lines: [
        { text: FS_USED, url: FS_URL },
        {
          text: "Since then the SNOTEL stations nearby (June Lake and Pepper Creek) point to 1.6 in less.",
          url: null,
        },
        {
          text: `Not used: ${MSHI_WORDS} The snow changed too much since (the stations point to 9 in more).`,
          url: MSHI_URL,
        },
        { text: GIVE_OR_TAKE, url: null },
      ],
    });
  });

  it("says the stations point to more snow after a rise", () => {
    const basis = estimateBasis({ reports: [basisReport({ change_in: 2.04 })] });
    expect(texts(park({ now: 10, basis }))).toContain(
      "Since then the SNOTEL stations nearby (June Lake and Pepper Creek) point to 2 in more.",
    );
  });

  it("says about the same when the change rounds to nothing", () => {
    const basis = estimateBasis({ reports: [basisReport({ change_in: -0.3 })] });
    expect(texts(park({ now: 7.7, basis }))).toContain(
      "Since then the SNOTEL stations nearby (June Lake and Pepper Creek) point to about the same depth.",
    );
  });

  it("names both reports from one day and says the estimate starts halfway between them", () => {
    const sameDay = instituteReport({
      date: "2026-12-14",
      depth_in: 9,
      status: REPORT_STATUS.USED,
      formula_then_in: 12.6,
      change_in: -1.6,
    });
    const basis = estimateBasis({ reports: [basisReport(), sameDay] });
    expect(texts(park({ now: 6.9, basis }))).toEqual([
      FS_USED,
      "Mount St. Helens Institute, Dec 14: “about a foot of snow at Marble Mtn Sno-Park” (9 in).",
      "They are from the same day, so this starts from halfway between them: 8.5 in.",
      "Since then the SNOTEL stations nearby (June Lake and Pepper Creek) point to 1.6 in less.",
      GIVE_OR_TAKE,
    ]);
  });

  it("says an older report lost to a newer one", () => {
    const older = instituteReport({
      change_in: 1,
      formula_then_in: 10,
      status: REPORT_STATUS.OLDER,
    });
    const basis = estimateBasis({ reports: [basisReport(), older] });
    expect(texts(park({ now: 6.4, basis }))).toContain(
      `Not used: ${MSHI_WORDS} A newer report was used.`,
    );
  });

  it("refuses to word a report marked used without a change since", () => {
    const basis = estimateBasis({ reports: [basisReport({ change_in: null })] });
    expect(() => estimateBasisBlurb(park({ basis }))).toThrow(
      "forest_service report of 2026-12-14",
    );
  });

  it("refuses used reports from different days, which the rule never takes together", () => {
    const other = instituteReport({ status: REPORT_STATUS.USED });
    const basis = estimateBasis({ reports: [basisReport(), other] });
    expect(() => estimateBasisBlurb(park({ basis }))).toThrow("2026-12-14, 2026-12-10");
  });
});

describe("the estimate's basis when the formula is used", () => {
  const formula = (reports: ReturnType<typeof basisReport>[]): ReturnType<typeof park> =>
    park({ now: 11, basis: estimateBasis({ way: ESTIMATE_WAY.FORMULA, reports }) });

  it("names the stations, their latest depths and Pacific times, and the formula's calibration", () => {
    expect(estimateBasisBlurb(formula([]))).toEqual({
      title: "About 11 in.",
      lead: BASIS_LEAD,
      lines: [
        { text: STATION_READINGS, url: null },
        { text: CALIBRATION_CREDIT, url: null },
        { text: "No recent depth report from the sno-park.", url: null },
        { text: GIVE_OR_TAKE, url: null },
      ],
    });
  });

  it("says a report more than a week old was not used", () => {
    const old = basisReport({ date: "2026-12-01", status: REPORT_STATUS.TOO_OLD });
    expect(texts(formula([old]))).toEqual([
      STATION_READINGS,
      CALIBRATION_CREDIT,
      'Not used: Forest Service, Dec 1, “about 8" of snow at Marble Mountain” (8 in). More than a week old.',
      GIVE_OR_TAKE,
    ]);
  });

  it("says a report from a day with no station reading could not be carried forward", () => {
    const unread = basisReport({
      formula_then_in: null,
      change_in: null,
      status: REPORT_STATUS.NO_FORMULA,
    });
    expect(texts(formula([unread]))).toContain(
      `Not used: ${FS_USED.replace(":", ",")} No station reading that day to carry it forward.`,
    );
  });

  it("says a report the snow has changed too much since was not used, by how much", () => {
    const dropped = basisReport({ change_in: -7.2, status: REPORT_STATUS.CHANGED });
    expect(texts(formula([dropped, instituteReport()]))).toEqual([
      STATION_READINGS,
      CALIBRATION_CREDIT,
      `Not used: ${FS_USED.replace(":", ",")} The snow changed too much since (the stations point to 7.2 in less).`,
      `Not used: ${MSHI_WORDS} The snow changed too much since (the stations point to 9 in more).`,
      GIVE_OR_TAKE,
    ]);
  });

  it("says when a station has no reading", () => {
    const [juneLake, pepperCreek] = basisStations();
    const stations = [{ ...juneLake!, depth_in: null }, pepperCreek!];
    const blurb = estimateBasisBlurb(
      park({ basis: estimateBasis({ way: ESTIMATE_WAY.FORMULA, stations, reports: [] }) }),
    );
    expect(blurb?.lines[0]?.text).toContain("June Lake no reading (Wed 4:00 AM)");
  });

  it("titles a missing estimate plainly", () => {
    const blurb = estimateBasisBlurb(
      park({ now: null, basis: estimateBasis({ way: ESTIMATE_WAY.FORMULA, reports: [] }) }),
    );
    expect(blurb?.title).toBe("No estimate now.");
  });

  it("refuses a basis that says the formula was used while marking a report used", () => {
    expect(() => estimateBasisBlurb(formula([basisReport()]))).toThrow("formula was used");
  });

  it("keeps a report's phrase exactly as the source wrote it, as plain text", () => {
    const markup = basisReport({
      source: REPORT_SOURCE.MSHI,
      phrase: "<b>a foot</b>",
      status: REPORT_STATUS.TOO_OLD,
    });
    expect(texts(formula([markup])).join(" ")).toContain("“<b>a foot</b>”");
  });
});
