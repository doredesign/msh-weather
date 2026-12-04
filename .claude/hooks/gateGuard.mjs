// The logic of the Bash gate guard (guard-gate-files.sh runs it).
//
// It refuses a shell command only when a gate file is the TARGET of a write:
// a redirection into it, tee, sed -i, the destination of cp or install, mv,
// rm, chmod, dd of=, find -delete, xargs, a package manager changing
// dependencies, or inline Python, Node, Perl or Ruby code that names a gate
// file as a path. A gate file that is only read, or only mentioned in text
// (an echo, a document written through a heredoc), passes, and so do
// descriptor redirections such as 2>&1.
//
// It is a guard against slippage, not against an adversary: a command built
// to hide the file name will get past it. Going around it has to be
// deliberate, and a deliberate bypass is a thing to answer for.
//
// If the command cannot be parsed, the old rule applies: any command that
// names a gate file and contains something that writes is refused.

export const GATE_FILE_NAMES = new Set([
  "eslint.config.mjs",
  "tsconfig.json",
  "tsconfig.site.json",
  "tsconfig.e2e.json",
  "vitest.config.ts",
  "playwright.config.ts",
  "prettier.config.mjs",
  ".prettierignore",
  "package.json",
  // The Python pipeline's checks (pipeline/README.md).
  "pyproject.toml",
  "uv.lock",
  ".python-version",
  "check.sh",
  "check_structure.py",
  "conftest.py",
]);

// Claude Code files, guarded only inside this project, never the user's own.
const PROJECT_GATE_PATHS = [".claude/settings.json", ".claude/hooks"];
const PROJECT_DIR_VARIABLES = ["$CLAUDE_PROJECT_DIR/", "${CLAUDE_PROJECT_DIR}/"];

const MAX_DEPTH = 5;

// ---------------------------------------------------------------------------
// Which words are gate paths
// ---------------------------------------------------------------------------

function projectRelative(word, projectDir) {
  for (const variable of PROJECT_DIR_VARIABLES) {
    if (word.startsWith(variable)) {
      return word.slice(variable.length);
    }
  }
  if (word.startsWith("/")) {
    return projectDir && word.startsWith(`${projectDir}/`)
      ? word.slice(projectDir.length + 1)
      : null;
  }
  if (word.startsWith("~")) {
    return null;
  }
  return word.replace(/^(\.\/)+/, "");
}

export function isGatePath(word, projectDir) {
  const trimmed = word.trim();
  if (trimmed.length === 0) {
    return false;
  }
  const baseName = trimmed.split("/").pop() ?? "";
  if (GATE_FILE_NAMES.has(baseName)) {
    return true;
  }
  const relative = projectRelative(trimmed, projectDir);
  if (relative === null) {
    return false;
  }
  return PROJECT_GATE_PATHS.some((gate) => relative === gate || relative.startsWith(`${gate}/`));
}

// ---------------------------------------------------------------------------
// A small shell tokenizer: simple commands with their words, write
// redirections, heredoc bodies, and nested command text from $(...) and ``.
// ---------------------------------------------------------------------------

function newCommand() {
  return { words: [], writes: [], heredocs: [] };
}

function readQuoted(text, start, quote) {
  let index = start + 1;
  let value = "";
  while (index < text.length && text[index] !== quote) {
    if (quote === '"' && text[index] === "\\" && index + 1 < text.length) {
      value += text[index + 1];
      index += 2;
      continue;
    }
    value += text[index];
    index += 1;
  }
  if (index >= text.length) {
    throw new Error("unterminated quote");
  }
  return { value, end: index + 1 };
}

function readSubstitution(text, start) {
  // start points at "$(": find the matching ")".
  let depth = 1;
  let index = start + 2;
  while (index < text.length && depth > 0) {
    const char = text[index];
    if (char === "'" || char === '"') {
      index = readQuoted(text, index, char).end;
      continue;
    }
    if (char === "(") depth += 1;
    if (char === ")") depth -= 1;
    index += 1;
  }
  if (depth !== 0) {
    throw new Error("unterminated substitution");
  }
  return { inner: text.slice(start + 2, index - 1), end: index };
}

