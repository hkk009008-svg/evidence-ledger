import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { createScanner, LanguageVariant, SyntaxKind } from "typescript/unstable/ast";

const root = new URL("..", import.meta.url).pathname;
const dist = join(root, "dist");
const fail = (message) => { throw new Error(`dist check failed: ${message}`); };
const filesUnder = (path) => readdirSync(path).flatMap((name) => {
  const full = join(path, name);
  return statSync(full).isDirectory() ? filesUnder(full) : [full];
});
const scanSource = (source) => {
  const scanner = createScanner(true, LanguageVariant.Standard, source);
  const tokens = [];
  for (let kind = scanner.scan(); kind !== SyntaxKind.EndOfFile; kind = scanner.scan()) {
    tokens.push({ kind, text: scanner.getTokenText(), value: scanner.getTokenValue() });
  }
  return tokens;
};

const tokenIs = (token, kind, value) => token?.kind === kind && (value === undefined || token.value === value);
const dynamicCodeNames = new Set(["eval", "Function"]);
const isDynamicCodeToken = (token) => dynamicCodeNames.has(token?.value) && (
  tokenIs(token, SyntaxKind.Identifier) || tokenIs(token, SyntaxKind.StringLiteral) ||
  tokenIs(token, SyntaxKind.NoSubstitutionTemplateLiteral)
);

export function assertNoOwnerDynamicCode(source, path = "guard-fixture.ts") {
  if (scanSource(source).some(isDynamicCodeToken)) fail(`owner-settings dynamic code sink in ${path}`);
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
  const tokens = scanSource(source);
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
  const tokens = scanSource(source);
  const enforceSpecifier = (specifier) => {
    if (ownerSource && !specifier.startsWith(".")) fail(`owner-settings external library import in ${path}`);
    if (!ownerSource && specifier.includes("owner-settings-api")) fail(`owner-settings import edge in ordinary source ${path}`);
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
      if (tokenIs(tokens[cursor], SyntaxKind.FromKeyword) && tokenIs(tokens[cursor + 1], SyntaxKind.StringLiteral)) enforceSpecifier(tokens[cursor + 1].value);
      continue;
    }
    if (!tokenIs(tokens[index], SyntaxKind.ImportKeyword)) continue;
    if (tokenIs(tokens[index + 1], SyntaxKind.DotToken)) continue;
    if (tokenIs(tokens[index + 1], SyntaxKind.OpenParenToken)) {
      if (ownerSource) fail(`owner-settings dynamic import in ${path}`);
      const specifier = tokens[index + 2];
      if (!tokenIs(specifier, SyntaxKind.StringLiteral) && !tokenIs(specifier, SyntaxKind.NoSubstitutionTemplateLiteral)) {
        fail(`unprovable dynamic import in ordinary source ${path}`);
      }
      if (specifier.value.includes("owner-settings-api")) fail(`owner-settings import edge in ordinary source ${path}`);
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
    enforceSpecifier(specifier);
  }
}

export function runDistCheck() {
if (!existsSync(join(dist, "index.html"))) fail("missing dist/index.html");
const builtFiles = filesUnder(dist);
if (builtFiles.some((file) => file.endsWith(".map"))) fail("source map present");

const forbiddenBuilt = [
  /[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}/,
  /sb_secret_[A-Za-z0-9_-]{16,}/,
  /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/,
  /dangerouslySetInnerHTML/,
  /(?:^|["'])data\//,
  /\.xlsx\b/,
];
for (const file of builtFiles) {
  const source = readFileSync(file, "utf8");
  if (forbiddenBuilt.some((pattern) => pattern.test(source))) fail(`forbidden content in ${file}`);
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
for (const file of productionSources) {
  const source = readFileSync(file, "utf8");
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

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) runDistCheck();
