import { Buffer } from "node:buffer";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { isAbsolute, join, normalize, relative, resolve, sep } from "node:path";
import { pathToFileURL } from "node:url";
import { createScanner, LanguageVariant, SyntaxKind } from "typescript/unstable/ast";
import { loadEnv } from "vite";

const root = new URL("..", import.meta.url).pathname;
const dist = join(root, "dist");
const fail = (message) => { throw new Error(`dist check failed: ${message}`); };
const MAC_BETA_LOOPBACK_ORIGIN = "http://127.0.0.1:54321";
const filesUnder = (path) => readdirSync(path).flatMap((name) => {
  const full = join(path, name);
  return statSync(full).isDirectory() ? filesUnder(full) : [full];
});
const scanSource = (source, path = "guard-fixture.ts") => {
  const scanner = createScanner(true, LanguageVariant.Standard, source);
  const tokens = [];
  const templateBraceDepths = [];
  let braceDepth = 0;
  let previousEnd = -1;

  const appendScannerToken = (kind) => {
    const end = scanner.getTokenEnd();
    if (end <= previousEnd || scanner.isUnterminated()) {
      fail(`source scanner made no progress in ${path}`);
    }
    previousEnd = end;
    tokens.push({
      kind,
      text: scanner.getTokenText(),
      value: scanner.getTokenValue(),
    });
  };

  for (let kind = scanner.scan(); kind !== SyntaxKind.EndOfFile; kind = scanner.scan()) {
    appendScannerToken(kind);
    if (kind === SyntaxKind.TemplateHead) {
      templateBraceDepths.push(braceDepth);
    } else if (kind === SyntaxKind.OpenBraceToken) {
      braceDepth += 1;
    } else if (kind === SyntaxKind.CloseBraceToken) {
      const templateDepth = templateBraceDepths.at(-1);
      if (templateDepth !== undefined && braceDepth === templateDepth) {
        const templateKind = scanner.reScanTemplateToken(false);
        appendScannerToken(templateKind);
        if (templateKind === SyntaxKind.TemplateTail) templateBraceDepths.pop();
      } else {
        braceDepth = Math.max(0, braceDepth - 1);
      }
    }
  }
  return tokens;
};

const tokenIs = (token, kind, value) => token?.kind === kind && (value === undefined || token.value === value);
const dynamicCodeNames = new Set(["eval", "Function"]);
const rawTransportNames = new Set(["fetch", "XMLHttpRequest", "sendBeacon"]);
const isDynamicCodeToken = (token) => dynamicCodeNames.has(token?.value) && (
  tokenIs(token, SyntaxKind.Identifier) || tokenIs(token, SyntaxKind.StringLiteral) ||
  tokenIs(token, SyntaxKind.NoSubstitutionTemplateLiteral)
);

export function assertNoOwnerDynamicCode(source, path = "guard-fixture.ts") {
  assertProductionSourceSafety(source, true, path);
}

const rawHtmlProperty = "dangerouslySetInnerHTML";
const isConstantStringToken = (token) => tokenIs(token, SyntaxKind.StringLiteral) ||
  tokenIs(token, SyntaxKind.NoSubstitutionTemplateLiteral);
const NO_CHILD = Symbol("no-child");
const CLOSED_PRODUCTION_COUNT = 4;
const CLOSED_TRANSITIONS_PER_STATE = 32;
const CLOSED_MATERIALIZED_PER_CODE_UNIT = 32;
const identifierStart = /[A-Za-z_$]/;
const identifierPart = /[A-Za-z0-9_$]/;

class ClosedConstantRecognizer {
  constructor(source) {
    this.source = source;
    this.memo = new Map();
    this.work = 0;
    this.maxWork = CLOSED_PRODUCTION_COUNT * CLOSED_TRANSITIONS_PER_STATE *
      (source.length + 1);
    this.materialized = 0;
    this.maxMaterialized = CLOSED_MATERIALIZED_PER_CODE_UNIT *
      (source.length + 1);
  }

  spend(amount = 1) {
    this.work += amount;
    if (this.work > this.maxWork) {
      fail("closed constant recognition exceeded its input-derived work bound");
    }
  }

  trivia(start) {
    let cursor = start;
    while (cursor < this.source.length) {
      this.spend();
      const character = this.source[cursor];
      if (/\s/u.test(character)) {
        cursor += 1;
        continue;
      }
      if (this.source.startsWith("//", cursor)) {
        const newline = this.source.indexOf("\n", cursor + 2);
        const end = newline < 0 ? this.source.length : newline + 1;
        this.spend(end - cursor);
        cursor = end;
        continue;
      }
      if (this.source.startsWith("/*", cursor)) {
        const close = this.source.indexOf("*/", cursor + 2);
        if (close < 0) return this.source.length;
        this.spend(close + 2 - cursor);
        cursor = close + 2;
        continue;
      }
      break;
    }
    return cursor;
  }

  append(left, right) {
    if (left.length + right.length > this.source.length) {
      fail("closed constant reconstruction exceeds inspected input length");
    }
    return left + right;
  }

  join(values, separator) {
    const length = values.reduce((total, value) => total + value.length, 0) +
      Math.max(0, values.length - 1) * separator.length;
    if (length > this.source.length) {
      fail("closed constant reconstruction exceeds inspected input length");
    }
    return values.join(separator);
  }

  decodeLiteral(start, end, expectedKinds) {
    const literal = this.source.slice(start, end);
    const scanner = createScanner(true, LanguageVariant.Standard, literal);
    const kind = scanner.scan();
    const value = scanner.getTokenValue();
    if (!expectedKinds.has(kind) || scanner.isUnterminated() ||
        scanner.getTokenEnd() !== literal.length ||
        scanner.scan() !== SyntaxKind.EndOfFile) {
      return undefined;
    }
    return value;
  }

