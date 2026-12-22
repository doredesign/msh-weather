import { describe, expect, it } from "vitest";

import { BASIS_LEAD, estimateBasisBlurb, estimateMark, splitAtLink } from "./estimateBasis";
import { ESTIMATE_WAY, REPORT_SOURCE, REPORT_STATUS } from "./reportSettings";
import { CALIBRATION_CREDIT, STATION } from "./settings";
import { basisReport, estimateBasis, instituteReport, park } from "./testing/fixtures";

const FS_URL = "https://www.fs.usda.gov/r06/giffordpinchot/recreation/sno-park-marble-mountain";
const MSHI_URL = "https://www.mshinstitute.org/current-conditions";
const FS_LINK = { text: "Forest Service", url: FS_URL };
const MSHI_LINK = { text: "Mount St. Helens Institute", url: MSHI_URL };
const FS_USED = "Forest Service, Dec 14: about 8\u00a0in.";
const MSHI_WORDS = "Mount St. Helens Institute, Dec 10: about 12\u00a0in.";
const GIVE_OR_TAKE = "Give or take 8\u00a0in. Not a measurement.";
const STATION_READINGS =
  "Worked out by a formula from the SNOTEL stations nearby: June Lake 14\u00a0in (Wed 4:00 AM) and Pepper Creek 9\u00a0in (Wed 4:00 AM).";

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
      title: "About 6\u00a0in.",
      lead: BASIS_LEAD,
      lines: [
        { text: FS_USED, link: FS_LINK, isAside: false },
        {
          text: "Since then the SNOTEL stations nearby (June Lake and Pepper Creek) show the snow down 1.6\u00a0in.",
          link: null,
          isAside: false,
        },
        {
          text: `Not used: ${MSHI_WORDS} The snow changed too much since (the stations show it up 9\u00a0in).`,
          link: MSHI_LINK,
          isAside: true,
        },
        { text: GIVE_OR_TAKE, link: null, isAside: true },
      ],
    });
  });

  it("says the stations show the snow up after a rise", () => {
    const basis = estimateBasis({ reports: [basisReport({ change_in: 2.04 })] });
    expect(texts(park({ now: 10, basis }))).toContain(
      "Since then the SNOTEL stations nearby (June Lake and Pepper Creek) show the snow up 2\u00a0in.",
    );
  });

  it("says about the same when the change rounds to nothing", () => {
    const basis = estimateBasis({ reports: [basisReport({ change_in: -0.3 })] });
    expect(texts(park({ now: 7.7, basis }))).toContain(
      "Since then the SNOTEL stations nearby (June Lake and Pepper Creek) show the snow about the same.",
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
      "Mount St. Helens Institute, Dec 14: about 9\u00a0in.",
      "They are from the same day, so this starts halfway between them, at 8.5\u00a0in.",
      "Since then the SNOTEL stations nearby (June Lake and Pepper Creek) show the snow down 1.6\u00a0in.",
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
      title: "About 11\u00a0in.",
      lead: BASIS_LEAD,
      lines: [
        { text: STATION_READINGS, link: null, isAside: false },
        { text: CALIBRATION_CREDIT, link: null, isAside: false },
        { text: "No recent depth report from the sno-park.", link: null, isAside: false },
        { text: GIVE_OR_TAKE, link: null, isAside: true },
      ],
    });
  });

  it("says a report more than a week old was not used", () => {
    const old = basisReport({ date: "2026-12-01", status: REPORT_STATUS.TOO_OLD });
    expect(texts(formula([old]))).toEqual([
      STATION_READINGS,
      CALIBRATION_CREDIT,
      "Not used: Forest Service, Dec 1: about 8\u00a0in. More than a week old.",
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
      `Not used: ${FS_USED} No station reading that day to carry it forward.`,
    );
  });

  it("says a report the snow has changed too much since was not used, by how much", () => {
    const dropped = basisReport({ change_in: -7.2, status: REPORT_STATUS.CHANGED });
    expect(texts(formula([dropped, instituteReport()]))).toEqual([
      STATION_READINGS,
      CALIBRATION_CREDIT,
      `Not used: ${FS_USED} The snow changed too much since (the stations show it down 7.2\u00a0in).`,
      `Not used: ${MSHI_WORDS} The snow changed too much since (the stations show it up 9\u00a0in).`,
      GIVE_OR_TAKE,
    ]);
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

  // Holds the phone layout: "down 1.6" ended one line and "in." began the next.
  it("never lets a number and its inches split across lines", () => {
    const blurb = estimateBasisBlurb(park({ now: 6.4, basis: estimateBasis() }));
    const words = [blurb?.title ?? "", ...(blurb?.lines.map((line) => line.text) ?? [])].join(" ");
    expect(words).toMatch(/\d\u00a0in\b/);
    expect(words).not.toMatch(/\d in\b/);
  });

  // Holds the page's one way of writing inches (Vocabulary, docs/hub/README.md):
  // the source's own wording put an inch mark inside a quote ("about 8"" of
  // snow"), and "1.6\u00a0in less" read as if "in" were a preposition.
  it("writes inches the page's one way: no inch marks, no quoted source text, up or down", () => {
    const markup = basisReport({
      source: REPORT_SOURCE.MSHI,
      phrase: '<b>about 8" of snow</b>',
      change_in: 7.2,
      status: REPORT_STATUS.CHANGED,
    });
    const words = [
      ...texts(formula([markup, instituteReport({ status: REPORT_STATUS.TOO_OLD })])),
      ...texts(park({ now: 6.4, basis: estimateBasis() })),
    ].join(" ");
    expect(words).not.toMatch(/["“”]/);
    expect(words).not.toContain("<b>");
    expect(words).not.toMatch(/ in (less|more)\b/);
  });
});

describe("a line cut around its link", () => {
  it("sets the source's name apart so the page can link it", () => {
    const line = { text: `Not used: ${MSHI_WORDS}`, link: MSHI_LINK, isAside: true };
    expect(splitAtLink(line)).toEqual({
      before: "Not used: ",
      link: MSHI_LINK,
      after: ", Dec 10: about 12\u00a0in.",
    });
  });

  it("leaves a line without a link whole", () => {
    const line = { text: GIVE_OR_TAKE, link: null, isAside: true };
    expect(splitAtLink(line)).toEqual({ before: GIVE_OR_TAKE, link: null, after: "" });
  });

  it("refuses a link whose words are not in the line", () => {
    const line = { text: GIVE_OR_TAKE, link: FS_LINK, isAside: false };
    expect(() => splitAtLink(line)).toThrow('"Forest Service" is not in the line');
  });
});

describe("a station depth that was left out", () => {
  const lonely = { way: ESTIMATE_WAY.FORMULA, reports: [] };
  const leftOut = [
    {
      key: STATION.SURPRISE_LAKES,
      name: "Surprise Lakes",
      depth_in: 7,
      time_utc: "2026-12-18 11:00Z",
    },
  ];

  it("gets one quiet line, before the give or take", () => {
    const lines = estimateBasisBlurb(
      park({ basis: estimateBasis({ ...lonely, left_out: leftOut }) }),
    )?.lines;
    expect(lines?.at(-2)).toEqual({
      text: "Not used: Surprise Lakes 7\u00a0in (Fri 3:00 AM). Likely a sensor error.",
      link: null,
      isAside: true,
    });
    expect(lines?.at(-1)?.text).toBe(GIVE_OR_TAKE);
  });

  it("is not mentioned when every newest depth was used", () => {
    expect(texts(park({ basis: estimateBasis(lonely) })).join(" ")).not.toContain("Not used");
  });
});

describe("the mark beside the estimate", () => {
  // With no station reading there is no estimate and no give or take: the
  // chip read "± null in" (the data contract, plan 11).
  it("is not shown when the formula could not be worked out", () => {
    const basis = estimateBasis({ way: ESTIMATE_WAY.FORMULA, formula_in: null, reports: [] });
    expect(estimateMark(park({ now: null, err: null, method: null, basis }))).toBeNull();
  });

  it("is a give or take chip that names the number it explains", () => {
    const mark = estimateMark(park({ now: 6.4, err: 8, basis: estimateBasis() }));
    expect(mark?.chip).toBe("±\u00a08\u00a0in");
    expect(mark?.name).toBe("Give or take 8 in: how 6 in was worked out");
    expect(mark?.blurb.title).toBe("About 6\u00a0in.");
  });

  it("is absent for data written before reported depths, so the page looks as before", () => {
    expect(estimateMark(park())).toBeNull();
  });

  it("names a missing estimate plainly", () => {
    const basis = estimateBasis({ way: ESTIMATE_WAY.FORMULA, reports: [] });
    expect(estimateMark(park({ now: null, basis }))?.name).toBe(
      "Give or take 8 in: how this was worked out",
    );
  });
});
