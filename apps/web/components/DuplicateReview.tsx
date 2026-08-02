"use client";

import { useEffect, useState } from "react";

import { api, CaseSummary } from "@/lib";

type Candidate = {
  id: string;
  score: number;
  decision: "LINK" | "DISMISS" | null;
  evidence: { explanations: string[] };
  candidate: CaseSummary;
};

export function DuplicateReview({ caseId, caseVersion, token, onDecision }: {
  caseId: string; caseVersion: number; token: string; onDecision: () => Promise<void>;
}) {
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<string | null>(null);

  async function load() {
    try {
      setCandidates(await api<Candidate[]>(`/cases/${caseId}/duplicate-candidates`, {
        headers: { Authorization: `Bearer ${token}` },
      }));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load duplicate candidates");
    }
  }

  useEffect(() => { void load(); }, [caseId, token]);

  async function decide(candidate: Candidate, decision: "LINK" | "DISMISS") {
    const reason = window.prompt(decision === "LINK"
      ? "Why should these reports be linked for human review?"
      : "Why is this not the same household/request?");
    if (!reason || reason.trim().length < 5) return;
    setBusy(candidate.id);
    setError("");
    try {
      await api(`/cases/${caseId}/duplicate-decision`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json",
          "Idempotency-Key": crypto.randomUUID() },
        body: JSON.stringify({ candidate_id: candidate.id, decision, reason: reason.trim(),
          version: caseVersion }),
      });
      await Promise.all([load(), onDecision()]);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to record decision");
    } finally {
      setBusy(null);
    }
  }

  return <section aria-labelledby="duplicate-heading">
    <h2 id="duplicate-heading">Possible duplicate comparison</h2>
    <p className="muted">Scores retrieve candidates only. Compare the evidence and make a recorded
      decision; the platform never merges or rejects a household automatically.</p>
    {!candidates.length && <div className="panel"><h3>No likely duplicates found</h3>
      <p className="muted">Contact, location, household, time, and described needs were checked.</p></div>}
    <div className="queue">{candidates.map(candidate => <article className="panel duplicate-card" key={candidate.id}>
      <div><span className="badge">{Math.round(candidate.score * 100)}% candidate score</span>
        <h3>{candidate.candidate.locality}, {candidate.candidate.district}</h3>
        <p>{candidate.candidate.summary}</p>
        <p className="muted">Household size: {candidate.candidate.household_size}</p></div>
      <div><strong>Why it was suggested</strong><ul>{candidate.evidence.explanations.map(item =>
        <li key={item}>{item}</li>)}</ul>
        {candidate.decision ? <span className="badge">Decision: {candidate.decision}</span> :
          <div className="actions"><button className="btn primary" disabled={busy === candidate.id}
            onClick={() => void decide(candidate, "LINK")}>Link for review</button>
          <button className="btn" disabled={busy === candidate.id}
            onClick={() => void decide(candidate, "DISMISS")}>Dismiss candidate</button></div>}</div>
    </article>)}</div>
    {error && <p className="error" role="alert">{error}</p>}
  </section>;
}