  decodeTemplateChunk(start, end) {
    const literal = `\`${this.source.slice(start, end)}\``;
    const scanner = createScanner(true, LanguageVariant.Standard, literal);
    const kind = scanner.scan();
    const value = scanner.getTokenValue();
    if (kind !== SyntaxKind.NoSubstitutionTemplateLiteral ||
        scanner.isUnterminated() || scanner.getTokenEnd() !== literal.length ||
        scanner.scan() !== SyntaxKind.EndOfFile) {
      return undefined;
    }
    return value;
  }

  quoted(start) {
    const quote = this.source[start];
    let cursor = start + 1;
    while (cursor < this.source.length) {
      this.spend();
      const character = this.source[cursor];
      if (character === "\\") {
        cursor += 2;
        continue;
      }
      if (character === quote) {
        const end = cursor + 1;
        const value = this.decodeLiteral(
          start,
          end,
          new Set([SyntaxKind.StringLiteral]),
        );
        return value === undefined ? null : { value, end };
      }
      if (character === "\n" || character === "\r") return null;
      cursor += 1;
    }
    return null;
  }

  frame(kind, start) {
    const common = { kind, start, key: `${kind}:${start}`, child: NO_CHILD };
    if (kind === "expression") {
      return { ...common, state: "first", cursor: start, value: "" };
    }
    if (kind === "atom") {
      return { ...common, state: "start", cursor: start };
    }
    if (kind === "template") {
      return {
        ...common,
        state: "chunk",
        cursor: start + 1,
        chunkStart: start + 1,
        value: "",
      };
    }
    return {
      ...common,
      state: "element-or-end",
      cursor: start + 1,
      values: [],
    };
  }

  remember(key, result) {
    if (this.memo.has(key)) return;
    if (result !== null) {
      this.materialized += result.value.length;
      if (this.materialized > this.maxMaterialized) {
        fail("closed constant recognition exceeded its input-derived value bound");
      }
    }
    this.memo.set(key, result);
  }

  parse(kind, start) {
    const rootKey = `${kind}:${start}`;
    if (this.memo.has(rootKey)) return this.memo.get(rootKey);

    const stack = [this.frame(kind, start)];
    let delivery = NO_CHILD;

    const request = (childKind, childStart) => {
      const key = `${childKind}:${childStart}`;
      if (this.memo.has(key)) {
        delivery = this.memo.get(key);
      } else {
        stack.push(this.frame(childKind, childStart));
      }
    };

    while (stack.length > 0) {
      this.spend();
      const current = stack.at(-1);
      if (delivery !== NO_CHILD) {
        current.child = delivery;
        delivery = NO_CHILD;
      }

      const finish = (result) => {
        stack.pop();
        this.remember(current.key, result);
        delivery = result;
      };
      const takeChild = () => {
        const child = current.child;
        current.child = NO_CHILD;
        return child;
      };

      if (current.kind === "expression") {
        if (current.state === "first") {
          current.state = "after-first";
          request("atom", this.trivia(current.cursor));
          continue;
        }
        if (current.state === "after-first") {
          const child = takeChild();
          if (child === null) {
            finish(null);
            continue;
          }
          current.value = child.value;
          current.cursor = child.end;
          current.state = "operator";
          continue;
        }
        if (current.state === "operator") {
          const operator = this.trivia(current.cursor);
          if (this.source[operator] !== "+") {
            finish({ value: current.value, end: current.cursor });
            continue;
          }
          current.state = "after-next";
          request("atom", this.trivia(operator + 1));
          continue;
        }
        const child = takeChild();
        if (child === null) {
          finish(null);
          continue;
        }
        current.value = this.append(current.value, child.value);
        current.cursor = child.end;
        current.state = "operator";
        continue;
      }

      if (current.kind === "atom") {
        if (current.state === "start") {
          current.cursor = this.trivia(current.cursor);
          const character = this.source[current.cursor];
          if (character === "\"" || character === "'") {
            finish(this.quoted(current.cursor));
            continue;
          }
          if (character === "`") {
            current.state = "forward-child";
            request("template", current.cursor);
            continue;
          }
          if (character === "[") {
            current.state = "forward-child";
            request("array", current.cursor);
            continue;
          }
          if (character === "(") {
            current.state = "parenthesized";
            request("expression", current.cursor + 1);
            continue;
          }
          finish(null);
          continue;
        }
        const child = takeChild();
        if (child === null) {
          finish(null);
          continue;
        }
        if (current.state === "forward-child") {
          finish(child);
          continue;
        }
        const close = this.trivia(child.end);
        if (this.source[close] !== ")") {
          finish(null);
          continue;
        }
        finish({ value: child.value, end: close + 1 });
        continue;
      }

      if (current.kind === "template") {
        if (current.state === "after-expression") {
          const child = takeChild();
          if (child === null) {
            finish(null);
            continue;
          }
          const close = this.trivia(child.end);
          if (this.source[close] !== "}") {
            finish(null);
            continue;
          }
          current.value = this.append(current.value, child.value);
          current.cursor = close + 1;
          current.chunkStart = close + 1;
          current.state = "chunk";
          continue;
        }

        let resolved = false;
        while (current.cursor < this.source.length) {
          this.spend();
          const character = this.source[current.cursor];
          if (character === "\\") {
            current.cursor += 2;
            continue;
          }
          if (character === "`") {
            const chunk = this.decodeTemplateChunk(
              current.chunkStart,
              current.cursor,
            );
            if (chunk === undefined) {
              finish(null);
            } else {
              finish({
                value: this.append(current.value, chunk),
                end: current.cursor + 1,
              });
            }
            resolved = true;
            break;
          }
          if (character === "$" && this.source[current.cursor + 1] === "{") {
            const chunk = this.decodeTemplateChunk(
              current.chunkStart,
              current.cursor,
            );
            if (chunk === undefined) {
              finish(null);
            } else {
              current.value = this.append(current.value, chunk);
              current.state = "after-expression";
              request("expression", current.cursor + 2);
            }
            resolved = true;
            break;
          }
          current.cursor += 1;
        }
        if (!resolved && current.cursor >= this.source.length) finish(null);
        continue;
      }

      if (current.state === "element-or-end") {
        current.cursor = this.trivia(current.cursor);
        if (this.source[current.cursor] === "]") {
          current.cursor += 1;
          current.state = "join";
          continue;
        }
        current.state = "after-element";
        request("expression", current.cursor);
        continue;
      }
      if (current.state === "after-element") {
        const child = takeChild();
        if (child === null) {
          finish(null);
          continue;
        }
        current.values.push(child.value);
        const delimiter = this.trivia(child.end);
        if (this.source[delimiter] === ",") {
          current.cursor = delimiter + 1;
          current.state = "element-or-end";
          continue;
        }
        if (this.source[delimiter] === "]") {
          current.cursor = delimiter + 1;
          current.state = "join";
          continue;
        }
        finish(null);
        continue;
      }
      if (current.state === "join") {
        let cursor = this.trivia(current.cursor);
        if (this.source[cursor] !== ".") {
          finish(null);
          continue;
        }
        cursor = this.trivia(cursor + 1);
        const property = sourceIdentifierAt(
          this.source,
          cursor,
          (amount) => this.spend(amount),
        );
        if (property?.value !== "join") {
          finish(null);
          continue;
        }
        cursor = this.trivia(property.end);
        if (this.source[cursor] !== "(") {
          finish(null);
          continue;
        }
        current.state = "after-separator";
        request("expression", cursor + 1);
        continue;
      }
      const separator = takeChild();
      if (separator === null) {
        finish(null);
        continue;
      }
      const close = this.trivia(separator.end);
      if (this.source[close] !== ")") {
        finish(null);
        continue;
      }
      finish({
        value: this.join(current.values, separator.value),
        end: close + 1,
      });
    }

    return delivery === NO_CHILD ? null : delivery;
  }

