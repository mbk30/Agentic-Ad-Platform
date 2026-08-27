import React from "react";
import AgentPanel from "../components/AgentPanel";

// The full-page "Ask the agent" view -- same AgentPanel that's embedded
// compactly in Overview, just given the whole page and full history.
export default function Agent({ user, setBackendOk }) {
  return <AgentPanel user={user} setBackendOk={setBackendOk} />;
}
