// Bundle full license texts alongside esbuild's preserved legal comments.
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
const {packages} = JSON.parse(readFileSync("package-lock.json", "utf8"));
const notices = [readFileSync("elements/LICENSE", "utf8")];
for (const [dir, pkg] of Object.entries(packages)) {
  if (!dir || pkg.dev || dir.startsWith("node_modules/@esbuild/")) continue;
  const license = readdirSync(dir).find(file => /^licen[cs]e(\.|$)/i.test(file));
  if (!license) throw Error("License missing for " + dir);
  notices.push(dir.slice("node_modules/".length) + " " + pkg.version + "\n" +
    readFileSync(dir + "/" + license, "utf8"));
}
writeFileSync("../web/licenses.txt", notices.join("\n\n"));
