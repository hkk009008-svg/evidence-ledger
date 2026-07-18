import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

const root = new URL("..", import.meta.url).pathname;
const dist = join(root, "dist");
const fail = (message) => { throw new Error(`dist check failed: ${message}`); };
const filesUnder = (path) => readdirSync(path).flatMap((name) => {
  const full = join(path, name);
  return statSync(full).isDirectory() ? filesUnder(full) : [full];
});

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
const forbiddenOperations = ["create_ppl_formula_version", "approve_ppl_formula_version", "create_ppl_risk_policy", "approve_ppl_risk_policy", "activate_ppl_policy_pair", "record_ppl_initial_format_ruling", "approve_ppl_offer_import"];

for (const [path, expected] of [[join(root, "src/api/ppl-api.ts"), [...pplReads, ...pplCommands]], [join(root, "src/api/selling-package-api.ts"), [...packageReads, ...packageCommands]]]) {
  const source = readFileSync(path, "utf8");
  const names = [...source.matchAll(/\.rpc\(\s*["']([^"']+)["']/g)].map((match) => match[1]);
  const total = [...source.matchAll(/\.rpc\(/g)].length;
  if (names.length !== total || JSON.stringify(names) !== JSON.stringify(expected)) fail(`RPC inventory mismatch in ${path}`);
  if (forbiddenOperations.some((name) => source.includes(name))) fail(`operations-only RPC in ${path}`);
}

for (const file of builtFiles.filter((path) => path.endsWith(".js"))) {
  const source = readFileSync(file, "utf8");
  if (forbiddenOperations.some((name) => source.includes(name))) fail(`operations-only name in ${file}`);
}

console.log(`dist check passed (${builtFiles.length} files)`);
