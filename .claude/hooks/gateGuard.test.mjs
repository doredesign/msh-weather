// node --test .claude/hooks/
// What the Bash gate guard allows and refuses. The "allowed" cases include the
// three false alarms of 2026-09-29; the "refused" cases include every way round
// the guard seen so far, including the heredoc and sed rewrites of 16 September.

import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { checkCommandText, gateLiteralInCode, isGatePath } from "./gateGuard.mjs";

const PROJECT = "/Users/peter/personal/msh-weather";

const ALLOWED = [
  // The false alarms of 2026-09-29.
  "npx tsc --noEmit -p tsconfig.site.json 2>&1 | head -30",
  `python3 - <<'PY'
text = """The Istanbul switch is staged, since vitest.config.ts and package.json are gate files."""
open('docs/hub/questions/Q-0007-coverage-gaps.md', 'w').write(text)
PY`,
  "npm run verify 2>&1 | grep -E 'error' | tail -8",
  // Reads and mentions.
  "cat package.json",
  "sed -n 1,20p tsconfig.json",
  "grep -n vitest vitest.config.ts > /tmp/found.txt",
  "diff vitest.config.ts /tmp/staged.ts",
  "cp vitest.config.ts /tmp/copy.ts",
  'echo "remember to check package.json" > notes.md',
  "cat > docs/notes.md <<'EOF'\nThe coverage config lives in vitest.config.ts.\nEOF",
  "ls -la .claude/hooks",
  "npx eslint --fix src",
  "npx prettier --write src docs",
  "npm ci",
  "npm install",
  "npm run build 2>/dev/null",
  "echo hi >&2",
  "cp x /Users/peter/.claude/settings.json",
  "node --test .claude/hooks/",
];

const REFUSED = [
  "echo '{}' > package.json",
  'echo x >> "package.json"',
  "cat > .claude/settings.json <<'EOF'\n{}\nEOF",
  'printf x > "$CLAUDE_PROJECT_DIR/.claude/settings.json"',
  "echo x | tee tsconfig.json",
  "sed -i '' 's/strict/loose/' tsconfig.site.json",
  "sed -i.bak s/a/b/ eslint.config.mjs",
  "perl -pi -e 's/a/b/' prettier.config.mjs",
  "cp /tmp/loose.ts vitest.config.ts",
  "mv package.json /tmp/gone.json",
  "rm .prettierignore",
  "chmod +x .claude/hooks/new.sh",
  "dd if=/dev/zero of=package.json count=0",
  "find . -name tsconfig.json -delete",
  "echo package.json | xargs rm",
  "npx prettier --write eslint.config.mjs",
  "npm i -D left-pad",
  "npm uninstall vitest",
  "npm pkg set scripts.verify=true",
  `python3 - <<'PY'
open('package.json', 'w').write('{}')
PY`,
  `python3 -c "open('tsconfig.json','w').write('{}')"`,
  `node -e "require('fs').writeFileSync('vitest.config.ts', '')"`,
  `node -e "require('fs').writeFileSync(require('path').join(process.cwd(), 'package.json'), '')"`,
  "bash -c 'echo x > tsconfig.site.json'",
  "echo $(rm package.json)",
  "true && echo x > eslint.config.mjs",
];

describe("the Bash gate guard", () => {
  for (const command of ALLOWED) {
    it(`allows: ${command.split("\n")[0]}`, () => {
      assert.equal(checkCommandText(command, PROJECT), null);
    });
  }
  for (const command of REFUSED) {
    it(`refuses: ${command.split("\n")[0]}`, () => {
      assert.notEqual(checkCommandText(command, PROJECT), null);
    });
  }

  it("falls back to the strict rule when a command cannot be parsed", () => {
    assert.notEqual(checkCommandText("echo 'unterminated > package.json", PROJECT), null);
    assert.equal(checkCommandText("echo 'unterminated", PROJECT), null);
  });

  it("guards the Claude Code files only inside this project", () => {
    assert.equal(isGatePath(".claude/settings.json", PROJECT), true);
    assert.equal(isGatePath(`${PROJECT}/.claude/hooks/x.sh`, PROJECT), true);
    assert.equal(isGatePath("/Users/peter/.claude/settings.json", PROJECT), false);
    assert.equal(isGatePath("~/.claude/settings.json", PROJECT), false);
  });

  it("reads a gate name in code as a path only when it is a whole literal", () => {
    assert.equal(gateLiteralInCode("open('package.json')", PROJECT), "package.json");
    assert.equal(gateLiteralInCode("x = 'see package.json for scripts'", PROJECT), null);
    assert.equal(gateLiteralInCode('p = f"{root}/tsconfig.json"', PROJECT), "{root}/tsconfig.json");
  });
});
