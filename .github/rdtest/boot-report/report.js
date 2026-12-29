// TEST ONLY. report.js <name> <folder>
Object.assign(process.env, JSON.parse(require("fs").readFileSync("C:/rdboot/env.json", "utf8")));
const { DefaultArtifactClient } = require("@actions/artifact"), fs = require("fs"), [, , name, dir] = process.argv;
new DefaultArtifactClient().uploadArtifact(name, fs.readdirSync(dir).map(f => dir + "/" + f), dir, { retentionDays: 7 }).then(r => console.log("uploaded", name, r.size), e => { console.log("failed", e.message); process.exit(1); });