function readHeredocStart(text, start) {
  // start points at "<<". Returns the delimiter and where it ends.
  let index = start + 2;
  const isIndented = text[index] === "-";
  if (isIndented) index += 1;
  while (text[index] === " " || text[index] === "\t") index += 1;
  let delimiter = "";
  if (text[index] === "'" || text[index] === '"') {
    const quoted = readQuoted(text, index, text[index]);
    delimiter = quoted.value;
    index = quoted.end;
  } else {
    while (index < text.length && /[A-Za-z0-9_]/.test(text[index])) {
      delimiter += text[index];
      index += 1;
    }
  }
  if (delimiter.length === 0) {
    throw new Error("heredoc without a delimiter");
  }
  return { delimiter, isIndented, end: index };
}

function readHeredocBodies(text, start, pending) {
  // start points just past a newline. Consumes each pending body in order.
  let index = start;
  for (const heredoc of pending) {
    const lines = [];
    for (;;) {
      if (index >= text.length) {
        throw new Error("unterminated heredoc");
      }
      const lineEnd = text.indexOf("\n", index);
      const line = text.slice(index, lineEnd === -1 ? text.length : lineEnd);
      index = lineEnd === -1 ? text.length : lineEnd + 1;
      const compared = heredoc.isIndented ? line.replace(/^\t+/, "") : line;
      if (compared === heredoc.delimiter) {
        break;
      }
      lines.push(line);
    }
    heredoc.owner.heredocs.push(lines.join("\n"));
  }
  return index;
}

const SEPARATORS = new Set([";", "&", "|", "\n", "(", ")"]);

export function parseShell(text) {
  const commands = [];
  const nested = [];
  let command = newCommand();
  let word = null;
  let pendingWrite = null; // "write" when the next word is a redirection target
  let pendingHeredocs = [];

  const endWord = () => {
    if (word === null) return;
    if (pendingWrite !== null) {
      command.writes.push(word);
      pendingWrite = null;
    } else {
      command.words.push(word);
    }
    word = null;
  };
  const endCommand = () => {
    endWord();
    if (command.words.length > 0 || command.writes.length > 0 || command.heredocs.length > 0) {
      commands.push(command);
    }
    command = newCommand();
  };

  let index = 0;
  while (index < text.length) {
    const char = text[index];
    const next = text[index + 1];

    if (char === "'" || char === '"') {
      const quoted = readQuoted(text, index, char);
      if (char === '"') {
        // Substitutions inside double quotes still run.
        for (const match of quoted.value.matchAll(/\$\(([^)]*)\)|`([^`]*)`/g)) {
          nested.push(match[1] ?? match[2] ?? "");
        }
      }
      word = (word ?? "") + quoted.value;
      index = quoted.end;
      continue;
    }
    if (char === "\\" && next !== undefined) {
      word = (word ?? "") + (next === "\n" ? "" : next);
      index += 2;
      continue;
    }
    if (char === "$" && next === "(") {
      const substitution = readSubstitution(text, index);
      nested.push(substitution.inner);
      word = (word ?? "") + "$(...)";
      index = substitution.end;
      continue;
    }
    if (char === "`") {
      const end = text.indexOf("`", index + 1);
      if (end === -1) throw new Error("unterminated backtick");
      nested.push(text.slice(index + 1, end));
      word = (word ?? "") + "`...`";
      index = end + 1;
      continue;
    }
    if (char === "#" && word === null) {
      // A comment runs to the end of the line.
      const lineEnd = text.indexOf("\n", index);
      index = lineEnd === -1 ? text.length : lineEnd;
      continue;
    }
    if (char === "<" && next === "<" && text[index + 2] !== "<") {
      endWord();
      const heredoc = readHeredocStart(text, index);
      pendingHeredocs.push({ ...heredoc, owner: command });
      index = heredoc.end;
      continue;
    }
    if (char === ">" || (char === "&" && next === ">")) {
      // A descriptor number just before ">" (2>, 1>>) is part of the operator.
      if (word !== null && /^\d+$/.test(word)) word = null;
      endWord();
      let cursor = index + (char === "&" ? 2 : 1);
      if (text[cursor] === ">" || text[cursor] === "|") cursor += 1;
      if (text[cursor] === "&") {
        // Descriptor duplication such as 2>&1 or >&2: not a file write.
        cursor += 1;
        while (/[\d-]/.test(text[cursor] ?? "")) cursor += 1;
        index = cursor;
        continue;
      }
      pendingWrite = "write";
      index = cursor;
      continue;
    }
    if (char === "<") {
      endWord();
      index += 1;
      continue;
    }
    if (char === "\n") {
      endCommand();
      index += 1;
      if (pendingHeredocs.length > 0) {
        index = readHeredocBodies(text, index, pendingHeredocs);
        pendingHeredocs = [];
      }
      continue;
    }
    if (SEPARATORS.has(char)) {
      endCommand();
      index += 1;
      continue;
    }
    if (char === " " || char === "\t") {
      endWord();
      index += 1;
      continue;
    }
    word = (word ?? "") + char;
    index += 1;
  }
  endCommand();
  if (pendingHeredocs.length > 0) {
    throw new Error("heredoc body missing");
  }
  return { commands, nested };
}