  *values() {
    for (let index = 0; index < this.source.length; index += 1) {
      this.spend();
      if (!"\"'`([".includes(this.source[index])) continue;
      const expression = this.parse("expression", index);
      if (expression === null) continue;
      const after = this.trivia(expression.end);
      if (this.source[after] === "+") continue;
      yield expression.value;
    }
  }
}

function closedConstantValues(source) {
  return new ClosedConstantRecognizer(source).values();
}

const sourceIdentifierStart = /^[$_\p{ID_Start}]$/u;
const sourceIdentifierPart = /^[$_\u200C\u200D\p{ID_Continue}]$/u;
const hexDigitValue = (character) => {
  const code = character?.codePointAt(0);
  if (code >= 48 && code <= 57) return code - 48;
  if (code >= 65 && code <= 70) return code - 55;
  if (code >= 97 && code <= 102) return code - 87;
  return -1;
};

function sourceCodePointAt(source, index) {
  if (source[index] === "\\" && source[index + 1] === "u") {
    if (source[index + 2] === "{") {
      let cursor = index + 3;
      let digits = 0;
      let codePoint = 0;
      while (cursor < source.length) {
        const digit = hexDigitValue(source[cursor]);
        if (digit < 0) break;
        digits += 1;
        codePoint = codePoint <= 0x10ffff
          ? codePoint * 16 + digit
          : codePoint;
        cursor += 1;
      }
      if (digits > 0 && source[cursor] === "}") {
        return {
          value: codePoint <= 0x10ffff ? String.fromCodePoint(codePoint) : "",
          end: cursor + 1,
        };
      }
    } else {
      const digits = source.slice(index + 2, index + 6);
      if (digits.length === 4 && [...digits].every((digit) => hexDigitValue(digit) >= 0)) {
        return {
          value: String.fromCodePoint(Number.parseInt(digits, 16)),
          end: index + 6,
        };
      }
    }
  }
  const value = String.fromCodePoint(source.codePointAt(index));
  return { value, end: index + value.length };
}

function sourceIdentifierAt(source, index, spend = () => {}) {
  const value = [];
  let cursor = index;
  while (cursor < source.length) {
    const codePoint = sourceCodePointAt(source, cursor);
    spend(codePoint.end - cursor);
    const identifierPattern = value.length === 0
      ? sourceIdentifierStart
      : sourceIdentifierPart;
    if (!identifierPattern.test(codePoint.value)) break;
    value.push(codePoint.value);
    cursor = codePoint.end;
  }
  return value.length === 0 ? null : { value: value.join(""), end: cursor };
}

function* exactIdentifierValues(source) {
  let index = 0;
  while (index < source.length) {
    const identifier = sourceIdentifierAt(source, index);
    if (identifier !== null) {
      yield identifier.value;
      index = identifier.end;
      continue;
    }

    const first = sourceCodePointAt(source, index);
    let cursor = first.end;
    if (sourceIdentifierPart.test(first.value)) {
      while (cursor < source.length) {
        const next = sourceCodePointAt(source, cursor);
        if (!sourceIdentifierPart.test(next.value)) break;
        cursor = next.end;
      }
    }
    index = cursor;
  }
}
function rejectSourceName(name, allowRpc, path) {
  if (dynamicCodeNames.has(name)) {
    fail(`dynamic code sink is forbidden in ${path}`);
  }
  if (rawTransportNames.has(name)) {
    fail(`raw transport is forbidden in ${path}`);
  }
  if (!allowRpc && name === "rpc") {
    fail(`direct RPC is forbidden in ordinary source ${path}`);
  }
}

