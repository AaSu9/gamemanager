export interface UserProfile {
  id: string;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  role: "ADMIN" | "EDITOR" | "VIEWER";
  is_active: boolean;
}

export interface DashboardStats {
  tournament: {
    id: string;
    name: string;
    year: number;
    college_name: string;
    status: string;
    start_date: string;
    end_date: string;
    ranking_methodology: string;
  } | null;
  totals: {
    sports: number;
    departments: number;
    teams: number;
    participants: number | null;
    matches: number;
    upcoming: number;
    live: number;
    completed: number;
    postponed: number;
    pending_approvals: number | null;
  };
}

export interface SportItem {
  id: string;
  name: string;
  slug: string;
  icon: string;
  accent_color: string;
  competition_type: string;
  scoring_type: string;
  default_format: string;
  default_match_duration_min: number;
  players_on_field: number;
  is_active: boolean;
}

export interface SportCategoryItem {
  id: string;
  tournament: string;
  sport: string;
  sport_name: string;
  sport_accent: string;
  scoring_type: string;
  name: string;
  category: string;
  tournament_format: string;
  registration_count: number;
}

export interface MatchParticipantItem {
  id: string;
  slot: number;
  registration: string | null;
  display_name: string;
  department_code: string;
  placeholder_label: string;
  score_display: string;
  is_winner: boolean;
}

export interface MatchItem {
  id: string;
  match_code: string;
  tournament: string;
  sport_category: string;
  sport_category_name: string;
  sport_name: string;
  sport_accent: string;
  scoring_type: string;
  stage: string;
  round_label: string;
  venue_name: string;
  scheduled_date: string | null;
  start_time: string | null;
  end_time: string | null;
  status: string;
  is_bye: boolean;
  live_score_data: Record<string, unknown>;
  official_score_data: Record<string, unknown>;
  winner_name: string;
  is_draw: boolean;
  participants: MatchParticipantItem[];
}

export interface DepartmentRankingItem {
  id: string;
  department_name: string;
  department_code: string;
  department_color: string;
  gold: number;
  silver: number;
  bronze: number;
  fourth: number;
  total_medals: number;
  total_points: number;
  rank: number;
}

export interface AwardItem {
  id: string;
  sport_category_name: string;
  award_type: string;
  title: string;
  team_name: string;
  participant_name: string;
  department_code: string;
}

export interface ResultSubmissionItem {
  id: string;
  match: string;
  match_code: string;
  sport_name: string;
  submitted_by_username: string;
  status: string;
  scoring_type: string;
  score_data: Record<string, unknown>;
  winner: string | null;
  winner_name: string;
  is_draw: boolean;
  is_correction: boolean;
  correction_reason: string;
  created_at: string;
}
