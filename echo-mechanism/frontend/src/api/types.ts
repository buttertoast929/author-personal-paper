export type UserRole = "user" | "admin";
export type Visibility = "private" | "selected" | "public";
export type TimePrecision = "unknown" | "year" | "month" | "day";

export interface User {
  id: string;
  email: string;
  username: string;
  display_name: string;
  role: UserRole;
  timezone: string;
  bio: string | null;
  is_active: boolean;
  created_at: string;
}

export interface SessionResponse {
  user: User;
  csrf_token: string;
}

export interface Author {
  display_name: string;
  username: string;
}

export interface ContentTime {
  precision: TimePrecision;
  year: number | null;
  month: number | null;
  day: number | null;
}

export interface OriginManagement {
  lifecycle_status: string;
  moderation_status: string;
  authorization_status: string;
  visibility: Visibility;
  is_anonymous: boolean;
  content_time_precision: string;
  members: Author[];
}

export interface OriginSummary {
  id: string;
  title: string;
  excerpt: string;
  source_type: string;
  is_anonymous: boolean;
  author: Author | null;
  content_time: ContentTime;
  publish_at: string | null;
  published_at: string | null;
  created_at: string;
  echo_count: number;
  tags: string[];
}

export interface OriginDetail extends OriginSummary {
  body: string;
  digitized_at: string | null;
  is_owner: boolean;
  can_manage: boolean;
  management: OriginManagement | null;
}

export interface OriginListResponse {
  items: OriginSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface MyOriginListResponse {
  items: OriginDetail[];
  total: number;
  limit: number;
  offset: number;
}

export interface EchoManagement {
  lifecycle_status: string;
  moderation_status: string;
  visibility: Visibility;
  is_anonymous: boolean;
  members: Author[];
}

export interface Echo {
  id: string;
  origin_id: string;
  parent_echo_id: string | null;
  body: string;
  is_anonymous: boolean;
  author: Author | null;
  depth: number;
  created_at: string;
  publish_at: string;
  published_at: string | null;
  is_mine: boolean;
  can_manage: boolean;
  is_due: boolean;
  management: EchoManagement | null;
  children: Echo[];
}

export interface EchoTreeResponse {
  origin_id: string;
  items: Echo[];
  total: number;
  root_total: number;
  limit: number;
  offset: number;
  max_depth: number;
}

export interface EchoListResponse {
  items: Echo[];
  total: number;
  limit: number;
  offset: number;
}

export interface Authorization {
  id: string;
  origin_id: string;
  origin_title: string | null;
  scope: string;
  status: string;
  granted_at: string;
  expires_at: string | null;
  revoked_at: string | null;
  revocation_reason: string | null;
  evidence_ref: string | null;
  created_at: string;
  updated_at: string;
}

export interface AuthorizationListResponse {
  items: Authorization[];
  total: number;
}

export interface AdminOverview {
  users: User[];
  pending_origins: OriginDetail[];
  pending_echoes: Echo[];
  total_users: number;
  total_origins: number;
  total_echoes: number;
}

export interface DiscoveryWeights {
  unanswered: number;
  historical_distance: number;
  topic_preference: number;
  long_undiscovered: number;
  anniversary: number;
  random_exploration: number;
}

export interface WeightRule {
  key: string;
  label: string;
  weight: number;
  default_weight: number;
  description: string;
}

export interface DiscoveryRules {
  version: string;
  weights: DiscoveryWeights;
  default_weights: DiscoveryWeights;
  recent_view_window_hours: number;
  long_undiscovered_days: number;
  history_distance_years: number;
  max_topic_preferences: number;
  components: WeightRule[];
  steps: string[];
  notes: string[];
}

export interface PoolRecommendation {
  score: number;
  components: Record<string, number>;
  weighted: Record<string, number>;
  reasons: string[];
}

export interface PoolOrigin extends OriginSummary {
  is_anniversary: boolean;
  recommendation: PoolRecommendation | null;
}

export interface DiscoveryPoolResponse {
  items: PoolOrigin[];
  total: number;
  limit: number;
  offset: number;
  mode: string;
  seed: string;
  generated_at: string;
  reference_date: string;
  weights: DiscoveryWeights;
  filtered_total: number;
  excluded_recent: number;
}

export interface TagCount {
  name: string;
  count: number;
}

export interface TagListResponse {
  items: TagCount[];
  total: number;
}

export interface TopicPreferencesResponse {
  tags: string[];
}