export function assertProductionSourceSafety(
  source,
  allowRpc = false,
  path = "guard-fixture.ts",
) {
  for (const name of exactIdentifierValues(source)) {
    rejectSourceName(name, allowRpc, path);
  }
  for (const name of closedConstantValues(source)) {
    rejectSourceName(name, allowRpc, path);
  }
}

export function assertNoRawHtml(source, path = "guard-fixture.ts") {
  const tokens = scanSource(source, path);
  if (tokens.some((token) =>
    tokenIs(token, SyntaxKind.Identifier, rawHtmlProperty))) {
    fail(`${rawHtmlProperty} is forbidden in production source ${path}`);
  }
  for (const value of closedConstantValues(source)) {
    if (value === rawHtmlProperty) {
      fail(`${rawHtmlProperty} is forbidden in production source ${path}`);
    }
  }
}

const compactJwtCandidate = /(?<![A-Za-z0-9_-])([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]*)(?![A-Za-z0-9_-])/g;
const fatalUtf8 = new TextDecoder("utf-8", { fatal: true });

function decodeCanonicalJsonObject(segment) {
  try {
    const bytes = Buffer.from(segment, "base64url");
    if (bytes.toString("base64url") !== segment) return undefined;
    const value = JSON.parse(fatalUtf8.decode(bytes));
    return typeof value === "object" && value !== null && !Array.isArray(value)
      ? value
      : undefined;
  } catch {
    return undefined;
  }
}

function containsContiguousSemanticJwt(source) {
  for (const match of source.matchAll(compactJwtCandidate)) {
    if (decodeCanonicalJsonObject(match[1]) !== undefined &&
        decodeCanonicalJsonObject(match[2]) !== undefined) {
      return true;
    }
  }
  return false;
}

export function containsSemanticJwt(source) {
  if (containsContiguousSemanticJwt(source)) return true;
  for (const value of closedConstantValues(source)) {
    if (containsContiguousSemanticJwt(value)) return true;
  }
  return false;
}

