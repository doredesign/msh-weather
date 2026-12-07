// A typed reader over one JSON object in a config file: each read names the
// file and the path inside it when the value is missing or the wrong type.
// Used by mountainConfig.ts.

type JsonRecord = Record<string, unknown>;

// Each reader knows the file and the path inside it, so a failure names both.
export class Reader {
  constructor(
    private readonly file: string,
    private readonly path: string,
    private readonly record: JsonRecord,
  ) {}

  static of(file: string, raw: unknown): Reader {
    return new Reader(file, "", Reader.recordAt(file, "", raw));
  }

  private static recordAt(file: string, path: string, raw: unknown): JsonRecord {
    if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
      throw new Error(`Reading ${file}: expected ${path || "the file"} to be an object`);
    }
    return raw as JsonRecord;
  }

  private fail(field: string, wanted: string): never {
    const value = JSON.stringify(this.record[field]);
    throw new Error(
      `Reading ${this.file}: expected ${this.at(field)} to be ${wanted}, got ${value}`,
    );
  }

  private at(field: string): string {
    return this.path ? `${this.path}.${field}` : field;
  }

  str(field: string): string {
    const value = this.record[field];
    return typeof value === "string" ? value : this.fail(field, "text");
  }

  optionalStr(field: string): string | null {
    const value = this.record[field];
    return value === null ? null : this.str(field);
  }

  num(field: string): number {
    const value = this.record[field];
    return typeof value === "number" && Number.isFinite(value)
      ? value
      : this.fail(field, "a number");
  }

  whole(field: string): number {
    const value = this.num(field);
    return Number.isInteger(value) ? value : this.fail(field, "a whole number");
  }

  child(field: string): Reader {
    return new Reader(
      this.file,
      this.at(field),
      Reader.recordAt(this.file, this.at(field), this.record[field]),
    );
  }

  // A nested object, or null when the file writes null there.
  optionalChild(field: string): Reader | null {
    return this.record[field] === null ? null : this.child(field);
  }

  // Text that must be one of a fixed set of values.
  oneOf<T extends string>(field: string, allowed: readonly T[]): T {
    const value = this.str(field);
    return (allowed as readonly string[]).includes(value)
      ? (value as T)
      : this.fail(field, `one of ${allowed.join(", ")}`);
  }

  has(field: string): boolean {
    return field in this.record;
  }

  list(field: string): unknown[] {
    const value = this.record[field];
    return Array.isArray(value) ? value : this.fail(field, "a list");
  }

  // A list of lists of objects, such as an estimate's parts and their formulas.
  nestedChildren(field: string): Reader[][] {
    return this.list(field).map((inner, outer) => {
      const path = `${this.at(field)}[${String(outer)}]`;
      if (!Array.isArray(inner)) {
        throw new Error(`Reading ${this.file}: expected ${path} to be a list`);
      }
      return inner.map((item: unknown, index) => {
        const itemPath = `${path}[${String(index)}]`;
        return new Reader(this.file, itemPath, Reader.recordAt(this.file, itemPath, item));
      });
    });
  }

  children(field: string): Reader[] {
    return this.list(field).map((item, index) => {
      const path = `${this.at(field)}[${String(index)}]`;
      return new Reader(this.file, path, Reader.recordAt(this.file, path, item));
    });
  }

  // A list of text, as a station order is.
  strings(field: string): string[] {
    return this.list(field).map((item, index) => {
      if (typeof item !== "string") {
        throw new Error(
          `Reading ${this.file}: expected ${this.at(field)}[${String(index)}] to be text`,
        );
      }
      return item;
    });
  }

  // An object whose every value is text, as [key, text] pairs in file order.
  textEntries(field: string): [string, string][] {
    const inner = this.child(field);
    return Object.keys(inner.record).map((key) => [key, inner.str(key)]);
  }

  // A whole number, or null.
  optionalWhole(field: string): number | null {
    return this.record[field] === null ? null : this.whole(field);
  }
}
