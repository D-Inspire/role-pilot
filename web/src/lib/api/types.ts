// Friendly aliases over the types generated from packages/openapi/openapi.json (`npm run api:types`).
import type { components } from "./schema";

type S = components["schemas"];

export type User = S["UserOut"];
export type ImportRecord = S["ImportOut"];
export type Conversation = S["ConversationOut"];
export type Message = S["MessageOut"];
export type Profile = S["ProfileOut"];
export type Claim = S["ClaimOut"];
export type Pillar = S["PillarOut"];
export type Topic = S["TopicOut"];
export type Draft = S["DraftOut"];
export type DraftDetail = S["DraftDetailOut"];
export type DraftImage = S["DraftImageOut"];
/** A selectable photo from /drafts/{id}/image/options (free-form dict in the API). */
export type PhotoOption = DraftImage & { provider: string; id: string; usable: boolean };
export type Approval = S["ApprovalOut"];
export type PublishingJob = S["PublishingJobOut"];
export type Account = S["AccountOut"];
export type Notification = S["NotificationOut"];
export type JobPreferences = S["JobPreferencesOut"];
export type JobSource = S["JobSourceOut"];
export type JobSummary = S["JobSummaryOut"];
export type JobList = S["JobListOut"];
export type JobDetail = S["JobDetailOut"];
export type SearchRun = S["SearchRunOut"];
export type Application = S["ApplicationOut"];
export type ApplicationDetail = S["ApplicationDetailOut"];
export type Package = S["PackageOut"];
export type Asset = S["AssetOut"];
export type CommandResult = S["CommandOut"];
export type Fact = S["FactOut"];
export type Applicant = S["ApplicantOut"];
export type ApplicantField = S["ApplicantFieldOut"];
export type SavedSearch = S["SavedSearchOut"];
export type LinkPreview = S["LinkPreviewOut"];
export type LinkFields = S["LinkFieldsIn"];
export type LinkImportResult = S["LinkImportOut"];
export type LinkHistoryItem = S["LinkHistoryOut"];
export type RecipientInfo = S["RecipientInfoOut"];
export type RecipientSignal = S["RecipientSignalOut"];
export type MailAccount = S["MailAccountOut"];
export type MailAccounts = S["MailAccountsOut"];
export type MailSetupGuide = S["SetupGuideOut"];
export type EmailDraft = S["EmailDraftOut"];
export type EmailPreview = S["EmailPreviewOut"];
export type SentEmail = S["SentEmailOut"];
export type SentEmailDetail = S["SentEmailDetailOut"];
export type CvCatalog = S["CvCatalogOut"];
export type CvStyle = S["CvStyle"];
export type CvStyleResponse = S["CvStyleOut"];

/** Shape of /applications/{id}/request-confirmation (free-form dict in the API). */
export type ConfirmationSummary = {
  confirmation_id: string;
  challenge: string;
  expires_at: string;
  job_id: string;
  job_ref: string;
  employer: string;
  role: string;
  location_eligibility: { status: string; employer_wording: string | null };
  destination_url: string;
  destination_domain: string;
  submission_mode: "manual_handoff" | "connector" | "email";
  /** Email mode only: exactly what will be sent from the user's own mailbox. */
  email?: EmailDraft | null;
  email_unavailable_reason?: string | null;
  package_revision: number;
  package_hash: string;
  attachments_hash: string;
  resume_text: string;
  cover_letter_text: string;
  answers: { question: string; answer: string; sensitive: boolean; status: string; category: string }[];
  declarations: { question: string; answer: string }[];
  attachments: { asset_id: string; filename: string; content_hash: string; download_token: string | null }[];
  warnings: { code: string; detail: string }[];
  notice: string;
};

export type Dashboard = {
  automation: {
    mode: string;
    auto_publish_enabled: boolean;
    publishing_paused: boolean;
    paused_platforms: string[];
  };
  jobs_controls: { discovery_paused: boolean; preparation_paused: boolean; submissions_paused: boolean };
  upcoming_posts: { id: string; platform: string; hook: string; scheduled_at: string | null }[];
  drafts_awaiting_approval: number;
  new_topics: number;
  publishing_failures: { id: string; platform: string; status: string; error: string | null; draft_id: string }[];
  accounts: { id: string; platform: string; display_name: string; authorization_status: string; status: string; sandbox: boolean }[];
  performance: { published_total: number };
  jobs: {
    new_matches: number;
    top_matches: { id: string; ref: string; title: string; employer: string; score: number }[];
    applications_awaiting_review: number;
    applications_in_progress: number;
    deadlines: { application_id: string; ref: string; deadline_at: string | null }[];
    source_health: { provider_key: string; display_name: string; health: string; paused: boolean }[];
    last_search: { at: string | null; status: string | null };
    next_searches: string[];
  };
  unread_notifications: number;
  onboarding: Record<string, unknown>;
};

export type PolicySummary = {
  mode: "manual" | "conditional" | "hybrid";
  auto_publish_enabled: boolean;
  publishing_paused: boolean;
  paused_platforms: string[];
  auto_platforms: string[];
  auto_categories: string[];
  routine_categories: string[];
  auto_pillars: string[];
  auto_windows: Record<string, unknown>[];
  max_auto_risk: string;
  policy_version: number;
};
export type ForgotPasswordResult = S["ForgotPasswordOut"];
export type RegisterResult = S["RegisterOut"];
export type ResendCodeResult = S["ResendCodeOut"];