const forbiddenBuilt = [
  /sb_secret_[A-Za-z0-9_-]{16,}/,
  /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/,
  /(?:^|["'])data\//,
  /\.xlsx\b/,
];

export function assertBuiltContentSafety(source, path = "built asset") {
  if (containsSemanticJwt(source) || forbiddenBuilt.some((pattern) => pattern.test(source))) {
    fail(`forbidden built content in ${path}`);
  }
}

const matchingToken = (tokens, openIndex, openKind, closeKind) => {
  let depth = 0;
  for (let index = openIndex; index < tokens.length; index += 1) {
    if (tokenIs(tokens[index], openKind)) depth += 1;
    if (tokenIs(tokens[index], closeKind)) {
      depth -= 1;
      if (depth === 0) return index;
    }
  }
  return -1;
};

export function assertOwnerRpcInventory(source, expected, path = "owner-settings-api.ts") {
  assertProductionSourceSafety(source, true, path);
  const tokens = scanSource(source, path);
  const functions = [];
  for (let index = 0; index < tokens.length - 1; index += 1) {
    if (tokenIs(tokens[index], SyntaxKind.FunctionKeyword) && tokenIs(tokens[index + 1], SyntaxKind.Identifier, "createOwnerSettingsApi")) functions.push(index);
  }
  if (functions.length !== 1) fail(`owner adapter must have one createOwnerSettingsApi function in ${path}`);
  let parametersOpen = functions[0] + 2;
  while (parametersOpen < tokens.length && !tokenIs(tokens[parametersOpen], SyntaxKind.OpenParenToken)) parametersOpen += 1;
  const parametersClose = matchingToken(tokens, parametersOpen, SyntaxKind.OpenParenToken, SyntaxKind.CloseParenToken);
  const exactParameters = [
    [SyntaxKind.Identifier, "invoker"], [SyntaxKind.ColonToken], [SyntaxKind.Identifier, "OwnerSettingsRpcInvoker"],
  ];
  if (parametersClose !== parametersOpen + exactParameters.length + 1 ||
      !exactParameters.every(([kind, value], offset) => tokenIs(tokens[parametersOpen + offset + 1], kind, value))) {
    fail(`owner adapter signature must be exactly (invoker: OwnerSettingsRpcInvoker) in ${path}`);
  }
  let bodyOpen = parametersClose + 1;
  while (bodyOpen < tokens.length && !tokenIs(tokens[bodyOpen], SyntaxKind.OpenBraceToken)) bodyOpen += 1;
  const bodyClose = matchingToken(tokens, bodyOpen, SyntaxKind.OpenBraceToken, SyntaxKind.CloseBraceToken);
  if (parametersClose < 0 || bodyOpen >= tokens.length || bodyClose < 0) fail(`owner adapter function structure is invalid in ${path}`);

  const bindingPattern = [
    [SyntaxKind.ConstKeyword], [SyntaxKind.Identifier, "rpc"], [SyntaxKind.EqualsToken],
    [SyntaxKind.Identifier, "invoker"], [SyntaxKind.DotToken], [SyntaxKind.Identifier, "rpc"],
    [SyntaxKind.DotToken], [SyntaxKind.Identifier, "bind"], [SyntaxKind.OpenParenToken],
    [SyntaxKind.Identifier, "invoker"], [SyntaxKind.CloseParenToken],
  ];
  const bindings = [];
  for (let index = bodyOpen + 1; index <= bodyClose - bindingPattern.length; index += 1) {
    if (bindingPattern.every(([kind, value], offset) => tokenIs(tokens[index + offset], kind, value))) bindings.push(index);
  }
  if (bindings.length !== 1) fail(`owner adapter must have one exact const rpc = invoker.rpc.bind(invoker) binding in ${path}`);

  const binding = bindings[0];
  const bindingIdentifiers = new Set([binding + 1, binding + 5]);
  const bindingInvokerIdentifiers = new Set([binding + 3, binding + 9]);
  const names = [];
  for (let index = bodyOpen + 1; index < bodyClose; index += 1) {
    if (isDynamicCodeToken(tokens[index])) fail(`owner adapter dynamic code sink is forbidden in ${path}`);
    if (tokenIs(tokens[index], SyntaxKind.Identifier, "arguments")) fail(`owner adapter arguments is forbidden in ${path}`);
    if (tokenIs(tokens[index], SyntaxKind.Identifier, "invoker")) {
      if (!bindingInvokerIdentifiers.has(index)) fail(`owner RPC invoker may only appear in its exact binding in ${path}`);
      continue;
    }
    if (!tokenIs(tokens[index], SyntaxKind.Identifier, "rpc")) continue;
    if (bindingIdentifiers.has(index)) continue;
    if (tokenIs(tokens[index - 1], SyntaxKind.DotToken) || tokenIs(tokens[index - 1], SyntaxKind.QuestionDotToken) ||
        !tokenIs(tokens[index + 1], SyntaxKind.OpenParenToken)) {
      fail(`owner RPC binding may not be aliased, passed, returned, or otherwise referenced in ${path}`);
    }
    if (index < binding + bindingPattern.length) fail(`owner RPC call may not precede its binding in ${path}`);
    const name = tokens[index + 2];
    const delimiter = tokens[index + 3];
    if (!tokenIs(name, SyntaxKind.StringLiteral) ||
        (!tokenIs(delimiter, SyntaxKind.CommaToken) && !tokenIs(delimiter, SyntaxKind.CloseParenToken))) {
      fail(`owner RPC callee requires a literal string in ${path}`);
    }
    names.push(name.value);
  }
  if (JSON.stringify(names) !== JSON.stringify(expected)) fail(`RPC inventory mismatch in ${path}`);
  return names;
}

export function assertOwnerImportSafety(source, ownerSource, path = "guard-fixture.ts") {
  const tokens = scanSource(source, path);
  const absoluteMain = normalize(join(root, "src/main.tsx"));
  const workingTreeMain = normalize(resolve(process.cwd(), "src/main.tsx"));
  const normalizedPath = normalize(path.startsWith("web/")
    ? resolve(root, "..", path)
    : isAbsolute(path) ? resolve(path) : resolve(process.cwd(), path));
  const compositionRoot = normalizedPath === absoluteMain || normalizedPath === workingTreeMain;
  let compositionRootEdges = 0;
  const isOwnerAdapterSpecifier = (specifier) => specifier.replaceAll("\\", "/").toLowerCase().includes("owner-settings-api");
  const enforceSpecifier = (specifier, kind, importIndex = -1) => {
    if (ownerSource && !specifier.startsWith(".")) fail(`owner-settings external library import in ${path}`);
    if (ownerSource || !isOwnerAdapterSpecifier(specifier)) return;
    if (kind !== "static" || !compositionRoot || specifier !== "./api/owner-settings-api") {
      fail(`owner-settings import edge in ordinary source ${path}`);
    }
    const exactClause = [
      [SyntaxKind.OpenBraceToken],
      [SyntaxKind.Identifier, "createOwnerSettingsApi"],
      [SyntaxKind.CommaToken],
      [SyntaxKind.TypeKeyword],
      [SyntaxKind.Identifier, "OwnerSettingsRpcInvoker"],
      [SyntaxKind.CloseBraceToken],
      [SyntaxKind.FromKeyword],
      [SyntaxKind.StringLiteral, "./api/owner-settings-api"],
    ];
    if (!exactClause.every(([tokenKind, value], offset) => tokenIs(tokens[importIndex + 1 + offset], tokenKind, value))) {
      fail(`owner-settings composition-root import must use the exact static clause in ${path}`);
    }
    compositionRootEdges += 1;
  };
  for (let index = 0; index < tokens.length; index += 1) {
    if (tokenIs(tokens[index], SyntaxKind.ExportKeyword)) {
      let cursor = index + 1;
      if (tokenIs(tokens[cursor], SyntaxKind.TypeKeyword)) cursor += 1;
      if (tokenIs(tokens[cursor], SyntaxKind.AsteriskToken)) {
        cursor += 1;
        if (tokenIs(tokens[cursor], SyntaxKind.AsKeyword)) cursor += 2;
      } else if (tokenIs(tokens[cursor], SyntaxKind.OpenBraceToken)) {
        cursor = matchingToken(tokens, cursor, SyntaxKind.OpenBraceToken, SyntaxKind.CloseBraceToken) + 1;
      } else {
        continue;
      }
      if (tokenIs(tokens[cursor], SyntaxKind.FromKeyword) && tokenIs(tokens[cursor + 1], SyntaxKind.StringLiteral)) enforceSpecifier(tokens[cursor + 1].value, "export");
      continue;
    }
    if (!tokenIs(tokens[index], SyntaxKind.ImportKeyword)) continue;
    if (tokenIs(tokens[index + 1], SyntaxKind.DotToken)) {
      const viteGlob = tokenIs(tokens[index + 2], SyntaxKind.Identifier, "meta") &&
        tokenIs(tokens[index + 3], SyntaxKind.DotToken) &&
        (tokenIs(tokens[index + 4], SyntaxKind.Identifier, "glob") || tokenIs(tokens[index + 4], SyntaxKind.Identifier, "globEager")) &&
        tokenIs(tokens[index + 5], SyntaxKind.OpenParenToken);
      if (!viteGlob) continue;
      const close = matchingToken(tokens, index + 5, SyntaxKind.OpenParenToken, SyntaxKind.CloseParenToken);
      if (close < 0) fail(`unprovable Vite glob import in ${path}`);
      for (let cursor = index + 6; cursor < close; cursor += 1) {
        if (isConstantStringToken(tokens[cursor])) enforceSpecifier(tokens[cursor].value, "vite-glob");
      }
      continue;
    }
    if (tokenIs(tokens[index + 1], SyntaxKind.OpenParenToken)) {
      if (ownerSource) fail(`owner-settings dynamic import in ${path}`);
      const specifier = tokens[index + 2];
      if (!tokenIs(specifier, SyntaxKind.StringLiteral) && !tokenIs(specifier, SyntaxKind.NoSubstitutionTemplateLiteral)) {
        fail(`unprovable dynamic import in ordinary source ${path}`);
      }
      if (!tokenIs(tokens[index + 3], SyntaxKind.CloseParenToken)) fail(`unprovable dynamic import in ordinary source ${path}`);
      enforceSpecifier(specifier.value, "dynamic");
      continue;
    }
    let specifier;
    if (tokenIs(tokens[index + 1], SyntaxKind.StringLiteral)) {
      specifier = tokens[index + 1].value;
    } else {
      let cursor = index + 1;
      while (cursor < tokens.length && !tokenIs(tokens[cursor], SyntaxKind.SemicolonToken) && !tokenIs(tokens[cursor], SyntaxKind.FromKeyword)) cursor += 1;
      if (!tokenIs(tokens[cursor], SyntaxKind.FromKeyword) || !tokenIs(tokens[cursor + 1], SyntaxKind.StringLiteral)) {
        fail(`unprovable static import in ${path}`);
      }
      specifier = tokens[cursor + 1].value;
    }
    enforceSpecifier(specifier, "static", index);
  }
  if (compositionRoot && compositionRootEdges !== 1) fail(`composition root requires exactly one static owner adapter import in ${path}`);
}

const selectedBuildMode = (args) => {
  if (args.length !== 2 || args[0] !== "--mode" || !["production", "test"].includes(args[1])) {
    fail("exact build mode is required");
  }
  return args[1];
};

const expectedCspForMode = (mode) => {
  const env = loadEnv(mode, root, "VITE_");
  const rawOrigin = env.VITE_SUPABASE_URL;
  if (typeof rawOrigin !== "string" || rawOrigin === "" ||
      typeof env.VITE_SUPABASE_PUBLISHABLE_KEY !== "string" || env.VITE_SUPABASE_PUBLISHABLE_KEY === "") {
    fail("selected public build configuration is missing");
  }
  let url;
  try { url = new URL(rawOrigin); } catch { fail("selected Supabase origin is invalid"); }
  const exactLoopback = rawOrigin === MAC_BETA_LOOPBACK_ORIGIN;
  const validHttps = url.protocol === "https:" && url.username === "" && url.password === "" &&
    url.pathname === "/" && url.search === "" && url.hash === "";
  if (!exactLoopback && !validHttps) fail("selected Supabase origin is invalid");
  const socketProtocol = url.protocol === "http:" ? "ws:" : "wss:";
  return [
    "default-src 'self'",
    "base-uri 'none'",
    "object-src 'none'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self'",
    "font-src 'self'",
    "manifest-src 'self'",
    "worker-src 'self'",
    `connect-src 'self' ${url.origin} ${socketProtocol}//${url.host}`,
  ].join("; ");
};

export function runDistCheck(mode) {
if (!existsSync(join(dist, "index.html"))) fail("missing dist/index.html");
const builtFiles = filesUnder(dist);
if (builtFiles.some((file) => file.endsWith(".map"))) fail("source map present");

const relativeBuiltFiles = builtFiles.map((file) => relative(dist, file).split(sep).join("/")).sort();
const bundleAssets = relativeBuiltFiles
  .filter((file) => /^assets\/[A-Za-z0-9._-]+-[A-Za-z0-9_-]{8,}\.(?:js|css)$/.test(file))
  .map((file) => `/${file}`);
if (!bundleAssets.some((file) => file.endsWith(".js")) || !bundleAssets.some((file) => file.endsWith(".css"))) {
  fail("missing hashed PWA bundle assets");
}
const fixedPwaAssets = [
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/manifest.webmanifest",
  "/offline.html",
];
const expectedPwaAssets = [...bundleAssets, ...fixedPwaAssets].sort();
const pwaAssetManifest = JSON.parse(readFileSync(join(dist, "pwa-assets.json"), "utf8"));
if (JSON.stringify(Object.keys(pwaAssetManifest)) !== JSON.stringify(["schema_version", "cache_name", "assets"])) {
  fail("PWA asset manifest keys changed");
}
if (pwaAssetManifest.schema_version !== 1 || JSON.stringify(pwaAssetManifest.assets) !== JSON.stringify(expectedPwaAssets)) {
  fail("PWA asset manifest allowlist mismatch");
}
const pwaAssetDigests = {};
const pwaContentInventory = expectedPwaAssets.map((asset) => {
  const content = readFileSync(join(dist, asset.slice(1)));
  const contentDigest = createHash("sha256").update(content).digest("hex");
  pwaAssetDigests[asset] = contentDigest;
  return `${asset}\0${contentDigest}\n`;
}).join("");
const pwaDigest = createHash("sha256").update(pwaContentInventory, "utf8").digest("hex").slice(0, 16);
if (pwaAssetManifest.cache_name !== `ppl-static-${pwaDigest}`) fail("PWA cache name is not content-bound");
if (expectedPwaAssets.some((asset) => (
  !asset.startsWith("/")
  || asset.includes("?")
  || asset.includes("#")
  || asset.includes("\\")
  || /(^|\/)(rest|auth|rpc)(\/|$)/i.test(asset)
))) {
  fail("unsafe PWA cache asset");
}

const expectedManifest = {
  background_color: "#0b1f33",
  display: "standalone",
  icons: [
    { purpose: "any maskable", sizes: "192x192", src: "/icons/icon-192.png", type: "image/png" },
    { purpose: "any maskable", sizes: "512x512", src: "/icons/icon-512.png", type: "image/png" },
  ],
  lang: "ko-KR",
  name: "판매 의사결정",
  scope: "/",
  short_name: "판매 판단",
  start_url: "/",
  theme_color: "#0b1f33",
};
if (JSON.stringify(JSON.parse(readFileSync(join(dist, "manifest.webmanifest"), "utf8"))) !== JSON.stringify(expectedManifest)) {
  fail("web app manifest mismatch");
}

for (const size of [192, 512]) {
  const bytes = readFileSync(join(dist, `icons/icon-${size}.png`));
  if (bytes.subarray(0, 8).toString("hex") !== "89504e470d0a1a0a") fail(`icon-${size} is not PNG`);
  if (bytes.readUInt32BE(16) !== size || bytes.readUInt32BE(20) !== size || bytes[24] !== 8 || bytes[25] !== 6) {
    fail(`icon-${size} IHDR mismatch`);
  }
  const chunks = [];
  for (let offset = 8; offset < bytes.length;) {
    const length = bytes.readUInt32BE(offset);
    chunks.push(bytes.subarray(offset + 4, offset + 8).toString("ascii"));
    offset += 12 + length;
  }
  if (JSON.stringify(chunks) !== JSON.stringify(["IHDR", "IDAT", "IEND"])) fail(`icon-${size} contains metadata`);
}

const expectedCsp = expectedCspForMode(mode);
const indexHtml = readFileSync(join(dist, "index.html"), "utf8");
const cspMatches = [...indexHtml.matchAll(/<meta\s+http-equiv="Content-Security-Policy"\s+content="([^"]+)">/g)];
if (cspMatches.length !== 1 || cspMatches[0][1].replaceAll("&#39;", "'") !== expectedCsp) fail("meta CSP mismatch");
if (!indexHtml.includes('<link rel="manifest" href="/manifest.webmanifest"')) fail("manifest link missing");

const offlineHtml = readFileSync(join(dist, "offline.html"), "utf8");
if (!offlineHtml.includes("인터넷 연결이 필요합니다") || /<script\b|supabase|request_id|evaluation_batch|owner_settings/i.test(offlineHtml)) {
  fail("offline shell contains executable or business state");
}
const serviceWorker = readFileSync(join(dist, "sw.js"), "utf8");
if (/__PWA_(?:CACHE_NAME|ASSET_DIGESTS|WORKER_VERSION)__/.test(serviceWorker)) {
  fail("unbound PWA service-worker marker");
}
if (!serviceWorker.includes(`const EXPECTED_CACHE_NAME = ${JSON.stringify(pwaAssetManifest.cache_name)};`)) {
  fail("service-worker cache binding mismatch");
}
if (!serviceWorker.includes(`const EXPECTED_ASSET_DIGESTS_JSON = ${JSON.stringify(JSON.stringify(pwaAssetDigests))};`)) {
  fail("service-worker asset-digest binding mismatch");
}
const workerVersionMatch = serviceWorker.match(/^const EXPECTED_WORKER_VERSION = "([0-9a-f]{64})";$/m);
if (workerVersionMatch === null || !bundleAssets.filter((asset) => asset.endsWith(".js")).some((asset) => (
  readFileSync(join(dist, asset.slice(1)), "utf8").includes(workerVersionMatch[1])
))) {
  fail("service-worker build-version binding mismatch");
}
const workerListeners = [...serviceWorker.matchAll(/self\.addEventListener\("([a-z]+)"/g)].map((match) => match[1]);
if (JSON.stringify(workerListeners) !== JSON.stringify(["install", "activate", "fetch"])) {
  fail("service-worker listener inventory mismatch");
}
for (const forbidden of [
  "SKIP_WAITING",
  "PWA_UPDATE_PREPARE",
  "PWA_UPDATE_READY",
  "PWA_UPDATE_ABORT",
  "skipWaiting",
]) {
  if (serviceWorker.includes(forbidden)) fail(`service-worker live update protocol present: ${forbidden}`);
}
if (/addEventListener\(["'](?:sync|periodicsync|push)["']|indexedDB|localStorage|sessionStorage|WebSocket|EventSource/.test(serviceWorker)) {
  fail("service worker contains persistence or background capability");
}
if ((serviceWorker.match(/cache\.put\(/g) ?? []).length !== 1 || serviceWorker.includes("cache.addAll")) {
  fail("service-worker cache write inventory mismatch");
}

for (const file of builtFiles) {
  const source = readFileSync(file, "utf8");
  assertBuiltContentSafety(source, file);
}

const pplReads = ["get_ppl_decision_capabilities", "get_ppl_command_result", "list_ppl_reference_data", "get_ppl_scenario_requirements", "list_ppl_choice_set_cards", "get_ppl_offer_comparison", "get_ppl_offer_evidence", "get_ppl_revision_history"];
const pplCommands = ["create_ppl_vendor", "revise_ppl_vendor", "create_ppl_choice_set", "revise_ppl_choice_set", "record_ppl_offer_revision", "record_ppl_manual_scenarios", "seal_ppl_offer_evaluation", "record_ppl_owner_decision"];
const packageReads = ["get_selling_package_capabilities", "get_selling_package_command_result", "list_selling_products", "list_selling_case_cards", "list_hs_offer_cards", "get_selling_package_scenario_requirements", "get_selling_package_recommendation", "get_selling_package_evidence", "get_selling_package_revision_history"];
const packageCommands = ["create_selling_case", "revise_selling_case", "record_hs_offer_revision", "record_selling_package_candidate_links", "record_selling_package_manual_scenarios", "seal_selling_package_evaluation", "record_selling_package_owner_decision"];
const ownerReads = ["get_owner_settings_status", "get_owner_settings_draft", "list_owner_policy_versions", "get_owner_settings_command_result"];
const ownerCommands = ["save_owner_settings_field", "review_owner_settings_draft", "activate_owner_settings_draft", "restore_owner_settings_version"];
const forbiddenOperations = ["create_ppl_formula_version", "approve_ppl_formula_version", "create_ppl_risk_policy", "approve_ppl_risk_policy", "activate_ppl_policy_pair", "record_ppl_initial_format_ruling", "approve_ppl_offer_import"];

for (const [path, expected] of [
  [join(root, "src/api/ppl-api.ts"), [...pplReads, ...pplCommands]],
  [join(root, "src/api/selling-package-api.ts"), [...packageReads, ...packageCommands]],
]) {
  const source = readFileSync(path, "utf8");
  const names = [...source.matchAll(/\.rpc\(\s*["']([^"']+)["']/g)].map((match) => match[1]);
  const total = [...source.matchAll(/\.rpc\(/g)].length;
  if (names.length !== total || JSON.stringify(names) !== JSON.stringify(expected)) fail(`RPC inventory mismatch in ${path}`);
  if (forbiddenOperations.some((name) => source.includes(name))) fail(`operations-only RPC in ${path}`);
}

const ownerAdapterPath = join(root, "src/api/owner-settings-api.ts");
const ownerAdapterSource = readFileSync(ownerAdapterPath, "utf8");
assertOwnerRpcInventory(ownerAdapterSource, [...ownerReads, ...ownerCommands], ownerAdapterPath);
if (forbiddenOperations.some((name) => ownerAdapterSource.includes(name))) fail(`operations-only RPC in ${ownerAdapterPath}`);

const productionSources = filesUnder(join(root, "src")).filter((path) => /\.tsx?$/.test(path) && !/\.test\./.test(path));
const rpcAdapterPaths = new Set([
  normalize(join(root, "src/api/ppl-api.ts")),
  normalize(join(root, "src/api/selling-package-api.ts")),
  normalize(join(root, "src/api/owner-settings-api.ts")),
]);
for (const file of productionSources) {
  const source = readFileSync(file, "utf8");
  assertProductionSourceSafety(
    source,
    rpcAdapterPaths.has(normalize(file)),
    file,
  );
  assertNoRawHtml(source, file);
  if (forbiddenOperations.some((name) => source.includes(name))) fail(`operations-only name in ordinary source ${file}`);
}

const ownerSources = productionSources.filter((path) => path.includes("owner-settings"));
const forbiddenOwnerSource = [/\blocalStorage\b/, /\bsessionStorage\b/, /\bindexedDB\b/, /\bCacheStorage\b/, /\bcaches\s*\./, /\bfetch\s*\(/, /\bXMLHttpRequest\b/, /\bsendBeacon\b/, /\bconsole\s*\./, /\blogger\s*\./, /\bserviceWorker\b/, /\bURL\s*\(/, /\bcreateObjectURL\b/, /\banalytics\b/i, /\bscreenshot\b/i];
for (const file of ownerSources) {
  const source = readFileSync(file, "utf8");
  if (forbiddenOwnerSource.some((pattern) => pattern.test(source))) fail(`owner-settings persistence/network sink in ${file}`);
  assertNoOwnerDynamicCode(source, file);
  assertOwnerImportSafety(source, true, file);
}

for (const file of productionSources.filter((path) => !path.includes("owner-settings"))) {
  assertOwnerImportSafety(readFileSync(file, "utf8"), false, file);
}

const manifest = JSON.parse(readFileSync(join(root, "package.json"), "utf8"));
const expectedDependencies = { "@supabase/supabase-js": "2.110.7", react: "19.2.7", "react-dom": "19.2.7" };
if (JSON.stringify(manifest.dependencies) !== JSON.stringify(expectedDependencies)) fail("runtime dependency inventory changed");
const expectedDevDependencies = { "@playwright/test": "1.61.1", "@testing-library/dom": "10.4.1", "@testing-library/jest-dom": "6.9.1", "@testing-library/react": "16.3.2", "@testing-library/user-event": "14.6.1", "@types/node": "26.1.1", "@types/react": "19.2.17", "@types/react-dom": "19.2.3", "@vitejs/plugin-react": "6.0.3", jsdom: "29.1.1", typescript: "7.0.2", vite: "8.1.5", vitest: "4.1.10" };
if (JSON.stringify(manifest.devDependencies) !== JSON.stringify(expectedDevDependencies)) fail("development dependency inventory changed");

for (const file of builtFiles.filter((path) => path.endsWith(".js"))) {
  const source = readFileSync(file, "utf8");
  if (forbiddenOperations.some((name) => source.includes(name))) fail(`operations-only name in ${file}`);
}

console.log(`dist check passed (${builtFiles.length} files)`);
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  runDistCheck(selectedBuildMode(process.argv.slice(2)));
}
