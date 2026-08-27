import React, { useState } from "react";
import { FiSend, FiCheckCircle, FiXCircle, FiAlertCircle, FiZap, FiLoader, FiArrowRight } from "react-icons/fi";
import { api } from "../api";

const ACTION_LABEL = {
  create_campaign: "New campaign",
  adjust_budget_ceiling: "Budget change",
  approve_held_campaign: "Approve",
  reject_held_campaign: "Reject",
  stop_campaign: "Stop campaign",
  resume_campaign: "Resume campaign",
};

const EXAMPLES = [
  "Start a campaign for UrbanThreads, keep it under Rs 30,000/day",
  "Raise the Saddar Food Street campaign's ceiling to Rs 25,000/day",
  "Pause the Centaurus Mall campaign",
  "Approve anything that's currently held for approval",
];

/* The one place "ask the agent" is implemented -- Agent.jsx (the full
   nav page) and Overview.jsx (a compact embed) both render this, so the
   propose -> confirm -> execute flow only exists once. compact trims the
   copy, shows fewer example chips, and only renders the latest turn
   inline (with a link to the full page for the rest) so it fits into a
   dashboard card instead of owning the whole page. */
export default function AgentPanel({ user, setBackendOk, compact = false, onNavigate }) {
  const [prompt, setPrompt] = useState("");
  const [messages, setMessages] = useState([]); // plain {role, content} history sent back to the model
  const [turns, setTurns] = useState([]); // richer turns for display, newest first
  const [busy, setBusy] = useState(false);

  async function submit(text) {
    const promptText = (text ?? prompt).trim();
    if (!promptText || busy) return;
    setPrompt("");
    setBusy(true);

    const turnId = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setTurns((prev) => [{ id: turnId, prompt: promptText, status: "thinking" }, ...prev]);

    try {
      const historyForThisCall = messages;
      const result = await api.agentInterpret(promptText, historyForThisCall);
      setBackendOk(true);
      setMessages((prev) => [
        ...prev,
        { role: "user", content: promptText },
        { role: "assistant", content: result.reply || "" },
      ]);
      const hasActions = result.actions && result.actions.length > 0;
      setTurns((prev) => prev.map((t) => (t.id === turnId ? {
        ...t,
        status: hasActions ? "proposed" : "clarifying",
        reply: result.reply,
        mode: result.mode,
        actions: (result.actions || []).map((a) => ({ ...a, execResult: null })),
      } : t)));
    } catch (e) {
      setBackendOk(e.status !== undefined ? true : false);
      setTurns((prev) => prev.map((t) => (t.id === turnId ? { ...t, status: "error", error: e.message } : t)));
    } finally {
      setBusy(false);
    }
  }

  async function confirmTurn(turnId) {
    setTurns((prev) => prev.map((t) => (t.id === turnId ? { ...t, status: "executing" } : t)));
    const turn = turns.find((t) => t.id === turnId);
    if (!turn) return;
    const runnable = turn.actions.filter((a) => a.valid);
    try {
      const { results } = await api.agentExecute(runnable.map((a) => ({ type: a.type, params: a.params })));
      setBackendOk(true);
      let i = 0;
      setTurns((prev) => prev.map((t) => {
        if (t.id !== turnId) return t;
        return {
          ...t,
          status: "done",
          actions: t.actions.map((a) => (a.valid ? { ...a, execResult: results[i++] } : a)),
        };
      }));
    } catch (e) {
      setTurns((prev) => prev.map((t) => (t.id === turnId ? { ...t, status: "error", error: e.message } : t)));
    }
  }

  function cancelTurn(turnId) {
    setTurns((prev) => prev.map((t) => (t.id === turnId ? { ...t, status: "cancelled" } : t)));
  }

  const visibleTurns = compact ? turns.slice(0, 1) : turns;
  const examples = compact ? EXAMPLES.slice(0, 2) : EXAMPLES;
  const hiddenCount = turns.length - visibleTurns.length;

  return (
    <div>
      <div className="card" style={{ padding: compact ? "16px 20px" : "20px 24px", marginBottom: 20 }}>
        {/* Only the embedded copy needs a heading -- on the full page the
            page header already says "Ask the agent", and repeating it put
            the same words twice within 60px of each other. Icon uses the
            chrome accent, never series-blue: blue means "digital channel"
            everywhere else in this UI. */}
        {compact && (
          <div className="section-title" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
            <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <FiZap color="var(--accent)" /> Ask the agent
            </span>
            {onNavigate && (
              <button className="instruction-toggle" onClick={() => onNavigate("agent")}>
                Full view <FiArrowRight size={11} style={{ verticalAlign: -1 }} />
              </button>
            )}
          </div>
        )}
        <div className="section-sub">
          {compact ? (
            "Tell it what to do in plain language -- it proposes exactly what it would do and waits for your confirmation."
          ) : (
            <>
              Describe what you want in plain language. It'll propose exactly what it would do and
              wait for you to confirm before anything real happens{user?.role === "client" ? "" : " — for any business you manage"}.
              Runs on a small built-in parser by default; add a real API key on the backend for full
              natural-language understanding.
            </>
          )}
        </div>

        <form
          className="agent-input-row"
          onSubmit={(e) => { e.preventDefault(); submit(); }}
        >
          <textarea
            className="agent-textarea"
            placeholder="e.g. Boost UrbanThreads in Lahore malls this weekend, cap it at Rs 30,000/day"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); }
            }}
            rows={compact ? 1 : 2}
          />
          <button className="btn" type="submit" disabled={busy || !prompt.trim()}>
            {busy ? <FiLoader className="spin" size={14} /> : <FiSend size={14} />} Send
          </button>
        </form>

        {turns.length === 0 && (
          <div className="agent-examples">
            {examples.map((ex) => (
              <button key={ex} className="chip-filter" type="button" onClick={() => submit(ex)}>{ex}</button>
            ))}
          </div>
        )}
      </div>

      {visibleTurns.map((t) => (
        <div className="card agent-turn" key={t.id}>
          <div className="agent-turn-prompt">{t.prompt}</div>

          {t.status === "thinking" && (
            <div className="agent-thinking"><FiLoader className="spin" size={13} /> Thinking…</div>
          )}

          {t.status === "error" && (
            <div className="api-banner err" style={{ marginTop: 10 }}>{t.error}</div>
          )}

          {t.mode && (t.status !== "error") && (
            <span className={`exec-mode-pill ${t.mode === "model" ? "automated" : "recommend"}`} style={{ marginBottom: 8, display: "inline-block" }}>
              {t.mode === "model" ? "Claude" : "Built-in parser"}
            </span>
          )}

          {t.reply && (t.status !== "error") && <div className="agent-reply">{t.reply}</div>}

          {t.actions && t.actions.length > 0 && (
            <div className="agent-actions">
              {t.actions.map((a, i) => (
                <div className={`agent-action-card ${a.valid ? "" : "invalid"}`} key={i}>
                  <div className="agent-action-main">
                    <span className="agent-action-type">{ACTION_LABEL[a.type] || a.type}</span>
                    <span className="agent-action-summary">
                      {a.valid ? a.summary : a.issue}
                    </span>
                  </div>
                  {a.execResult && (
                    <div className={`agent-action-result ${a.execResult.status}`}>
                      {a.execResult.status === "ok" ? <FiCheckCircle size={13} /> : <FiXCircle size={13} />}
                      {a.execResult.message}
                    </div>
                  )}
                  {!a.valid && !a.execResult && <FiAlertCircle size={14} color="var(--status-warning)" />}
                </div>
              ))}
            </div>
          )}

          {t.status === "proposed" && t.actions.some((a) => a.valid) && (
            <div className="agent-turn-buttons">
              <button className="btn secondary" onClick={() => confirmTurn(t.id)}>
                <FiCheckCircle size={14} /> Confirm & run
              </button>
              <button className="btn ghost" onClick={() => cancelTurn(t.id)}>
                <FiXCircle size={14} /> Cancel
              </button>
            </div>
          )}
          {t.status === "proposed" && !t.actions.some((a) => a.valid) && (
            <div className="agent-turn-buttons">
              <span className="field-help">Nothing here can actually be run — see the notes above.</span>
            </div>
          )}

          {t.status === "executing" && (
            <div className="agent-thinking"><FiLoader className="spin" size={13} /> Running…</div>
          )}

          {t.status === "cancelled" && <div className="field-help" style={{ marginTop: 8 }}>Cancelled — nothing was run.</div>}
        </div>
      ))}

      {compact && hiddenCount > 0 && onNavigate && (
        <div style={{ textAlign: "center", marginBottom: 20 }}>
          <button className="instruction-toggle" onClick={() => onNavigate("agent")}>
            View {hiddenCount} earlier {hiddenCount === 1 ? "exchange" : "exchanges"} in full agent view <FiArrowRight size={11} style={{ verticalAlign: -1 }} />
          </button>
        </div>
      )}
    </div>
  );
}