// ---------------------------------------------------------------------------
// Which commands write to which of their words
// ---------------------------------------------------------------------------

const PREFIX_WORDS = new Set(["sudo", "command", "exec", "nohup", "time", "env", "builtin"]);
const INTERPRETERS = new Set(["python", "python3", "node", "perl", "ruby", "deno", "bun"]);
const SHELLS = new Set(["sh", "bash", "zsh", "dash"]);
const REMOVERS = new Set(["rm", "unlink", "truncate", "chmod", "chown", "touch", "shred", "mv"]);
const COPIERS = new Set(["cp", "install", "ln", "rsync"]);
const XARGS_WRITERS = new Set([
  "rm",
  "mv",
  "cp",
  "tee",
  "truncate",
  "chmod",
  "sed",
  "perl",
  "touch",
]);
const NPM_DEPENDENCY_COMMANDS = new Set([
  "i",
  "install",
  "add",
  "uninstall",
  "remove",
  "rm",
  "un",
  "r",
  "update",
  "up",
  "upgrade",
]);
const INLINE_CODE_FLAGS = new Set(["-c", "-e", "--eval", "-p", "--print", "-E"]);

function commandWords(command) {
  const words = [...command.words];
  while (
    words.length > 0 &&
    (/^[A-Za-z_][A-Za-z0-9_]*=/.test(words[0]) || PREFIX_WORDS.has(words[0]))
  ) {
    words.shift();
  }
  if (words[0] === "npx" || (words[0] === "npm" && words[1] === "exec")) {
    words.splice(0, words[0] === "npx" ? 1 : 2);
    while (words[0]?.startsWith("-")) words.shift();
  }
  return words;
}

const baseName = (word) => word.split("/").pop() ?? "";
const operands = (words) => words.slice(1).filter((word) => !word.startsWith("-"));

function firstGate(words, projectDir) {
  return words.find((word) => isGatePath(word, projectDir)) ?? null;
}

