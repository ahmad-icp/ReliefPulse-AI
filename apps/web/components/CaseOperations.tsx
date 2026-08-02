"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib";

type Triage = { recommended_priority: string; effective_priority: string; rationale: string;
  rules: { code: string; explanation: string }[]; override_reason?: string | null };
type Match = { center_id: string; center_name: string; team_id: string; team_name: string;
  score: number; explanations: string[] };
type Inventory = { inventory_item_id: string; center_id: string; category: string; version: number };

export function CaseOperations({caseId, caseVersion, status, token, onChange}: {
  caseId: string; caseVersion: number; status: string; token: string; onChange: () => Promise<void>;
}) {
  const [triage, setTriage] = useState<Triage | null>(null);
  const [matches, setMatches] = useState<Match[]>([]);
  const [inventory, setInventory] = useState<Inventory[]>([]);
  const [error, setError] = useState("");
  const headers = {Authorization: `Bearer ${token}`};

  useEffect(() => {
    if (["VERIFIED", "MATCHED", "ASSIGNED", "IN_PROGRESS", "DELIVERED", "CLOSED"].includes(status)) {
      void api<Triage>(`/cases/${caseId}/triage`, {headers}).then(setTriage).catch(() => undefined);
    }
  }, [caseId, status, token]);

  async function match() {
    setError("");
    try {
      const [recommendations, stock] = await Promise.all([
        api<Match[]>(`/cases/${caseId}/match`, {method: "POST", headers: {...headers,
          "Idempotency-Key": crypto.randomUUID()}}),
        api<Inventory[]>("/resources/availability", {headers}),
      ]);
      setMatches(recommendations); setInventory(stock); await onChange();
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Matching failed"); }
  }

  async function overridePriority() {
    const priority = window.prompt("Enter P0, P1, P2, or P3", triage?.effective_priority ?? "P2")
      ?.toUpperCase();
    if (!priority || !["P0", "P1", "P2", "P3"].includes(priority)) return;
    const reason = window.prompt("Record the operational reason for this override");
    if (!reason || reason.trim().length < 10) return;
    try {
      const updated = await api<Triage>(`/cases/${caseId}/priority-override`, {method: "POST",
        headers: {...headers, "Content-Type": "application/json",
          "Idempotency-Key": crypto.randomUUID()},
        body: JSON.stringify({version: caseVersion, priority, reason: reason.trim()})});
      setTriage(updated); await onChange();
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Override failed"); }
  }

  async function assign(option: Match) {
    const inventoryRows = inventory.filter(item => item.center_id === option.center_id);
    const inventoryVersions = Object.fromEntries(inventoryRows.map(item =>
      [item.inventory_item_id, item.version]));
    if (inventoryRows.length === 0) { setError("Inventory snapshot is unavailable; rematch."); return; }
    try {
      await api("/assignments", {method: "POST", headers: {...headers,
        "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID()},
        body: JSON.stringify({case_id: caseId, center_id: option.center_id, team_id: option.team_id,
          case_version: caseVersion, inventory_versions: inventoryVersions})});
      setMatches([]); await onChange();
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Assignment failed"); }
  }

  return <section><h2>Operational assessment and matching</h2>
    {triage && <div className="panel"><span className="badge">Effective {triage.effective_priority}</span>
      <h3>Explainable urgency recommendation</h3><p className="muted">{triage.rationale}</p>
      <ul>{triage.rules.map(rule => <li key={rule.code}><strong>{rule.code}</strong> — {rule.explanation}</li>)}</ul>
      {triage.override_reason && <p className="notice">{triage.override_reason}</p>}
      <button className="btn" onClick={() => void overridePriority()}>Override with reason</button></div>}
    {["VERIFIED", "WAITLISTED", "REASSIGNMENT_NEEDED"].includes(status) && <div className="actions">
      <button className="btn primary" onClick={() => void match()}>Find eligible resources</button></div>}
    <div className="queue">{matches.map(option => <article className="panel duplicate-card" key={option.team_id}>
      <div><span className="badge">{Math.round(option.score * 100)}% operational fit</span>
        <h3>{option.team_name}</h3><p>{option.center_name}</p></div>
      <div><ul>{option.explanations.map(item => <li key={item}>{item}</li>)}</ul>
        <button className="btn primary" onClick={() => void assign(option)}>Approve assignment</button></div>
    </article>)}</div>{error && <p className="error" role="alert">{error}</p>}
  </section>;
}
