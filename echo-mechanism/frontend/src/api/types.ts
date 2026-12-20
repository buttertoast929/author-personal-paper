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

export type InvitationStatus = "pending" | "accepted" | "expired" | "revoked";
export type InvitationResourceType = "origin" | "echo";

export interface Invitation {
  id: string;
  resource_type: InvitationResourceType;
  resource_id: string;
  origin_id: string;
  echo_id: string | null;
  resource_title: string;
  status: InvitationStatus;
  permission: "view";
  max_uses: number;
  accepted_count: number;
  created_at: string;
  expires_at: string;
  accepted_at: string | null;
  revoked_at: string | null;
}

export interface InvitationCreated extends Invitation {
  invite_code: string;
  invite_path: string;
}

export interface InvitationListResponse {
  items: Invitation[];
  total: number;
  limit: number;
  offset: number;
}

export interface InvitationAcceptResult {
  status: "accepted";
  resource_type: InvitationResourceType;
  resource_id: string;
  origin_id: string;
  echo_id: string | null;
  message: string;
}

export interface InvitationDeclineResult {
  status: "revoked";
  message: string;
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

export interface ArchiveImportRequest {
  manifest_path: string;
  output_dir: string;
  input_dir?: string | null;
  ocr_data_dir?: string | null;
}

export interface ArchiveFailure {
  page_index: number;
  page_id: string | null;
  source_file: string | null;
  stage: string;
  error_code: string;
  message: string;
}

export interface ArchivePreviewPage {
  page_index: number;
  page_id: string;
  source_file: string | null;
  page_type: string | null;
  classification_confidence: number | null;
  region_count: number;
  proofread_status: string;
  historical_date: ContentTime;
  upstream_auth_label: string | null;
  status: "new" | "duplicate";
  existing_page_record_id: string | null;
}

export interface ArchivePreview {
  manifest_name: string;
  manifest_sha256: string;
  manifest_version: string;
  preview_token: string;
  total_pages: number;
  new_pages: number;
  duplicate_pages: number;
  failed_pages: number;
  pages: ArchivePreviewPage[];
  failures: ArchiveFailure[];
}

export interface ArchiveSource {
  id: string;
  operator_user_id: string | null;
  manifest_name: string;
  manifest_sha256: string;
  manifest_version: string;
  manifest_pages: number;
  imported_pages: number;
  duplicate_pages: number;
  failed_pages: number;
  created_at: string;
}

export interface ArchiveImportDetail extends ArchiveSource {
  failures: ArchiveFailure[];
}

export interface ArchiveSourceListResponse {
  items: ArchiveSource[];
  total: number;
  limit: number;
  offset: number;
}

export interface ArchiveBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface ArchiveFileOut {
  id: string;
  role: "original" | "page" | "region";
  ordinal: number;
  display_name: string;
  media_type: string;
  size_bytes: number;
  sha256: string;
  box: ArchiveBox | null;
}

export interface ArchiveTextOut {
  kind: string;
  text: string;
  blocks: unknown[] | null;
  engine: string | null;
  external_status: string | null;
  upstream_updated_at: string | null;
  created_at: string;
}

export interface ArchivePageSummary {
  id: string;
  source_id: string;
  page_id: string;
  source_file: string;
  processed_file: string;
  page_type: string;
  classification_confidence: number | null;
  region_source: string;
  region_count: number;
  historical_date: ContentTime;
  proofread_status: string;
  review_status: string;
  authorization_status: string;
  visibility: string;
  upstream_ocr_status: string | null;
  upstream_manual_review_status: string | null;
  upstream_authorization_status: string | null;
  upstream_auth_label: string | null;
  created_at: string;
}

export interface ArchivePageDetail extends ArchivePageSummary {
  manifest_name: string;
  manifest_sha256: string;
  classification_features: Record<string, unknown> | null;
  preprocess: Record<string, unknown> | null;
  files: ArchiveFileOut[];
  ocr_raw: ArchiveTextOut | null;
  ocr_current?: ArchiveOcrRun | null;
  proofread: ArchiveTextOut | null;
}

export type ArchiveOcrSourceType = "page" | "original" | "region";
export type ArchiveOcrRunStatus = "succeeded" | "failed" | "timeout";

export interface ArchiveOcrRun {
  id: string;
  archive_page_id: string;
  archive_file_id: string;
  input_sha256: string;
  input_media_type: string;
  source_type: ArchiveOcrSourceType;
  page_id: string;
  region_id: string | null;
  region_ordinal: number | null;
  version_no: number;
  provider: string;
  model: string;
  model_version: string | null;
  prompt_version: string | null;
  raw_text: string;
  raw_response: string | null;
  blocks: Record<string, unknown>[] | null;
  uncertain_marks: ArchiveProofreadMark[];
  confidence: number | null;
  structured_result?: {
    page_type?: string;
    author_guess?: string | null;
    date_guess?: string | null;
    date_raw?: string | null;
    confidence?: string;
    uncertain_chars?: number;
    issues?: string[];
  } | null;
  status: ArchiveOcrRunStatus;
  error_type: string | null;
  error_message: string | null;
  external_confirmed: boolean;
  external_processing_basis: string | null;
  started_at: string;
  finished_at: string | null;
  created_by: Author | null;
  created_at: string;
}

export interface ArchiveOcrProviderStatus {
  key: string;
  label: string;
  available: boolean;
  configured: boolean;
  reason: string | null;
  model: string;
  model_version: string | null;
  is_external: boolean;
  costs_may_apply: boolean;
  supports_images: string[];
  requires_confirmation: boolean;
  requires_external_basis: boolean;
}

export interface ArchivePageListResponse {
  items: ArchivePageSummary[];
  total: number;
  limit: number;
  offset: number;
}

export type ArchiveProofreadMarkKind = "uncertain" | "unreadable";

export interface ArchiveProofreadMark {
  text: string;
  kind: ArchiveProofreadMarkKind;
}

export interface ArchiveProofreadRevision {
  id: string;
  version_no: number;
  status: "draft" | "submitted";
  text: string;
  notes: string | null;
  uncertain_marks: ArchiveProofreadMark[];
  created_by: Author | null;
  created_at: string;
  submitted_at: string | null;
  restored_from_revision_id: string | null;
  restored_from_version_no: number | null;
  source_ocr_run_id?: string | null;
  record_origin?: "native" | "legacy_import";
  legacy_source_table?: string | null;
  legacy_source_id?: string | null;
  legacy_original_status?: string | null;
  legacy_operator_ref?: string | null;
  legacy_recorded_at_raw?: string | null;
  imported_at?: string | null;
  imported_by?: Author | null;
}

export interface ArchiveProofreadingWorkspace {
  page: ArchivePageDetail;
  head_version_no: number;
  draft: ArchiveProofreadRevision | null;
  official: ArchiveProofreadRevision | null;
  revisions: ArchiveProofreadRevision[];
  previous_record_id: string | null;
  next_record_id: string | null;
  page_position: number;
  source_page_count: number;
  ocr_runs?: ArchiveOcrRun[];
  ocr_providers?: ArchiveOcrProviderStatus[];
}

export type ArchiveEntryType =
  | "handwritten_note"
  | "long_text"
  | "letter"
  | "drawing"
  | "photo_caption"
  | "mixed"
  | "other";

export interface ArchiveEntrySource {
  id: string;
  ordinal: number;
  archive_page_id: string;
  archive_page_code: string;
  region_file_id: string | null;
  region_ordinal: number | null;
  proofread_revision_id: string | null;
  proofread_version_no: number | null;
}

export interface ArchiveEntry {
  id: string;
  entry_code: string;
  collection_id: string;
  collection_title: string;
  entry_type: ArchiveEntryType;
  author_display_name: string;
  author_user_id: string | null;
  historical_date: ContentTime;
  raw_text: string;
  proofread_text: string;
  notes: string | null;
  usage_scope: string | null;
  review_status: string;
  authorization_status: string;
  sources: ArchiveEntrySource[];
  created_by: Author | null;
  created_at: string;
  updated_at: string;
}

export interface ArchiveEntryListResponse {
  items: ArchiveEntry[];
  total: number;
  limit: number;
  offset: number;
}

export interface ArchiveCollection {
  id: string;
  title: string;
  description: string | null;
  created_by: Author | null;
  created_at: string;
  updated_at: string;
  page_count: number;
  entry_count: number;
}

export interface ArchiveCollectionListResponse {
  items: ArchiveCollection[];
  total: number;
  limit: number;
  offset: number;
}

export interface ArchiveCollectionPage extends ArchivePageSummary {
  files: ArchiveFileOut[];
}

export interface ArchiveCollectionDetail extends ArchiveCollection {
  pages: ArchiveCollectionPage[];
  entries: ArchiveEntry[];
}

export interface ArchiveAssignmentResult {
  collection: ArchiveCollectionDetail;
  message: string;
}

export type ArchiveTargetType = "page" | "entry";

export interface ArchivePermissions {
  digital_save: boolean;
  internal_view: boolean;
  public_display: boolean;
  generate_origin: boolean;
  allow_echo: boolean;
  allow_recommendation: boolean;
  allow_download: boolean;
  external_ai: boolean;
}

export interface ArchiveReview {
  id: string;
  target_type: ArchiveTargetType;
  target_id: string;
  decision: "approved" | "rejected" | "changes_requested";
  notes: string | null;
  reviewer: Author | null;
  created_at: string;
}

export interface ArchiveReviewListResponse {
  items: ArchiveReview[];
  total: number;
  limit: number;
  offset: number;
}

export interface ArchiveAuthorization {
  id: string;
  target_type: ArchiveTargetType;
  target_id: string;
  version_no: number;
  status:
    | "pending"
    | "granted"
    | "partially_granted"
    | "rejected"
    | "revoked"
    | "expired";
  permissions: ArchivePermissions;
  basis_text: string;
  basis_reference: string | null;
  expires_at: string | null;
  recorded_by: Author | null;
  created_at: string;
  revoked_at: string | null;
  revoked_by: Author | null;
  revocation_reason: string | null;
}

export interface ArchiveAuthorizationListResponse {
  items: ArchiveAuthorization[];
  total: number;
  limit: number;
  offset: number;
}

export interface ArchiveEntryOriginLink {
  id: string;
  entry_id: string;
  entry_code: string;
  origin_id: string;
  origin_title: string;
  origin_is_anonymous: boolean;
  origin_visibility: string;
  origin_moderation_status: string;
  origin_authorization_status: string;
  relation_type: "generated" | "linked";
  authorization_id: string | null;
  authorization_version_no: number | null;
  linked_by: Author | null;
  created_at: string;
  provenance_snapshot: {
    entry_code?: string;
    collection_title?: string | null;
    author_display_name?: string;
    entry_review_status?: string;
    sources?: {
      ordinal: number;
      archive_page_code: string | null;
      region_ordinal: number | null;
      proofread_version_no: number | null;
    }[];
    authorization?: {
      version_no?: number;
      status?: string;
      basis_text?: string;
      basis_reference?: string | null;
      permissions?: Record<string, boolean>;
    };
  };
}

export interface ArchiveEntryOriginLinkListResponse {
  items: ArchiveEntryOriginLink[];
  total: number;
  limit: number;
  offset: number;
}

export interface ArchiveOriginPreview {
  entry_id: string;
  linked: ArchiveEntryOriginLink | null;
  eligible: boolean;
  blockers: string[];
  warnings: string[];
  default_title: string;
  default_body: string;
  default_is_anonymous: boolean;
  review_status: string;
  authorization: ArchiveAuthorization | null;
}

export interface ArchiveOriginCandidate {
  id: string;
  title: string;
  is_anonymous: boolean;
  visibility: string;
  moderation_status: string;
  authorization_status: string;
  linked_to_entry: boolean;
  created_at: string;
}

export interface ArchiveOriginCandidateListResponse {
  items: ArchiveOriginCandidate[];
  total: number;
  limit: number;
  offset: number;
}
