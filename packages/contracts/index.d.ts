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

export type Priority = "P0" | "P1" | "P2" | "P3";
export type AssignmentStatus = "ASSIGNED" | "IN_PROGRESS" | "DELIVERED" | "CLOSED" | "REASSIGNMENT_NEEDED";

export interface MatchRecommendation {
  center_id: string;
  center_name: string;
  team_id: string;
  team_name: string;
  score: number;
  explanations: string[];
}
