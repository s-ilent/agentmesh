// Explicitly provision the official compiled npm module separately.
// No npm install or network operation is performed by this script.
const fs = require("node:fs");
const path = require("node:path");
async function main() {
  if (process.argv.length !== 5) throw Error("Usage: node validate_khronos.cjs /absolute/path/to/gltf-validator file.glb report.json");
  const [modulePath, asset, report] = process.argv.slice(2);
  if (!path.isAbsolute(modulePath)) throw Error("Absolute module path required");
  const validator = require(modulePath);
  const bytes = new Uint8Array(fs.readFileSync(asset));
  const result = await validator.validateBytes(bytes, {uri:path.basename(asset), maxIssues:0});
  fs.writeFileSync(report, JSON.stringify(result,null,2));
  console.log(JSON.stringify({validatorVersion:result.validatorVersion,issues:result.issues},null,2));
  if (result.issues.numErrors > 0) process.exitCode = 1;
}
main().catch(e => {console.error(String(e));process.exitCode=2;});
