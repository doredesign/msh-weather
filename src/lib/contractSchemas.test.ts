import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { partJsonSchema, SCHEMA_PARTS, schemaFile } from "./contractSchemas";
import { PART } from "./dataParts";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

// The refresh checks each part against these committed files, so a contract
// change that is not exported would let the refresh publish what the page
// refuses, or hold what it reads.
describe("schemas/ holds the data contract as it is", () => {
  for (const part of SCHEMA_PARTS) {
    it(`${schemaFile(part)} matches the contract (run npm run schemas if not)`, () => {
      const committed: unknown = JSON.parse(readFileSync(join(ROOT, schemaFile(part)), "utf8"));
      expect(committed).toEqual(partJsonSchema(part));
    });
  }

  it("refuses fields the contract does not name", () => {
    expect(partJsonSchema(PART.ESTIMATE)).toMatchObject({ additionalProperties: false });
  });
});
