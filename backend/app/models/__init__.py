"""Import every model so SQLAlchemy metadata (and Alembic autogenerate) sees all tables."""

from app.models.applications import (
    Application,
    ApplicationAsset,
    ApplicationConfirmation,
    ApplicationEvent,
    ApplicationPackage,
    CvStyleSettings,
    JobReminder,
)
from app.models.content import Approval, Draft, DraftRevision, PublishingPolicy
from app.models.imports import Conversation, ConversationImport, ConversationMessage
from app.models.jobs import (
    JobListing,
    JobListingSource,
    JobMatch,
    JobSearchPreferences,
    JobSearchRun,
    JobSource,
    JobSourceCheckpoint,
    LinkImport,
    SavedSearch,
    VerifiedFact,
)
from app.models.knowledge import ContentPillar, KnowledgeChunk, ProfileClaim, ProfileVersion
from app.models.mail import MailAccount, SentEmail
from app.models.publishing import (
    ConnectedAccount,
    OAuthState,
    PostMetric,
    PublishingAttempt,
    PublishingJob,
    SecretRecord,
)
from app.models.research import ResearchSource, ResearchTopic
from app.models.system import (
    AIUsage,
    AuditEvent,
    CommandLog,
    DeviceToken,
    FeedbackEvent,
    IdempotencyRecord,
    Notification,
)
from app.models.user import AuthSession, User

__all__ = [
    "AIUsage", "Application", "ApplicationAsset", "ApplicationConfirmation", "ApplicationEvent",
    "ApplicationPackage", "Approval", "AuditEvent", "AuthSession", "CommandLog", "ConnectedAccount", "CvStyleSettings",
    "ContentPillar", "Conversation", "ConversationImport", "ConversationMessage", "DeviceToken", "Draft",
    "DraftRevision", "FeedbackEvent", "IdempotencyRecord", "JobListing", "JobListingSource", "JobMatch",
    "JobReminder", "JobSearchPreferences", "JobSearchRun", "JobSource", "JobSourceCheckpoint", "LinkImport", "MailAccount", "SentEmail",
    "KnowledgeChunk", "Notification", "OAuthState", "PostMetric", "ProfileClaim", "ProfileVersion",
    "PublishingAttempt", "PublishingJob", "PublishingPolicy", "ResearchSource", "ResearchTopic",
    "SavedSearch", "SecretRecord", "User", "VerifiedFact",
]
