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
  round_number: number;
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

export interface TournamentItem {
  id: string;
  name: string;
  slug: string;
  year: number;
  college_name: string;
  status: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
  is_archived: boolean;
}

export interface DepartmentItem {
  id: string;
  name: string;
  code: string;
  color: string;
  is_active: boolean;
}

export interface VenueItem {
  id: string;
  name: string;
  code: string;
  venue_type: string;
  location: string;
  capacity: number | null;
  under_maintenance: boolean;
  is_active: boolean;
}

export interface ParticipantItem {
  id: string;
  student_id: string;
  full_name: string;
  department: string;
  department_name: string;
  department_code: string;
  gender: string;
  sports_count: number;
}

export interface FixtureBatchItem {
  id: string;
  sport_category: string;
  sport_category_name: string;
  format_used: string;
  draw_seed: string | null;
  is_feasible: boolean;
  status: string;
  quality_report: {
    total_matches?: number;
    scheduled_matches?: number;
    unscheduled_matches?: number;
    min_rest_minutes?: number;
    avg_rest_minutes?: number;
    status_label?: string;
    matches_per_day?: Record<string, number>;
    matches_per_venue?: Record<string, number>;
  };
  conflicts: Array<{ match_code: string; round_label: string; reason: string }>;
  created_at: string;
}

export interface DrawHistoryItem {
  id: string;
  sport_category: string;
  sport_category_name: string;
  seed_value: string;
  is_seeded: boolean;
  verification_hash: string;
  is_approved: boolean;
  created_at: string;
}

export interface BackupRecordItem {
  id: string;
  backup_type: string;
  filename: string;
  size_bytes: number;
  checksum_sha256: string;
  is_validated: boolean;
  status: string;
  notes: string;
  created_at: string;
}

export interface ImportJobItem {
  id: string;
  import_type: string;
  filename: string;
  total_rows: number;
  valid_rows: number;
  error_rows: number;
  imported_rows: number;
  status: string;
  errors: Array<{ row: number; errors: string[] }>;
  created_at: string;
}

export interface StandingItem {
  id: string;
  sport_category: string;
  sport_category_name: string;
  group_name: string;
  team_name: string;
  played: number;
  won: number;
  drawn: number;
  lost: number;
  scored: number;
  conceded: number;
  difference: number;
  points: number;
  rank: number;
}

export interface LeaderboardRow {
  participant_id: string;
  participant__full_name: string;
  participant__department__code: string;
  sport__name: string;
  stat_key: string;
  total: number;
}

