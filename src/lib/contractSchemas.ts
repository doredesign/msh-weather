// The data contract exported as JSON Schema, one file per part, for the
// refresh's check before publishing (pipeline/src/pipeline/contract_check.py).
// `npm run schemas` (scripts/write-schemas.ts) writes them into schemas/;
// contractSchemas.test.ts fails when the committed files differ.

import * as z from "zod/mini";

import { PART_SCHEMA } from "./dataContract";
import { PART_IDS, type PartId } from "./dataParts";

export const SCHEMA_DIRECTORY = "schemas/";

export function schemaFile(part: PartId): string {
  return `${SCHEMA_DIRECTORY}${part}.schema.json`;
}

// A part's schema as JSON Schema (draft 2020-12). Its objects refuse fields
// the contract does not name (additionalProperties: false).
export function partJsonSchema(part: PartId): Record<string, unknown> {
  return z.toJSONSchema(PART_SCHEMA[part], { reused: "ref" });
}

export const SCHEMA_PARTS: readonly PartId[] = PART_IDS;
