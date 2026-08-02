export type CaseStatus = "RECEIVED"|"NEEDS_REVIEW"|"VERIFIED"|"MATCHED"|"ASSIGNED"|"IN_PROGRESS"|"DELIVERED"|"CLOSED"|"POSSIBLE_DUPLICATE"|"WAITLISTED"|"REASSIGNMENT_NEEDED"|"CANCELLED";
export type DuplicateDecision = "LINK" | "DISMISS";

export interface DuplicateEvidence {
  phone: number;
  location: number;
  name: number;
  household_size: number;
  time_window: number;
  described_needs: number;
  explanations: string[];
}
