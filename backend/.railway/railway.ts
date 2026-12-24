import { defineRailway, project, service } from "railway/iac";

// This repository manages only its own resources in the environment. Other
// repositories export their own partial name.
// See https://docs.railway.com/infrastructure-as-code#multi-repo-projects
export const partial = "WorkBridge-API";

export default defineRailway(() => {
  const WorkBridge_API = service("WorkBridge-API", {
    start: "waitress-serve --listen=0.0.0.0:$PORT app:app",
    healthcheck: "/api/health",
    healthcheckTimeout: 120,
    // builder from CaC: "NIXPACKS"
  });
  return project("WorkBridge-API", {
    resources: [WorkBridge_API],
  });
});