// String literals in code that name a gate file as a path. A literal with
// spaces in it is prose (a document being written), not a path.
export function gateLiteralInCode(code, projectDir) {
  const withoutTripleQuoted = code.replace(/("""|''')([\s\S]*?)\1/g, (_whole, _quote, content) =>
    /\s/.test(content.trim()) ? " " : ` "${content.trim()}" `,
  );
  for (const match of withoutTripleQuoted.matchAll(/(["'`])((?:\\.|(?!\1)[^\\\n])*)\1/g)) {
    const content = match[2].trim();
    if (!/\s/.test(content) && isGatePath(content, projectDir)) {
      return content;
    }
  }
  return null;
}

function inlineCode(words, command) {
  const code = [];
  for (let position = 1; position < words.length; position += 1) {
    if (INLINE_CODE_FLAGS.has(words[position]) && words[position + 1] !== undefined) {
      code.push(words[position + 1]);
    }
  }
  code.push(...command.heredocs);
  return code;
}

function checkNpm(words) {
  const [, subcommand, ...rest] = words;
  if (subcommand === "pkg" && ["set", "delete"].includes(rest[0])) {
    return "npm pkg changes package.json";
  }
  if (subcommand === "version") {
    return "npm version rewrites package.json";
  }
  if (NPM_DEPENDENCY_COMMANDS.has(subcommand) && rest.some((word) => !word.startsWith("-"))) {
    return "adds, removes or updates a dependency, which rewrites package.json";
  }
  return null;
}

function checkCommand(command, allWords, projectDir, depth) {
  for (const target of command.writes) {
    if (isGatePath(target, projectDir)) return `redirects output into ${target}`;
  }
  const words = commandWords(command);
  const name = baseName(words[0] ?? "");
  const args = words.slice(1);

  if (name === "npm") return checkNpm(words);
  if (name === "tee" && firstGate(operands(words), projectDir)) {
    return `tee writes to ${firstGate(operands(words), projectDir)}`;
  }
  if (
    (name === "sed" || name === "gsed") &&
    args.some((arg) => /^-[a-zA-Z]*i/.test(arg) || arg.startsWith("--in-place"))
  ) {
    const gate = firstGate(args, projectDir);
    if (gate) return `sed edits ${gate} in place`;
  }
  if (name === "perl" && args.some((arg) => /^-[a-zA-Z]*i/.test(arg))) {
    const gate = firstGate(args, projectDir);
    if (gate) return `perl edits ${gate} in place`;
  }
  if (REMOVERS.has(name)) {
    const gate = firstGate(operands(words), projectDir);
    if (gate) return `${name} changes ${gate}`;
  }
  if (COPIERS.has(name)) {
    const destination = operands(words).at(-1);
    if (destination && isGatePath(destination, projectDir))
      return `${name} overwrites ${destination}`;
  }
  if (name === "dd") {
    const output = args.find((arg) => arg.startsWith("of="));
    if (output && isGatePath(output.slice(3), projectDir)) return `dd writes to ${output.slice(3)}`;
  }
  if (
    (name === "prettier" && args.some((arg) => arg === "--write" || arg === "-w")) ||
    (name === "eslint" && args.includes("--fix"))
  ) {
    const gate = firstGate(args, projectDir);
    if (gate) return `${name} rewrites ${gate}`;
  }
  if (
    name === "find" &&
    args.some((arg) => ["-delete", "-exec", "-execdir", "-ok"].includes(arg))
  ) {
    const gate = firstGate(args, projectDir);
    if (gate) return `find changes ${gate}`;
  }
  if (name === "xargs" && args.some((arg) => XARGS_WRITERS.has(baseName(arg)))) {
    const gate = firstGate(allWords, projectDir);
    if (gate) return `xargs may change ${gate}`;
  }
  if (INTERPRETERS.has(name)) {
    for (const code of inlineCode(words, command)) {
      const gate = gateLiteralInCode(code, projectDir);
      if (gate) return `${name} code names ${gate} as a path`;
    }
  }
  if (SHELLS.has(name)) {
    for (const script of inlineCode(words, command)) {
      const reason = findGateWrite(script, projectDir, depth + 1);
      if (reason) return reason;
    }
  }
  return null;
}

// The reason a command writes to a gate file, or null when it does not.
export function findGateWrite(text, projectDir, depth = 0) {
  if (depth > MAX_DEPTH) {
    return "nested too deeply to check";
  }
  const { commands, nested } = parseShell(text);
  for (const inner of nested) {
    const reason = findGateWrite(inner, projectDir, depth + 1);
    if (reason) return reason;
  }
  const allWords = commands.flatMap((command) => [...command.words, ...command.heredocs]);
  for (const command of commands) {
    const reason = checkCommand(command, allWords, projectDir, depth);
    if (reason) return reason;
  }
  return null;
}

// The old rule, used only when a command cannot be parsed.
const LEGACY_GUARDED =
  /eslint\.config\.mjs|tsconfig\.json|tsconfig\.site\.json|tsconfig\.e2e\.json|vitest\.config\.ts|playwright\.config\.ts|prettier\.config\.mjs|\.prettierignore|package\.json|\.claude\/settings\.json|\.claude\/hooks\//;
const LEGACY_WRITES =
  /(^|[^<])>|\btee\b|\bsed +(-[a-zA-Z]* *)*-i|\bpython3?\b|\bnode +-e\b|\bperl\b|\bruby\b|\bcp\b|\bmv\b|\brm\b|\btruncate\b|\bprettier\b.*--write|\beslint\b.*--fix|\bchmod\b|\binstall\b|\bdd\b/;

export function checkCommandText(text, projectDir) {
  try {
    return findGateWrite(text, projectDir);
  } catch {
    return LEGACY_GUARDED.test(text) && LEGACY_WRITES.test(text)
      ? "names a gate file and contains something that writes (the command could not be parsed, so the strict rule applied)"
      : null;
  }
}
