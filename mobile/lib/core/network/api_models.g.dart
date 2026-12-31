// GENERATED FROM packages/openapi/openapi.json — DO NOT EDIT.
// Run: python packages/openapi/generate_dart.py
// ignore_for_file: type=lint

class AccountOut {
  const AccountOut({required this.accountType, required this.authorizationStatus, required this.displayName, required this.externalAccountId, required this.grantedPermissions, required this.id, required this.isSandbox, this.lastError, this.lastVerifiedAt, required this.platform, required this.status, this.tokenExpiresAt});

  final String accountType;
  final String authorizationStatus;
  final String displayName;
  final String externalAccountId;
  final List<dynamic> grantedPermissions;
  final String id;
  final bool isSandbox;
  final String? lastError;
  final String? lastVerifiedAt;
  final String platform;
  final String status;
  final String? tokenExpiresAt;

  factory AccountOut.fromJson(Map<String, dynamic> json) => AccountOut(
        accountType: (json['account_type']) as String,
        authorizationStatus: (json['authorization_status']) as String,
        displayName: (json['display_name']) as String,
        externalAccountId: (json['external_account_id']) as String,
        grantedPermissions: ((json['granted_permissions']) as List<dynamic>).map((e) => e).toList(),
        id: (json['id']) as String,
        isSandbox: (json['is_sandbox']) as bool,
        lastError: json['last_error'] == null ? null : (json['last_error']) as String,
        lastVerifiedAt: json['last_verified_at'] == null ? null : (json['last_verified_at']) as String,
        platform: (json['platform']) as String,
        status: (json['status']) as String,
        tokenExpiresAt: json['token_expires_at'] == null ? null : (json['token_expires_at']) as String,
      );

  Map<String, dynamic> toJson() => {
        'account_type': accountType,
        'authorization_status': authorizationStatus,
        'display_name': displayName,
        'external_account_id': externalAccountId,
        'granted_permissions': grantedPermissions,
        'id': id,
        'is_sandbox': isSandbox,
        'last_error': lastError,
        'last_verified_at': lastVerifiedAt,
        'platform': platform,
        'status': status,
        'token_expires_at': tokenExpiresAt,
      };
}

class AccountStatusIn {
  const AccountStatusIn({required this.status});

  final String status;

  factory AccountStatusIn.fromJson(Map<String, dynamic> json) => AccountStatusIn(
        status: (json['status']) as String,
      );

  Map<String, dynamic> toJson() => {
        'status': status,
      };
}

class AppCredentialsIn {
  const AppCredentialsIn({required this.clientId, this.clientSecret});

  final String clientId;
  final String? clientSecret;

  factory AppCredentialsIn.fromJson(Map<String, dynamic> json) => AppCredentialsIn(
        clientId: (json['client_id']) as String,
        clientSecret: json['client_secret'] == null ? null : (json['client_secret']) as String,
      );

  Map<String, dynamic> toJson() => {
        'client_id': clientId,
        'client_secret': clientSecret,
      };
}

class ApplicantFieldOut {
  const ApplicantFieldOut({required this.group, required this.hint, required this.key, required this.label, required this.multiline, required this.sensitive, this.suggestion, required this.value});

  final String group;
  final String hint;
  final String key;
  final String label;
  final bool multiline;
  final bool sensitive;
  final String? suggestion;
  final String value;

  factory ApplicantFieldOut.fromJson(Map<String, dynamic> json) => ApplicantFieldOut(
        group: (json['group']) as String,
        hint: (json['hint']) as String,
        key: (json['key']) as String,
        label: (json['label']) as String,
        multiline: (json['multiline']) as bool,
        sensitive: (json['sensitive']) as bool,
        suggestion: json['suggestion'] == null ? null : (json['suggestion']) as String,
        value: (json['value']) as String,
      );

  Map<String, dynamic> toJson() => {
        'group': group,
        'hint': hint,
        'key': key,
        'label': label,
        'multiline': multiline,
        'sensitive': sensitive,
        'suggestion': suggestion,
        'value': value,
      };
}

class ApplicantGroupOut {
  const ApplicantGroupOut({required this.key, required this.label});

  final String key;
  final String label;

  factory ApplicantGroupOut.fromJson(Map<String, dynamic> json) => ApplicantGroupOut(
        key: (json['key']) as String,
        label: (json['label']) as String,
      );

  Map<String, dynamic> toJson() => {
        'key': key,
        'label': label,
      };
}

class ApplicantIn {
  const ApplicantIn({required this.values});

  final Map<String, dynamic> values;

  factory ApplicantIn.fromJson(Map<String, dynamic> json) => ApplicantIn(
        values: Map<String, dynamic>.from((json['values']) as Map),
      );

  Map<String, dynamic> toJson() => {
        'values': values,
      };
}

class ApplicantOut {
  const ApplicantOut({required this.completed, required this.fields, required this.groups, required this.total});

  final int completed;
  final List<ApplicantFieldOut> fields;
  final List<ApplicantGroupOut> groups;
  final int total;

  factory ApplicantOut.fromJson(Map<String, dynamic> json) => ApplicantOut(
        completed: ((json['completed']) as num).toInt(),
        fields: ((json['fields']) as List<dynamic>).map((e) => ApplicantFieldOut.fromJson((e) as Map<String, dynamic>)).toList(),
        groups: ((json['groups']) as List<dynamic>).map((e) => ApplicantGroupOut.fromJson((e) as Map<String, dynamic>)).toList(),
        total: ((json['total']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'completed': completed,
        'fields': fields.map((e) => e.toJson()).toList(),
        'groups': groups.map((e) => e.toJson()).toList(),
        'total': total,
      };
}

class ApplicationDetailOut {
  const ApplicationDetailOut({required this.createdAt, this.destinationDomain, this.destinationUrl, this.emailSubject, this.events, this.externalApplicationId, this.followUpAt, required this.id, required this.jobListingId, this.lastErrorCode, this.lastErrorMessage, this.listing, this.origin, required this.outcomeStatus, this.package, this.packageId, this.recipientEmail, this.recipientSource, this.requiredUserAction, required this.state, required this.submissionMode, this.submittedAt, required this.updatedAt});

  final String createdAt;
  final String? destinationDomain;
  final String? destinationUrl;
  final String? emailSubject;
  final List<ApplicationEventOut>? events;
  final String? externalApplicationId;
  final String? followUpAt;
  final String id;
  final String jobListingId;
  final String? lastErrorCode;
  final String? lastErrorMessage;
  final JobListingOut? listing;
  final String? origin;
  final String outcomeStatus;
  final PackageOut? package;
  final String? packageId;
  final String? recipientEmail;
  final String? recipientSource;
  final String? requiredUserAction;
  final String state;
  final String submissionMode;
  final String? submittedAt;
  final String updatedAt;

  factory ApplicationDetailOut.fromJson(Map<String, dynamic> json) => ApplicationDetailOut(
        createdAt: (json['created_at']) as String,
        destinationDomain: json['destination_domain'] == null ? null : (json['destination_domain']) as String,
        destinationUrl: json['destination_url'] == null ? null : (json['destination_url']) as String,
        emailSubject: json['email_subject'] == null ? null : (json['email_subject']) as String,
        events: json['events'] == null ? null : ((json['events']) as List<dynamic>).map((e) => ApplicationEventOut.fromJson((e) as Map<String, dynamic>)).toList(),
        externalApplicationId: json['external_application_id'] == null ? null : (json['external_application_id']) as String,
        followUpAt: json['follow_up_at'] == null ? null : (json['follow_up_at']) as String,
        id: (json['id']) as String,
        jobListingId: (json['job_listing_id']) as String,
        lastErrorCode: json['last_error_code'] == null ? null : (json['last_error_code']) as String,
        lastErrorMessage: json['last_error_message'] == null ? null : (json['last_error_message']) as String,
        listing: json['listing'] == null ? null : JobListingOut.fromJson((json['listing']) as Map<String, dynamic>),
        origin: json['origin'] == null ? null : (json['origin']) as String,
        outcomeStatus: (json['outcome_status']) as String,
        package: json['package'] == null ? null : PackageOut.fromJson((json['package']) as Map<String, dynamic>),
        packageId: json['package_id'] == null ? null : (json['package_id']) as String,
        recipientEmail: json['recipient_email'] == null ? null : (json['recipient_email']) as String,
        recipientSource: json['recipient_source'] == null ? null : (json['recipient_source']) as String,
        requiredUserAction: json['required_user_action'] == null ? null : (json['required_user_action']) as String,
        state: (json['state']) as String,
        submissionMode: (json['submission_mode']) as String,
        submittedAt: json['submitted_at'] == null ? null : (json['submitted_at']) as String,
        updatedAt: (json['updated_at']) as String,
      );

  Map<String, dynamic> toJson() => {
        'created_at': createdAt,
        'destination_domain': destinationDomain,
        'destination_url': destinationUrl,
        'email_subject': emailSubject,
        'events': events?.map((e) => e.toJson()).toList(),
        'external_application_id': externalApplicationId,
        'follow_up_at': followUpAt,
        'id': id,
        'job_listing_id': jobListingId,
        'last_error_code': lastErrorCode,
        'last_error_message': lastErrorMessage,
        'listing': listing?.toJson(),
        'origin': origin,
        'outcome_status': outcomeStatus,
        'package': package?.toJson(),
        'package_id': packageId,
        'recipient_email': recipientEmail,
        'recipient_source': recipientSource,
        'required_user_action': requiredUserAction,
        'state': state,
        'submission_mode': submissionMode,
        'submitted_at': submittedAt,
        'updated_at': updatedAt,
      };
}

class ApplicationEventOut {
  const ApplicationEventOut({required this.actorType, required this.createdAt, required this.eventMetadataRedacted, required this.eventType});

  final String actorType;
  final String createdAt;
  final Map<String, dynamic> eventMetadataRedacted;
  final String eventType;

  factory ApplicationEventOut.fromJson(Map<String, dynamic> json) => ApplicationEventOut(
        actorType: (json['actor_type']) as String,
        createdAt: (json['created_at']) as String,
        eventMetadataRedacted: Map<String, dynamic>.from((json['event_metadata_redacted']) as Map),
        eventType: (json['event_type']) as String,
      );

  Map<String, dynamic> toJson() => {
        'actor_type': actorType,
        'created_at': createdAt,
        'event_metadata_redacted': eventMetadataRedacted,
        'event_type': eventType,
      };
}

class ApplicationOut {
  const ApplicationOut({required this.createdAt, this.destinationDomain, this.destinationUrl, this.emailSubject, this.externalApplicationId, this.followUpAt, required this.id, required this.jobListingId, this.lastErrorCode, this.lastErrorMessage, this.origin, required this.outcomeStatus, this.packageId, this.recipientEmail, this.recipientSource, this.requiredUserAction, required this.state, required this.submissionMode, this.submittedAt, required this.updatedAt});

  final String createdAt;
  final String? destinationDomain;
  final String? destinationUrl;
  final String? emailSubject;
  final String? externalApplicationId;
  final String? followUpAt;
  final String id;
  final String jobListingId;
  final String? lastErrorCode;
  final String? lastErrorMessage;
  final String? origin;
  final String outcomeStatus;
  final String? packageId;
  final String? recipientEmail;
  final String? recipientSource;
  final String? requiredUserAction;
  final String state;
  final String submissionMode;
  final String? submittedAt;
  final String updatedAt;

  factory ApplicationOut.fromJson(Map<String, dynamic> json) => ApplicationOut(
        createdAt: (json['created_at']) as String,
        destinationDomain: json['destination_domain'] == null ? null : (json['destination_domain']) as String,
        destinationUrl: json['destination_url'] == null ? null : (json['destination_url']) as String,
        emailSubject: json['email_subject'] == null ? null : (json['email_subject']) as String,
        externalApplicationId: json['external_application_id'] == null ? null : (json['external_application_id']) as String,
        followUpAt: json['follow_up_at'] == null ? null : (json['follow_up_at']) as String,
        id: (json['id']) as String,
        jobListingId: (json['job_listing_id']) as String,
        lastErrorCode: json['last_error_code'] == null ? null : (json['last_error_code']) as String,
        lastErrorMessage: json['last_error_message'] == null ? null : (json['last_error_message']) as String,
        origin: json['origin'] == null ? null : (json['origin']) as String,
        outcomeStatus: (json['outcome_status']) as String,
        packageId: json['package_id'] == null ? null : (json['package_id']) as String,
        recipientEmail: json['recipient_email'] == null ? null : (json['recipient_email']) as String,
        recipientSource: json['recipient_source'] == null ? null : (json['recipient_source']) as String,
        requiredUserAction: json['required_user_action'] == null ? null : (json['required_user_action']) as String,
        state: (json['state']) as String,
        submissionMode: (json['submission_mode']) as String,
        submittedAt: json['submitted_at'] == null ? null : (json['submitted_at']) as String,
        updatedAt: (json['updated_at']) as String,
      );

  Map<String, dynamic> toJson() => {
        'created_at': createdAt,
        'destination_domain': destinationDomain,
        'destination_url': destinationUrl,
        'email_subject': emailSubject,
        'external_application_id': externalApplicationId,
        'follow_up_at': followUpAt,
        'id': id,
        'job_listing_id': jobListingId,
        'last_error_code': lastErrorCode,
        'last_error_message': lastErrorMessage,
        'origin': origin,
        'outcome_status': outcomeStatus,
        'package_id': packageId,
        'recipient_email': recipientEmail,
        'recipient_source': recipientSource,
        'required_user_action': requiredUserAction,
        'state': state,
        'submission_mode': submissionMode,
        'submitted_at': submittedAt,
        'updated_at': updatedAt,
      };
}

class ApprovalOut {
  const ApprovalOut({required this.approvedRevision, this.connectedAccountId, required this.createdAt, required this.decision, required this.id, this.invalidatedAt, this.invalidationReason, required this.platform, required this.policyVersion, this.reason});

  final int approvedRevision;
  final String? connectedAccountId;
  final String createdAt;
  final String decision;
  final String id;
  final String? invalidatedAt;
  final String? invalidationReason;
  final String platform;
  final int policyVersion;
  final String? reason;

  factory ApprovalOut.fromJson(Map<String, dynamic> json) => ApprovalOut(
        approvedRevision: ((json['approved_revision']) as num).toInt(),
        connectedAccountId: json['connected_account_id'] == null ? null : (json['connected_account_id']) as String,
        createdAt: (json['created_at']) as String,
        decision: (json['decision']) as String,
        id: (json['id']) as String,
        invalidatedAt: json['invalidated_at'] == null ? null : (json['invalidated_at']) as String,
        invalidationReason: json['invalidation_reason'] == null ? null : (json['invalidation_reason']) as String,
        platform: (json['platform']) as String,
        policyVersion: ((json['policy_version']) as num).toInt(),
        reason: json['reason'] == null ? null : (json['reason']) as String,
      );

  Map<String, dynamic> toJson() => {
        'approved_revision': approvedRevision,
        'connected_account_id': connectedAccountId,
        'created_at': createdAt,
        'decision': decision,
        'id': id,
        'invalidated_at': invalidatedAt,
        'invalidation_reason': invalidationReason,
        'platform': platform,
        'policy_version': policyVersion,
        'reason': reason,
      };
}

class ApproveIn {
  const ApproveIn({this.acknowledgeRisks, this.connectedAccountId, this.reason, required this.revision});

  final bool? acknowledgeRisks;
  final String? connectedAccountId;
  final String? reason;
  final int revision;

  factory ApproveIn.fromJson(Map<String, dynamic> json) => ApproveIn(
        acknowledgeRisks: json['acknowledge_risks'] == null ? null : (json['acknowledge_risks']) as bool,
        connectedAccountId: json['connected_account_id'] == null ? null : (json['connected_account_id']) as String,
        reason: json['reason'] == null ? null : (json['reason']) as String,
        revision: ((json['revision']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'acknowledge_risks': acknowledgeRisks,
        'connected_account_id': connectedAccountId,
        'reason': reason,
        'revision': revision,
      };
}

class AssetOut {
  const AssetOut({required this.assetType, required this.contentHash, required this.createdAt, required this.filename, required this.generatedOrUploaded, required this.id, required this.isDefaultResume, required this.mimeType, required this.sizeBytes});

  final String assetType;
  final String contentHash;
  final String createdAt;
  final String filename;
  final String generatedOrUploaded;
  final String id;
  final bool isDefaultResume;
  final String mimeType;
  final int sizeBytes;

  factory AssetOut.fromJson(Map<String, dynamic> json) => AssetOut(
        assetType: (json['asset_type']) as String,
        contentHash: (json['content_hash']) as String,
        createdAt: (json['created_at']) as String,
        filename: (json['filename']) as String,
        generatedOrUploaded: (json['generated_or_uploaded']) as String,
        id: (json['id']) as String,
        isDefaultResume: (json['is_default_resume']) as bool,
        mimeType: (json['mime_type']) as String,
        sizeBytes: ((json['size_bytes']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'asset_type': assetType,
        'content_hash': contentHash,
        'created_at': createdAt,
        'filename': filename,
        'generated_or_uploaded': generatedOrUploaded,
        'id': id,
        'is_default_resume': isDefaultResume,
        'mime_type': mimeType,
        'size_bytes': sizeBytes,
      };
}

class AuditEventOut {
  const AuditEventOut({required this.actorType, required this.createdAt, required this.eventMetadata, required this.eventType, required this.id, this.resourceId, required this.resourceType});

  final String actorType;
  final String createdAt;
  final Map<String, dynamic> eventMetadata;
  final String eventType;
  final String id;
  final String? resourceId;
  final String resourceType;

  factory AuditEventOut.fromJson(Map<String, dynamic> json) => AuditEventOut(
        actorType: (json['actor_type']) as String,
        createdAt: (json['created_at']) as String,
        eventMetadata: Map<String, dynamic>.from((json['event_metadata']) as Map),
        eventType: (json['event_type']) as String,
        id: (json['id']) as String,
        resourceId: json['resource_id'] == null ? null : (json['resource_id']) as String,
        resourceType: (json['resource_type']) as String,
      );

  Map<String, dynamic> toJson() => {
        'actor_type': actorType,
        'created_at': createdAt,
        'event_metadata': eventMetadata,
        'event_type': eventType,
        'id': id,
        'resource_id': resourceId,
        'resource_type': resourceType,
      };
}

class Body_upload_asset_api_v1_assets_post {
  const Body_upload_asset_api_v1_assets_post({required this.file});

  final String file;

  factory Body_upload_asset_api_v1_assets_post.fromJson(Map<String, dynamic> json) => Body_upload_asset_api_v1_assets_post(
        file: (json['file']) as String,
      );

  Map<String, dynamic> toJson() => {
        'file': file,
      };
}

class Body_upload_import_api_v1_imports_post {
  const Body_upload_import_api_v1_imports_post({required this.file, this.provider});

  final String file;
  final String? provider;

  factory Body_upload_import_api_v1_imports_post.fromJson(Map<String, dynamic> json) => Body_upload_import_api_v1_imports_post(
        file: (json['file']) as String,
        provider: json['provider'] == null ? null : (json['provider']) as String,
      );

  Map<String, dynamic> toJson() => {
        'file': file,
        'provider': provider,
      };
}

class BulkDeleteIn {
  const BulkDeleteIn({this.confirm, required this.conversationIds});

  final bool? confirm;
  final List<String> conversationIds;

  factory BulkDeleteIn.fromJson(Map<String, dynamic> json) => BulkDeleteIn(
        confirm: json['confirm'] == null ? null : (json['confirm']) as bool,
        conversationIds: ((json['conversation_ids']) as List<dynamic>).map((e) => (e) as String).toList(),
      );

  Map<String, dynamic> toJson() => {
        'confirm': confirm,
        'conversation_ids': conversationIds,
      };
}

class CancelIn {
  const CancelIn({this.scope});

  final String? scope;

  factory CancelIn.fromJson(Map<String, dynamic> json) => CancelIn(
        scope: json['scope'] == null ? null : (json['scope']) as String,
      );

  Map<String, dynamic> toJson() => {
        'scope': scope,
      };
}

class ChangePasswordIn {
  const ChangePasswordIn({required this.currentPassword, required this.newPassword});

  final String currentPassword;
  final String newPassword;

  factory ChangePasswordIn.fromJson(Map<String, dynamic> json) => ChangePasswordIn(
        currentPassword: (json['current_password']) as String,
        newPassword: (json['new_password']) as String,
      );

  Map<String, dynamic> toJson() => {
        'current_password': currentPassword,
        'new_password': newPassword,
      };
}

class ClaimCreateIn {
  const ClaimCreateIn({required this.claimText, required this.claimType, required this.subject});

  final String claimText;
  final String claimType;
  final String subject;

  factory ClaimCreateIn.fromJson(Map<String, dynamic> json) => ClaimCreateIn(
        claimText: (json['claim_text']) as String,
        claimType: (json['claim_type']) as String,
        subject: (json['subject']) as String,
      );

  Map<String, dynamic> toJson() => {
        'claim_text': claimText,
        'claim_type': claimType,
        'subject': subject,
      };
}

class ClaimOut {
  const ClaimOut({required this.category, required this.claimText, required this.claimType, required this.confidence, required this.evidenceReferences, required this.id, required this.isActive, required this.profileVersion, required this.subject, this.userFeedback, required this.verificationStatus});

  final String category;
  final String claimText;
  final String claimType;
  final double confidence;
  final List<dynamic> evidenceReferences;
  final String id;
  final bool isActive;
  final int profileVersion;
  final String subject;
  final String? userFeedback;
  final String verificationStatus;

  factory ClaimOut.fromJson(Map<String, dynamic> json) => ClaimOut(
        category: (json['category']) as String,
        claimText: (json['claim_text']) as String,
        claimType: (json['claim_type']) as String,
        confidence: ((json['confidence']) as num).toDouble(),
        evidenceReferences: ((json['evidence_references']) as List<dynamic>).map((e) => e).toList(),
        id: (json['id']) as String,
        isActive: (json['is_active']) as bool,
        profileVersion: ((json['profile_version']) as num).toInt(),
        subject: (json['subject']) as String,
        userFeedback: json['user_feedback'] == null ? null : (json['user_feedback']) as String,
        verificationStatus: (json['verification_status']) as String,
      );

  Map<String, dynamic> toJson() => {
        'category': category,
        'claim_text': claimText,
        'claim_type': claimType,
        'confidence': confidence,
        'evidence_references': evidenceReferences,
        'id': id,
        'is_active': isActive,
        'profile_version': profileVersion,
        'subject': subject,
        'user_feedback': userFeedback,
        'verification_status': verificationStatus,
      };
}

class ClaimPatchIn {
  const ClaimPatchIn({required this.action, this.claimText, this.feedback});

  final String action;
  final String? claimText;
  final String? feedback;

  factory ClaimPatchIn.fromJson(Map<String, dynamic> json) => ClaimPatchIn(
        action: (json['action']) as String,
        claimText: json['claim_text'] == null ? null : (json['claim_text']) as String,
        feedback: json['feedback'] == null ? null : (json['feedback']) as String,
      );

  Map<String, dynamic> toJson() => {
        'action': action,
        'claim_text': claimText,
        'feedback': feedback,
      };
}

class CommandIn {
  const CommandIn({required this.text});

  final String text;

  factory CommandIn.fromJson(Map<String, dynamic> json) => CommandIn(
        text: (json['text']) as String,
      );

  Map<String, dynamic> toJson() => {
        'text': text,
      };
}

class CommandOut {
  const CommandOut({this.clarificationQuestion, required this.commandId, required this.confidence, required this.confirmationRequired, required this.parsedIntent, required this.policyResult, required this.proposedAction, required this.requiredInputs, required this.result, required this.status, this.targetJobId});

  final String? clarificationQuestion;
  final String commandId;
  final double confidence;
  final bool confirmationRequired;
  final String parsedIntent;
  final Map<String, dynamic> policyResult;
  final Map<String, dynamic> proposedAction;
  final List<dynamic> requiredInputs;
  final Map<String, dynamic> result;
  final String status;
  final String? targetJobId;

  factory CommandOut.fromJson(Map<String, dynamic> json) => CommandOut(
        clarificationQuestion: json['clarification_question'] == null ? null : (json['clarification_question']) as String,
        commandId: (json['command_id']) as String,
        confidence: ((json['confidence']) as num).toDouble(),
        confirmationRequired: (json['confirmation_required']) as bool,
        parsedIntent: (json['parsed_intent']) as String,
        policyResult: Map<String, dynamic>.from((json['policy_result']) as Map),
        proposedAction: Map<String, dynamic>.from((json['proposed_action']) as Map),
        requiredInputs: ((json['required_inputs']) as List<dynamic>).map((e) => e).toList(),
        result: Map<String, dynamic>.from((json['result']) as Map),
        status: (json['status']) as String,
        targetJobId: json['target_job_id'] == null ? null : (json['target_job_id']) as String,
      );

  Map<String, dynamic> toJson() => {
        'clarification_question': clarificationQuestion,
        'command_id': commandId,
        'confidence': confidence,
        'confirmation_required': confirmationRequired,
        'parsed_intent': parsedIntent,
        'policy_result': policyResult,
        'proposed_action': proposedAction,
        'required_inputs': requiredInputs,
        'result': result,
        'status': status,
        'target_job_id': targetJobId,
      };
}

class ConfirmSubmitIn {
  const ConfirmSubmitIn({this.acknowledgeWarnings, required this.attachmentsHash, required this.challenge, required this.confirmationId, required this.destinationDomain, required this.jobId, required this.packageHash});

  final bool? acknowledgeWarnings;
  final String attachmentsHash;
  final String challenge;
  final String confirmationId;
  final String destinationDomain;
  final String jobId;
  final String packageHash;

  factory ConfirmSubmitIn.fromJson(Map<String, dynamic> json) => ConfirmSubmitIn(
        acknowledgeWarnings: json['acknowledge_warnings'] == null ? null : (json['acknowledge_warnings']) as bool,
        attachmentsHash: (json['attachments_hash']) as String,
        challenge: (json['challenge']) as String,
        confirmationId: (json['confirmation_id']) as String,
        destinationDomain: (json['destination_domain']) as String,
        jobId: (json['job_id']) as String,
        packageHash: (json['package_hash']) as String,
      );

  Map<String, dynamic> toJson() => {
        'acknowledge_warnings': acknowledgeWarnings,
        'attachments_hash': attachmentsHash,
        'challenge': challenge,
        'confirmation_id': confirmationId,
        'destination_domain': destinationDomain,
        'job_id': jobId,
        'package_hash': packageHash,
      };
}

class ConversationOut {
  const ConversationOut({this.createdAtSource, this.excludedReason, required this.id, this.importId, required this.messageCount, required this.privacyStatus, required this.provider, required this.sensitiveCategories, required this.title});

  final String? createdAtSource;
  final String? excludedReason;
  final String id;
  final String? importId;
  final int messageCount;
  final String privacyStatus;
  final String provider;
  final List<dynamic> sensitiveCategories;
  final String title;

  factory ConversationOut.fromJson(Map<String, dynamic> json) => ConversationOut(
        createdAtSource: json['created_at_source'] == null ? null : (json['created_at_source']) as String,
        excludedReason: json['excluded_reason'] == null ? null : (json['excluded_reason']) as String,
        id: (json['id']) as String,
        importId: json['import_id'] == null ? null : (json['import_id']) as String,
        messageCount: ((json['message_count']) as num).toInt(),
        privacyStatus: (json['privacy_status']) as String,
        provider: (json['provider']) as String,
        sensitiveCategories: ((json['sensitive_categories']) as List<dynamic>).map((e) => e).toList(),
        title: (json['title']) as String,
      );

  Map<String, dynamic> toJson() => {
        'created_at_source': createdAtSource,
        'excluded_reason': excludedReason,
        'id': id,
        'import_id': importId,
        'message_count': messageCount,
        'privacy_status': privacyStatus,
        'provider': provider,
        'sensitive_categories': sensitiveCategories,
        'title': title,
      };
}

class CvCatalogOut {
  const CvCatalogOut({required this.defaultStyle, required this.fonts, required this.minContrast, required this.palettes, required this.sections, required this.templates});

  final CvStyle defaultStyle;
  final List<CvFontOut> fonts;
  final Map<String, dynamic> minContrast;
  final List<CvPaletteOut> palettes;
  final List<CvSectionOut> sections;
  final List<CvTemplateOut> templates;

  factory CvCatalogOut.fromJson(Map<String, dynamic> json) => CvCatalogOut(
        defaultStyle: CvStyle.fromJson((json['default_style']) as Map<String, dynamic>),
        fonts: ((json['fonts']) as List<dynamic>).map((e) => CvFontOut.fromJson((e) as Map<String, dynamic>)).toList(),
        minContrast: Map<String, dynamic>.from((json['min_contrast']) as Map),
        palettes: ((json['palettes']) as List<dynamic>).map((e) => CvPaletteOut.fromJson((e) as Map<String, dynamic>)).toList(),
        sections: ((json['sections']) as List<dynamic>).map((e) => CvSectionOut.fromJson((e) as Map<String, dynamic>)).toList(),
        templates: ((json['templates']) as List<dynamic>).map((e) => CvTemplateOut.fromJson((e) as Map<String, dynamic>)).toList(),
      );

  Map<String, dynamic> toJson() => {
        'default_style': defaultStyle.toJson(),
        'fonts': fonts.map((e) => e.toJson()).toList(),
        'min_contrast': minContrast,
        'palettes': palettes.map((e) => e.toJson()).toList(),
        'sections': sections.map((e) => e.toJson()).toList(),
        'templates': templates.map((e) => e.toJson()).toList(),
      };
}

class CvColors {
  const CvColors({required this.accent, required this.heading, required this.muted, required this.text});

  final String accent;
  final String heading;
  final String muted;
  final String text;

  factory CvColors.fromJson(Map<String, dynamic> json) => CvColors(
        accent: (json['accent']) as String,
        heading: (json['heading']) as String,
        muted: (json['muted']) as String,
        text: (json['text']) as String,
      );

  Map<String, dynamic> toJson() => {
        'accent': accent,
        'heading': heading,
        'muted': muted,
        'text': text,
      };
}

class CvFontOut {
  const CvFontOut({required this.key, required this.kind, required this.label});

  final String key;
  final String kind;
  final String label;

  factory CvFontOut.fromJson(Map<String, dynamic> json) => CvFontOut(
        key: (json['key']) as String,
        kind: (json['kind']) as String,
        label: (json['label']) as String,
      );

  Map<String, dynamic> toJson() => {
        'key': key,
        'kind': kind,
        'label': label,
      };
}

class CvPaletteOut {
  const CvPaletteOut({required this.colors, required this.key, required this.label});

  final CvColors colors;
  final String key;
  final String label;

  factory CvPaletteOut.fromJson(Map<String, dynamic> json) => CvPaletteOut(
        colors: CvColors.fromJson((json['colors']) as Map<String, dynamic>),
        key: (json['key']) as String,
        label: (json['label']) as String,
      );

  Map<String, dynamic> toJson() => {
        'colors': colors.toJson(),
        'key': key,
        'label': label,
      };
}

class CvPreviewIn {
  const CvPreviewIn({this.applicationId, this.style});

  final String? applicationId;
  final CvStyleIn? style;

  factory CvPreviewIn.fromJson(Map<String, dynamic> json) => CvPreviewIn(
        applicationId: json['application_id'] == null ? null : (json['application_id']) as String,
        style: json['style'] == null ? null : CvStyleIn.fromJson((json['style']) as Map<String, dynamic>),
      );

  Map<String, dynamic> toJson() => {
        'application_id': applicationId,
        'style': style?.toJson(),
      };
}

class CvSectionOut {
  const CvSectionOut({required this.key, required this.label});

  final String key;
  final String label;

  factory CvSectionOut.fromJson(Map<String, dynamic> json) => CvSectionOut(
        key: (json['key']) as String,
        label: (json['label']) as String,
      );

  Map<String, dynamic> toJson() => {
        'key': key,
        'label': label,
      };
}

class CvStyle {
  const CvStyle({required this.colors, required this.font, required this.hiddenSections, this.palette, required this.sectionOrder, required this.template});

  final CvColors colors;
  final String font;
  final List<String> hiddenSections;
  final String? palette;
  final List<String> sectionOrder;
  final String template;

  factory CvStyle.fromJson(Map<String, dynamic> json) => CvStyle(
        colors: CvColors.fromJson((json['colors']) as Map<String, dynamic>),
        font: (json['font']) as String,
        hiddenSections: ((json['hidden_sections']) as List<dynamic>).map((e) => (e) as String).toList(),
        palette: json['palette'] == null ? null : (json['palette']) as String,
        sectionOrder: ((json['section_order']) as List<dynamic>).map((e) => (e) as String).toList(),
        template: (json['template']) as String,
      );

  Map<String, dynamic> toJson() => {
        'colors': colors.toJson(),
        'font': font,
        'hidden_sections': hiddenSections,
        'palette': palette,
        'section_order': sectionOrder,
        'template': template,
      };
}

class CvStyleIn {
  const CvStyleIn({this.colors, required this.font, this.hiddenSections, this.palette, this.sectionOrder, required this.template});

  final CvColors? colors;
  final String font;
  final List<String>? hiddenSections;
  final String? palette;
  final List<String>? sectionOrder;
  final String template;

  factory CvStyleIn.fromJson(Map<String, dynamic> json) => CvStyleIn(
        colors: json['colors'] == null ? null : CvColors.fromJson((json['colors']) as Map<String, dynamic>),
        font: (json['font']) as String,
        hiddenSections: json['hidden_sections'] == null ? null : ((json['hidden_sections']) as List<dynamic>).map((e) => (e) as String).toList(),
        palette: json['palette'] == null ? null : (json['palette']) as String,
        sectionOrder: json['section_order'] == null ? null : ((json['section_order']) as List<dynamic>).map((e) => (e) as String).toList(),
        template: (json['template']) as String,
      );

  Map<String, dynamic> toJson() => {
        'colors': colors?.toJson(),
        'font': font,
        'hidden_sections': hiddenSections,
        'palette': palette,
        'section_order': sectionOrder,
        'template': template,
      };
}

class CvStyleOut {
  const CvStyleOut({required this.isDefault, required this.style});

  final bool isDefault;
  final CvStyle style;

  factory CvStyleOut.fromJson(Map<String, dynamic> json) => CvStyleOut(
        isDefault: (json['is_default']) as bool,
        style: CvStyle.fromJson((json['style']) as Map<String, dynamic>),
      );

  Map<String, dynamic> toJson() => {
        'is_default': isDefault,
        'style': style.toJson(),
      };
}

class CvTemplateOut {
  const CvTemplateOut({required this.atsFriendly, required this.description, required this.key, required this.label});

  final bool atsFriendly;
  final String description;
  final String key;
  final String label;

  factory CvTemplateOut.fromJson(Map<String, dynamic> json) => CvTemplateOut(
        atsFriendly: (json['ats_friendly']) as bool,
        description: (json['description']) as String,
        key: (json['key']) as String,
        label: (json['label']) as String,
      );

  Map<String, dynamic> toJson() => {
        'ats_friendly': atsFriendly,
        'description': description,
        'key': key,
        'label': label,
      };
}

class DeviceTokenIn {
  const DeviceTokenIn({required this.platform, required this.token});

  final String platform;
  final String token;

  factory DeviceTokenIn.fromJson(Map<String, dynamic> json) => DeviceTokenIn(
        platform: (json['platform']) as String,
        token: (json['token']) as String,
      );

  Map<String, dynamic> toJson() => {
        'platform': platform,
        'token': token,
      };
}

class DisconnectOut {
  const DisconnectOut({required this.message, required this.revokedAtProvider});

  final String message;
  final bool revokedAtProvider;

  factory DisconnectOut.fromJson(Map<String, dynamic> json) => DisconnectOut(
        message: (json['message']) as String,
        revokedAtProvider: (json['revoked_at_provider']) as bool,
      );

  Map<String, dynamic> toJson() => {
        'message': message,
        'revoked_at_provider': revokedAtProvider,
      };
}

class DiscoverIn {
  const DiscoverIn({this.pillarIds});

  final List<String>? pillarIds;

  factory DiscoverIn.fromJson(Map<String, dynamic> json) => DiscoverIn(
        pillarIds: json['pillar_ids'] == null ? null : ((json['pillar_ids']) as List<dynamic>).map((e) => (e) as String).toList(),
      );

  Map<String, dynamic> toJson() => {
        'pillar_ids': pillarIds,
      };
}

class DiscoverOut {
  const DiscoverOut({required this.created, required this.providerErrors, required this.runId, required this.topics});

  final int created;
  final List<String> providerErrors;
  final String runId;
  final List<TopicOut> topics;

  factory DiscoverOut.fromJson(Map<String, dynamic> json) => DiscoverOut(
        created: ((json['created']) as num).toInt(),
        providerErrors: ((json['provider_errors']) as List<dynamic>).map((e) => (e) as String).toList(),
        runId: (json['run_id']) as String,
        topics: ((json['topics']) as List<dynamic>).map((e) => TopicOut.fromJson((e) as Map<String, dynamic>)).toList(),
      );

  Map<String, dynamic> toJson() => {
        'created': created,
        'provider_errors': providerErrors,
        'run_id': runId,
        'topics': topics.map((e) => e.toJson()).toList(),
      };
}

class DismissIn {
  const DismissIn({this.reason});

  final String? reason;

  factory DismissIn.fromJson(Map<String, dynamic> json) => DismissIn(
        reason: json['reason'] == null ? null : (json['reason']) as String,
      );

  Map<String, dynamic> toJson() => {
        'reason': reason,
      };
}

class DraftCreateIn {
  const DraftCreateIn({this.audience, this.hookVariant, this.length, required this.platforms, this.readingLevel, this.tone, required this.topicId});

  final String? audience;
  final int? hookVariant;
  final String? length;
  final List<String> platforms;
  final String? readingLevel;
  final String? tone;
  final String topicId;

  factory DraftCreateIn.fromJson(Map<String, dynamic> json) => DraftCreateIn(
        audience: json['audience'] == null ? null : (json['audience']) as String,
        hookVariant: json['hook_variant'] == null ? null : ((json['hook_variant']) as num).toInt(),
        length: json['length'] == null ? null : (json['length']) as String,
        platforms: ((json['platforms']) as List<dynamic>).map((e) => (e) as String).toList(),
        readingLevel: json['reading_level'] == null ? null : (json['reading_level']) as String,
        tone: json['tone'] == null ? null : (json['tone']) as String,
        topicId: (json['topic_id']) as String,
      );

  Map<String, dynamic> toJson() => {
        'audience': audience,
        'hook_variant': hookVariant,
        'length': length,
        'platforms': platforms,
        'reading_level': readingLevel,
        'tone': tone,
        'topic_id': topicId,
      };
}

class DraftDetailOut {
  const DraftDetailOut({required this.angle, required this.approvalRequirement, this.approvals, required this.audience, required this.category, this.characterCount, required this.content, required this.contentHash, required this.createdAt, required this.generationModel, required this.hashtags, required this.hook, required this.id, this.image, this.jobs, required this.length, required this.personalReferences, required this.platform, required this.promptVersion, required this.readingLevel, required this.revisionNumber, this.revisions, required this.riskFlags, required this.riskLevel, this.scheduledAt, required this.sourceReferences, required this.status, required this.threadParts, required this.tone, this.topicId, required this.updatedAt, this.validApprovalId, required this.variantGroup, required this.verificationResults, required this.verificationStatus});

  final String angle;
  final String approvalRequirement;
  final List<ApprovalOut>? approvals;
  final String audience;
  final String category;
  final Map<String, dynamic>? characterCount;
  final String content;
  final String contentHash;
  final String createdAt;
  final String generationModel;
  final List<dynamic> hashtags;
  final String hook;
  final String id;
  final DraftImageOut? image;
  final List<PublishingJobOut>? jobs;
  final String length;
  final List<dynamic> personalReferences;
  final String platform;
  final String promptVersion;
  final String readingLevel;
  final int revisionNumber;
  final List<RevisionOut>? revisions;
  final List<dynamic> riskFlags;
  final String riskLevel;
  final String? scheduledAt;
  final List<dynamic> sourceReferences;
  final String status;
  final List<dynamic> threadParts;
  final String tone;
  final String? topicId;
  final String updatedAt;
  final String? validApprovalId;
  final String variantGroup;
  final List<dynamic> verificationResults;
  final String verificationStatus;

  factory DraftDetailOut.fromJson(Map<String, dynamic> json) => DraftDetailOut(
        angle: (json['angle']) as String,
        approvalRequirement: (json['approval_requirement']) as String,
        approvals: json['approvals'] == null ? null : ((json['approvals']) as List<dynamic>).map((e) => ApprovalOut.fromJson((e) as Map<String, dynamic>)).toList(),
        audience: (json['audience']) as String,
        category: (json['category']) as String,
        characterCount: json['character_count'] == null ? null : Map<String, dynamic>.from((json['character_count']) as Map),
        content: (json['content']) as String,
        contentHash: (json['content_hash']) as String,
        createdAt: (json['created_at']) as String,
        generationModel: (json['generation_model']) as String,
        hashtags: ((json['hashtags']) as List<dynamic>).map((e) => e).toList(),
        hook: (json['hook']) as String,
        id: (json['id']) as String,
        image: json['image'] == null ? null : DraftImageOut.fromJson((json['image']) as Map<String, dynamic>),
        jobs: json['jobs'] == null ? null : ((json['jobs']) as List<dynamic>).map((e) => PublishingJobOut.fromJson((e) as Map<String, dynamic>)).toList(),
        length: (json['length']) as String,
        personalReferences: ((json['personal_references']) as List<dynamic>).map((e) => e).toList(),
        platform: (json['platform']) as String,
        promptVersion: (json['prompt_version']) as String,
        readingLevel: (json['reading_level']) as String,
        revisionNumber: ((json['revision_number']) as num).toInt(),
        revisions: json['revisions'] == null ? null : ((json['revisions']) as List<dynamic>).map((e) => RevisionOut.fromJson((e) as Map<String, dynamic>)).toList(),
        riskFlags: ((json['risk_flags']) as List<dynamic>).map((e) => e).toList(),
        riskLevel: (json['risk_level']) as String,
        scheduledAt: json['scheduled_at'] == null ? null : (json['scheduled_at']) as String,
        sourceReferences: ((json['source_references']) as List<dynamic>).map((e) => e).toList(),
        status: (json['status']) as String,
        threadParts: ((json['thread_parts']) as List<dynamic>).map((e) => e).toList(),
        tone: (json['tone']) as String,
        topicId: json['topic_id'] == null ? null : (json['topic_id']) as String,
        updatedAt: (json['updated_at']) as String,
        validApprovalId: json['valid_approval_id'] == null ? null : (json['valid_approval_id']) as String,
        variantGroup: (json['variant_group']) as String,
        verificationResults: ((json['verification_results']) as List<dynamic>).map((e) => e).toList(),
        verificationStatus: (json['verification_status']) as String,
      );

  Map<String, dynamic> toJson() => {
        'angle': angle,
        'approval_requirement': approvalRequirement,
        'approvals': approvals?.map((e) => e.toJson()).toList(),
        'audience': audience,
        'category': category,
        'character_count': characterCount,
        'content': content,
        'content_hash': contentHash,
        'created_at': createdAt,
        'generation_model': generationModel,
        'hashtags': hashtags,
        'hook': hook,
        'id': id,
        'image': image?.toJson(),
        'jobs': jobs?.map((e) => e.toJson()).toList(),
        'length': length,
        'personal_references': personalReferences,
        'platform': platform,
        'prompt_version': promptVersion,
        'reading_level': readingLevel,
        'revision_number': revisionNumber,
        'revisions': revisions?.map((e) => e.toJson()).toList(),
        'risk_flags': riskFlags,
        'risk_level': riskLevel,
        'scheduled_at': scheduledAt,
        'source_references': sourceReferences,
        'status': status,
        'thread_parts': threadParts,
        'tone': tone,
        'topic_id': topicId,
        'updated_at': updatedAt,
        'valid_approval_id': validApprovalId,
        'variant_group': variantGroup,
        'verification_results': verificationResults,
        'verification_status': verificationStatus,
      };
}

class DraftImageOut {
  const DraftImageOut({this.alt, this.creator, this.credit, this.height, this.id, this.imageUrl, this.license, this.licenseUrl, this.pageUrl, this.provider, this.query, this.reason, this.requiresAttribution, this.selected, this.source, required this.status, this.thumbnailUrl, this.title, this.width});

  final String? alt;
  final String? creator;
  final String? credit;
  final int? height;
  final String? id;
  final String? imageUrl;
  final String? license;
  final String? licenseUrl;
  final String? pageUrl;
  final String? provider;
  final String? query;
  final String? reason;
  final bool? requiresAttribution;
  final String? selected;
  final String? source;
  final String status;
  final String? thumbnailUrl;
  final String? title;
  final int? width;

  factory DraftImageOut.fromJson(Map<String, dynamic> json) => DraftImageOut(
        alt: json['alt'] == null ? null : (json['alt']) as String,
        creator: json['creator'] == null ? null : (json['creator']) as String,
        credit: json['credit'] == null ? null : (json['credit']) as String,
        height: json['height'] == null ? null : ((json['height']) as num).toInt(),
        id: json['id'] == null ? null : (json['id']) as String,
        imageUrl: json['image_url'] == null ? null : (json['image_url']) as String,
        license: json['license'] == null ? null : (json['license']) as String,
        licenseUrl: json['license_url'] == null ? null : (json['license_url']) as String,
        pageUrl: json['page_url'] == null ? null : (json['page_url']) as String,
        provider: json['provider'] == null ? null : (json['provider']) as String,
        query: json['query'] == null ? null : (json['query']) as String,
        reason: json['reason'] == null ? null : (json['reason']) as String,
        requiresAttribution: json['requires_attribution'] == null ? null : (json['requires_attribution']) as bool,
        selected: json['selected'] == null ? null : (json['selected']) as String,
        source: json['source'] == null ? null : (json['source']) as String,
        status: (json['status']) as String,
        thumbnailUrl: json['thumbnail_url'] == null ? null : (json['thumbnail_url']) as String,
        title: json['title'] == null ? null : (json['title']) as String,
        width: json['width'] == null ? null : ((json['width']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'alt': alt,
        'creator': creator,
        'credit': credit,
        'height': height,
        'id': id,
        'image_url': imageUrl,
        'license': license,
        'license_url': licenseUrl,
        'page_url': pageUrl,
        'provider': provider,
        'query': query,
        'reason': reason,
        'requires_attribution': requiresAttribution,
        'selected': selected,
        'source': source,
        'status': status,
        'thumbnail_url': thumbnailUrl,
        'title': title,
        'width': width,
      };
}

class DraftOut {
  const DraftOut({required this.angle, required this.approvalRequirement, required this.audience, required this.category, this.characterCount, required this.content, required this.contentHash, required this.createdAt, required this.generationModel, required this.hashtags, required this.hook, required this.id, this.image, required this.length, required this.personalReferences, required this.platform, required this.promptVersion, required this.readingLevel, required this.revisionNumber, required this.riskFlags, required this.riskLevel, this.scheduledAt, required this.sourceReferences, required this.status, required this.threadParts, required this.tone, this.topicId, required this.updatedAt, required this.variantGroup, required this.verificationResults, required this.verificationStatus});

  final String angle;
  final String approvalRequirement;
  final String audience;
  final String category;
  final Map<String, dynamic>? characterCount;
  final String content;
  final String contentHash;
  final String createdAt;
  final String generationModel;
  final List<dynamic> hashtags;
  final String hook;
  final String id;
  final DraftImageOut? image;
  final String length;
  final List<dynamic> personalReferences;
  final String platform;
  final String promptVersion;
  final String readingLevel;
  final int revisionNumber;
  final List<dynamic> riskFlags;
  final String riskLevel;
  final String? scheduledAt;
  final List<dynamic> sourceReferences;
  final String status;
  final List<dynamic> threadParts;
  final String tone;
  final String? topicId;
  final String updatedAt;
  final String variantGroup;
  final List<dynamic> verificationResults;
  final String verificationStatus;

  factory DraftOut.fromJson(Map<String, dynamic> json) => DraftOut(
        angle: (json['angle']) as String,
        approvalRequirement: (json['approval_requirement']) as String,
        audience: (json['audience']) as String,
        category: (json['category']) as String,
        characterCount: json['character_count'] == null ? null : Map<String, dynamic>.from((json['character_count']) as Map),
        content: (json['content']) as String,
        contentHash: (json['content_hash']) as String,
        createdAt: (json['created_at']) as String,
        generationModel: (json['generation_model']) as String,
        hashtags: ((json['hashtags']) as List<dynamic>).map((e) => e).toList(),
        hook: (json['hook']) as String,
        id: (json['id']) as String,
        image: json['image'] == null ? null : DraftImageOut.fromJson((json['image']) as Map<String, dynamic>),
        length: (json['length']) as String,
        personalReferences: ((json['personal_references']) as List<dynamic>).map((e) => e).toList(),
        platform: (json['platform']) as String,
        promptVersion: (json['prompt_version']) as String,
        readingLevel: (json['reading_level']) as String,
        revisionNumber: ((json['revision_number']) as num).toInt(),
        riskFlags: ((json['risk_flags']) as List<dynamic>).map((e) => e).toList(),
        riskLevel: (json['risk_level']) as String,
        scheduledAt: json['scheduled_at'] == null ? null : (json['scheduled_at']) as String,
        sourceReferences: ((json['source_references']) as List<dynamic>).map((e) => e).toList(),
        status: (json['status']) as String,
        threadParts: ((json['thread_parts']) as List<dynamic>).map((e) => e).toList(),
        tone: (json['tone']) as String,
        topicId: json['topic_id'] == null ? null : (json['topic_id']) as String,
        updatedAt: (json['updated_at']) as String,
        variantGroup: (json['variant_group']) as String,
        verificationResults: ((json['verification_results']) as List<dynamic>).map((e) => e).toList(),
        verificationStatus: (json['verification_status']) as String,
      );

  Map<String, dynamic> toJson() => {
        'angle': angle,
        'approval_requirement': approvalRequirement,
        'audience': audience,
        'category': category,
        'character_count': characterCount,
        'content': content,
        'content_hash': contentHash,
        'created_at': createdAt,
        'generation_model': generationModel,
        'hashtags': hashtags,
        'hook': hook,
        'id': id,
        'image': image?.toJson(),
        'length': length,
        'personal_references': personalReferences,
        'platform': platform,
        'prompt_version': promptVersion,
        'reading_level': readingLevel,
        'revision_number': revisionNumber,
        'risk_flags': riskFlags,
        'risk_level': riskLevel,
        'scheduled_at': scheduledAt,
        'source_references': sourceReferences,
        'status': status,
        'thread_parts': threadParts,
        'tone': tone,
        'topic_id': topicId,
        'updated_at': updatedAt,
        'variant_group': variantGroup,
        'verification_results': verificationResults,
        'verification_status': verificationStatus,
      };
}

class DraftPatchIn {
  const DraftPatchIn({this.content, this.hashtags, this.hook, this.note, this.threadParts});

  final String? content;
  final List<String>? hashtags;
  final String? hook;
  final String? note;
  final List<String>? threadParts;

  factory DraftPatchIn.fromJson(Map<String, dynamic> json) => DraftPatchIn(
        content: json['content'] == null ? null : (json['content']) as String,
        hashtags: json['hashtags'] == null ? null : ((json['hashtags']) as List<dynamic>).map((e) => (e) as String).toList(),
        hook: json['hook'] == null ? null : (json['hook']) as String,
        note: json['note'] == null ? null : (json['note']) as String,
        threadParts: json['thread_parts'] == null ? null : ((json['thread_parts']) as List<dynamic>).map((e) => (e) as String).toList(),
      );

  Map<String, dynamic> toJson() => {
        'content': content,
        'hashtags': hashtags,
        'hook': hook,
        'note': note,
        'thread_parts': threadParts,
      };
}

class EmailDraftOut {
  const EmailDraftOut({required this.attachmentName, required this.body, required this.fromAddress, required this.fromName, required this.provider, required this.subject, required this.subjectIsDefault, required this.toAddress});

  final String attachmentName;
  final String body;
  final String fromAddress;
  final String fromName;
  final String provider;
  final String subject;
  final bool subjectIsDefault;
  final String toAddress;

  factory EmailDraftOut.fromJson(Map<String, dynamic> json) => EmailDraftOut(
        attachmentName: (json['attachment_name']) as String,
        body: (json['body']) as String,
        fromAddress: (json['from_address']) as String,
        fromName: (json['from_name']) as String,
        provider: (json['provider']) as String,
        subject: (json['subject']) as String,
        subjectIsDefault: (json['subject_is_default']) as bool,
        toAddress: (json['to_address']) as String,
      );

  Map<String, dynamic> toJson() => {
        'attachment_name': attachmentName,
        'body': body,
        'from_address': fromAddress,
        'from_name': fromName,
        'provider': provider,
        'subject': subject,
        'subject_is_default': subjectIsDefault,
        'to_address': toAddress,
      };
}

class EmailOutcomeIn {
  const EmailOutcomeIn({required this.sent});

  final bool sent;

  factory EmailOutcomeIn.fromJson(Map<String, dynamic> json) => EmailOutcomeIn(
        sent: (json['sent']) as bool,
      );

  Map<String, dynamic> toJson() => {
        'sent': sent,
      };
}

class EmailPreviewOut {
  const EmailPreviewOut({required this.available, this.email, this.reason});

  final bool available;
  final EmailDraftOut? email;
  final String? reason;

  factory EmailPreviewOut.fromJson(Map<String, dynamic> json) => EmailPreviewOut(
        available: (json['available']) as bool,
        email: json['email'] == null ? null : EmailDraftOut.fromJson((json['email']) as Map<String, dynamic>),
        reason: json['reason'] == null ? null : (json['reason']) as String,
      );

  Map<String, dynamic> toJson() => {
        'available': available,
        'email': email?.toJson(),
        'reason': reason,
      };
}

class FactIn {
  const FactIn({required this.factKey, this.label, required this.value});

  final String factKey;
  final String? label;
  final String value;

  factory FactIn.fromJson(Map<String, dynamic> json) => FactIn(
        factKey: (json['fact_key']) as String,
        label: json['label'] == null ? null : (json['label']) as String,
        value: (json['value']) as String,
      );

  Map<String, dynamic> toJson() => {
        'fact_key': factKey,
        'label': label,
        'value': value,
      };
}

class FactOut {
  const FactOut({required this.factKey, required this.isSensitive, required this.label, required this.value, required this.verifiedAt});

  final String factKey;
  final bool isSensitive;
  final String label;
  final String value;
  final String verifiedAt;

  factory FactOut.fromJson(Map<String, dynamic> json) => FactOut(
        factKey: (json['fact_key']) as String,
        isSensitive: (json['is_sensitive']) as bool,
        label: (json['label']) as String,
        value: (json['value']) as String,
        verifiedAt: (json['verified_at']) as String,
      );

  Map<String, dynamic> toJson() => {
        'fact_key': factKey,
        'is_sensitive': isSensitive,
        'label': label,
        'value': value,
        'verified_at': verifiedAt,
      };
}

class FeedbackIn {
  const FeedbackIn({this.comment, this.label, this.rating});

  final String? comment;
  final String? label;
  final int? rating;

  factory FeedbackIn.fromJson(Map<String, dynamic> json) => FeedbackIn(
        comment: json['comment'] == null ? null : (json['comment']) as String,
        label: json['label'] == null ? null : (json['label']) as String,
        rating: json['rating'] == null ? null : ((json['rating']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'comment': comment,
        'label': label,
        'rating': rating,
      };
}

class ForgotPasswordIn {
  const ForgotPasswordIn({required this.email});

  final String email;

  factory ForgotPasswordIn.fromJson(Map<String, dynamic> json) => ForgotPasswordIn(
        email: (json['email']) as String,
      );

  Map<String, dynamic> toJson() => {
        'email': email,
      };
}

class ForgotPasswordOut {
  const ForgotPasswordOut({this.devResetToken, required this.message});

  final String? devResetToken;
  final String message;

  factory ForgotPasswordOut.fromJson(Map<String, dynamic> json) => ForgotPasswordOut(
        devResetToken: json['dev_reset_token'] == null ? null : (json['dev_reset_token']) as String,
        message: (json['message']) as String,
      );

  Map<String, dynamic> toJson() => {
        'dev_reset_token': devResetToken,
        'message': message,
      };
}

class HTTPValidationError {
  const HTTPValidationError({this.detail});

  final List<ValidationError>? detail;

  factory HTTPValidationError.fromJson(Map<String, dynamic> json) => HTTPValidationError(
        detail: json['detail'] == null ? null : ((json['detail']) as List<dynamic>).map((e) => ValidationError.fromJson((e) as Map<String, dynamic>)).toList(),
      );

  Map<String, dynamic> toJson() => {
        'detail': detail?.map((e) => e.toJson()).toList(),
      };
}

class ImagePickIn {
  const ImagePickIn({required this.id, required this.provider});

  final String id;
  final String provider;

  factory ImagePickIn.fromJson(Map<String, dynamic> json) => ImagePickIn(
        id: (json['id']) as String,
        provider: (json['provider']) as String,
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'provider': provider,
      };
}

class ImportOut {
  const ImportOut({this.completedAt, required this.conversationCount, required this.createdAt, required this.duplicateCount, this.errorMessage, required this.excludedCount, required this.failedCount, required this.id, required this.importStatus, required this.messageCount, required this.newMessageCount, required this.progressPercent, required this.provider, required this.rejectedCount, required this.sourceFilename, required this.validationReport});

  final String? completedAt;
  final int conversationCount;
  final String createdAt;
  final int duplicateCount;
  final String? errorMessage;
  final int excludedCount;
  final int failedCount;
  final String id;
  final String importStatus;
  final int messageCount;
  final int newMessageCount;
  final int progressPercent;
  final String provider;
  final int rejectedCount;
  final String sourceFilename;
  final Map<String, dynamic> validationReport;

  factory ImportOut.fromJson(Map<String, dynamic> json) => ImportOut(
        completedAt: json['completed_at'] == null ? null : (json['completed_at']) as String,
        conversationCount: ((json['conversation_count']) as num).toInt(),
        createdAt: (json['created_at']) as String,
        duplicateCount: ((json['duplicate_count']) as num).toInt(),
        errorMessage: json['error_message'] == null ? null : (json['error_message']) as String,
        excludedCount: ((json['excluded_count']) as num).toInt(),
        failedCount: ((json['failed_count']) as num).toInt(),
        id: (json['id']) as String,
        importStatus: (json['import_status']) as String,
        messageCount: ((json['message_count']) as num).toInt(),
        newMessageCount: ((json['new_message_count']) as num).toInt(),
        progressPercent: ((json['progress_percent']) as num).toInt(),
        provider: (json['provider']) as String,
        rejectedCount: ((json['rejected_count']) as num).toInt(),
        sourceFilename: (json['source_filename']) as String,
        validationReport: Map<String, dynamic>.from((json['validation_report']) as Map),
      );

  Map<String, dynamic> toJson() => {
        'completed_at': completedAt,
        'conversation_count': conversationCount,
        'created_at': createdAt,
        'duplicate_count': duplicateCount,
        'error_message': errorMessage,
        'excluded_count': excludedCount,
        'failed_count': failedCount,
        'id': id,
        'import_status': importStatus,
        'message_count': messageCount,
        'new_message_count': newMessageCount,
        'progress_percent': progressPercent,
        'provider': provider,
        'rejected_count': rejectedCount,
        'source_filename': sourceFilename,
        'validation_report': validationReport,
      };
}

class JobDetailOut {
  const JobDetailOut({this.applicationId, this.applicationState, required this.descriptionText, required this.isNew, required this.listing, required this.match, required this.provenance, required this.requirementsPreferred, required this.requirementsRequired});

  final String? applicationId;
  final String? applicationState;
  final String descriptionText;
  final bool isNew;
  final JobListingOut listing;
  final JobMatchOut match;
  final List<ListingSourceOut> provenance;
  final List<dynamic> requirementsPreferred;
  final List<dynamic> requirementsRequired;

  factory JobDetailOut.fromJson(Map<String, dynamic> json) => JobDetailOut(
        applicationId: json['application_id'] == null ? null : (json['application_id']) as String,
        applicationState: json['application_state'] == null ? null : (json['application_state']) as String,
        descriptionText: (json['description_text']) as String,
        isNew: (json['is_new']) as bool,
        listing: JobListingOut.fromJson((json['listing']) as Map<String, dynamic>),
        match: JobMatchOut.fromJson((json['match']) as Map<String, dynamic>),
        provenance: ((json['provenance']) as List<dynamic>).map((e) => ListingSourceOut.fromJson((e) as Map<String, dynamic>)).toList(),
        requirementsPreferred: ((json['requirements_preferred']) as List<dynamic>).map((e) => e).toList(),
        requirementsRequired: ((json['requirements_required']) as List<dynamic>).map((e) => e).toList(),
      );

  Map<String, dynamic> toJson() => {
        'application_id': applicationId,
        'application_state': applicationState,
        'description_text': descriptionText,
        'is_new': isNew,
        'listing': listing.toJson(),
        'match': match.toJson(),
        'provenance': provenance.map((e) => e.toJson()).toList(),
        'requirements_preferred': requirementsPreferred,
        'requirements_required': requirementsRequired,
      };
}

class JobFeedbackIn {
  const JobFeedbackIn({required this.label, this.reason});

  final String label;
  final String? reason;

  factory JobFeedbackIn.fromJson(Map<String, dynamic> json) => JobFeedbackIn(
        label: (json['label']) as String,
        reason: json['reason'] == null ? null : (json['reason']) as String,
      );

  Map<String, dynamic> toJson() => {
        'label': label,
        'reason': reason,
      };
}

class JobListOut {
  const JobListOut({required this.items, required this.page, required this.pageSize, required this.total});

  final List<JobSummaryOut> items;
  final int page;
  final int pageSize;
  final int total;

  factory JobListOut.fromJson(Map<String, dynamic> json) => JobListOut(
        items: ((json['items']) as List<dynamic>).map((e) => JobSummaryOut.fromJson((e) as Map<String, dynamic>)).toList(),
        page: ((json['page']) as num).toInt(),
        pageSize: ((json['page_size']) as num).toInt(),
        total: ((json['total']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'items': items.map((e) => e.toJson()).toList(),
        'page': page,
        'page_size': pageSize,
        'total': total,
      };
}

class JobListingOut {
  const JobListingOut({this.applicationDomain, this.applyUrl, required this.canonicalUrl, this.compensationCurrency, this.compensationMax, this.compensationMin, this.compensationPeriod, this.compensationText, this.contactEmail, this.contactEmailSource, this.deadlineAt, required this.eligibilityStatus, this.eligibilityText, required this.eligibleRegions, this.employerDomain, required this.employerName, this.employmentType, this.extractionMethod, required this.firstSeenAt, required this.id, required this.injectionSuspected, required this.lastCheckedAt, required this.lastSeenAt, required this.listingStatus, this.locationText, this.postedAt, required this.refNumber, required this.remoteStatus, required this.riskFlags, required this.riskLevel, this.seniority, required this.skillsPreferred, required this.skillsRequired, required this.title, required this.verificationStatus});

  final String? applicationDomain;
  final String? applyUrl;
  final String canonicalUrl;
  final String? compensationCurrency;
  final double? compensationMax;
  final double? compensationMin;
  final String? compensationPeriod;
  final String? compensationText;
  final String? contactEmail;
  final String? contactEmailSource;
  final String? deadlineAt;
  final String eligibilityStatus;
  final String? eligibilityText;
  final List<dynamic> eligibleRegions;
  final String? employerDomain;
  final String employerName;
  final String? employmentType;
  final String? extractionMethod;
  final String firstSeenAt;
  final String id;
  final bool injectionSuspected;
  final String lastCheckedAt;
  final String lastSeenAt;
  final String listingStatus;
  final String? locationText;
  final String? postedAt;
  final int refNumber;
  final String remoteStatus;
  final List<dynamic> riskFlags;
  final String riskLevel;
  final String? seniority;
  final List<dynamic> skillsPreferred;
  final List<dynamic> skillsRequired;
  final String title;
  final String verificationStatus;

  factory JobListingOut.fromJson(Map<String, dynamic> json) => JobListingOut(
        applicationDomain: json['application_domain'] == null ? null : (json['application_domain']) as String,
        applyUrl: json['apply_url'] == null ? null : (json['apply_url']) as String,
        canonicalUrl: (json['canonical_url']) as String,
        compensationCurrency: json['compensation_currency'] == null ? null : (json['compensation_currency']) as String,
        compensationMax: json['compensation_max'] == null ? null : ((json['compensation_max']) as num).toDouble(),
        compensationMin: json['compensation_min'] == null ? null : ((json['compensation_min']) as num).toDouble(),
        compensationPeriod: json['compensation_period'] == null ? null : (json['compensation_period']) as String,
        compensationText: json['compensation_text'] == null ? null : (json['compensation_text']) as String,
        contactEmail: json['contact_email'] == null ? null : (json['contact_email']) as String,
        contactEmailSource: json['contact_email_source'] == null ? null : (json['contact_email_source']) as String,
        deadlineAt: json['deadline_at'] == null ? null : (json['deadline_at']) as String,
        eligibilityStatus: (json['eligibility_status']) as String,
        eligibilityText: json['eligibility_text'] == null ? null : (json['eligibility_text']) as String,
        eligibleRegions: ((json['eligible_regions']) as List<dynamic>).map((e) => e).toList(),
        employerDomain: json['employer_domain'] == null ? null : (json['employer_domain']) as String,
        employerName: (json['employer_name']) as String,
        employmentType: json['employment_type'] == null ? null : (json['employment_type']) as String,
        extractionMethod: json['extraction_method'] == null ? null : (json['extraction_method']) as String,
        firstSeenAt: (json['first_seen_at']) as String,
        id: (json['id']) as String,
        injectionSuspected: (json['injection_suspected']) as bool,
        lastCheckedAt: (json['last_checked_at']) as String,
        lastSeenAt: (json['last_seen_at']) as String,
        listingStatus: (json['listing_status']) as String,
        locationText: json['location_text'] == null ? null : (json['location_text']) as String,
        postedAt: json['posted_at'] == null ? null : (json['posted_at']) as String,
        refNumber: ((json['ref_number']) as num).toInt(),
        remoteStatus: (json['remote_status']) as String,
        riskFlags: ((json['risk_flags']) as List<dynamic>).map((e) => e).toList(),
        riskLevel: (json['risk_level']) as String,
        seniority: json['seniority'] == null ? null : (json['seniority']) as String,
        skillsPreferred: ((json['skills_preferred']) as List<dynamic>).map((e) => e).toList(),
        skillsRequired: ((json['skills_required']) as List<dynamic>).map((e) => e).toList(),
        title: (json['title']) as String,
        verificationStatus: (json['verification_status']) as String,
      );

  Map<String, dynamic> toJson() => {
        'application_domain': applicationDomain,
        'apply_url': applyUrl,
        'canonical_url': canonicalUrl,
        'compensation_currency': compensationCurrency,
        'compensation_max': compensationMax,
        'compensation_min': compensationMin,
        'compensation_period': compensationPeriod,
        'compensation_text': compensationText,
        'contact_email': contactEmail,
        'contact_email_source': contactEmailSource,
        'deadline_at': deadlineAt,
        'eligibility_status': eligibilityStatus,
        'eligibility_text': eligibilityText,
        'eligible_regions': eligibleRegions,
        'employer_domain': employerDomain,
        'employer_name': employerName,
        'employment_type': employmentType,
        'extraction_method': extractionMethod,
        'first_seen_at': firstSeenAt,
        'id': id,
        'injection_suspected': injectionSuspected,
        'last_checked_at': lastCheckedAt,
        'last_seen_at': lastSeenAt,
        'listing_status': listingStatus,
        'location_text': locationText,
        'posted_at': postedAt,
        'ref_number': refNumber,
        'remote_status': remoteStatus,
        'risk_flags': riskFlags,
        'risk_level': riskLevel,
        'seniority': seniority,
        'skills_preferred': skillsPreferred,
        'skills_required': skillsRequired,
        'title': title,
        'verification_status': verificationStatus,
      };
}

class JobMatchOut {
  const JobMatchOut({required this.adjacentSkills, required this.createdAt, required this.eligibilityEvidenceJson, required this.exclusionReasons, required this.explanation, this.feedback, required this.hardExcluded, required this.matchedSkills, required this.missingSkills, required this.score, required this.scoreBreakdownJson, required this.scoreVersion, required this.status});

  final List<dynamic> adjacentSkills;
  final String createdAt;
  final Map<String, dynamic> eligibilityEvidenceJson;
  final List<dynamic> exclusionReasons;
  final String explanation;
  final String? feedback;
  final bool hardExcluded;
  final List<dynamic> matchedSkills;
  final List<dynamic> missingSkills;
  final double score;
  final Map<String, dynamic> scoreBreakdownJson;
  final String scoreVersion;
  final String status;

  factory JobMatchOut.fromJson(Map<String, dynamic> json) => JobMatchOut(
        adjacentSkills: ((json['adjacent_skills']) as List<dynamic>).map((e) => e).toList(),
        createdAt: (json['created_at']) as String,
        eligibilityEvidenceJson: Map<String, dynamic>.from((json['eligibility_evidence_json']) as Map),
        exclusionReasons: ((json['exclusion_reasons']) as List<dynamic>).map((e) => e).toList(),
        explanation: (json['explanation']) as String,
        feedback: json['feedback'] == null ? null : (json['feedback']) as String,
        hardExcluded: (json['hard_excluded']) as bool,
        matchedSkills: ((json['matched_skills']) as List<dynamic>).map((e) => e).toList(),
        missingSkills: ((json['missing_skills']) as List<dynamic>).map((e) => e).toList(),
        score: ((json['score']) as num).toDouble(),
        scoreBreakdownJson: Map<String, dynamic>.from((json['score_breakdown_json']) as Map),
        scoreVersion: (json['score_version']) as String,
        status: (json['status']) as String,
      );

  Map<String, dynamic> toJson() => {
        'adjacent_skills': adjacentSkills,
        'created_at': createdAt,
        'eligibility_evidence_json': eligibilityEvidenceJson,
        'exclusion_reasons': exclusionReasons,
        'explanation': explanation,
        'feedback': feedback,
        'hard_excluded': hardExcluded,
        'matched_skills': matchedSkills,
        'missing_skills': missingSkills,
        'score': score,
        'score_breakdown_json': scoreBreakdownJson,
        'score_version': scoreVersion,
        'status': status,
      };
}

class JobPreferencesIn {
  const JobPreferencesIn({this.blockedEmployers, this.eligibleRegions, this.excludeTerms, this.includeTerms, this.jobSkills, this.notifyMinScore, this.roleFamilies, this.runTimes, this.salaryCurrency, this.salaryFloor, this.salaryPeriod, this.scheduleEnabled, this.scoreWeights, this.seniority, this.timezone, this.userCountry, this.workTypes});

  final List<String>? blockedEmployers;
  final List<String>? eligibleRegions;
  final List<String>? excludeTerms;
  final List<String>? includeTerms;
  final List<Map<String, dynamic>>? jobSkills;
  final int? notifyMinScore;
  final List<String>? roleFamilies;
  final List<String>? runTimes;
  final String? salaryCurrency;
  final double? salaryFloor;
  final String? salaryPeriod;
  final bool? scheduleEnabled;
  final Map<String, dynamic>? scoreWeights;
  final List<String>? seniority;
  final String? timezone;
  final String? userCountry;
  final List<String>? workTypes;

  factory JobPreferencesIn.fromJson(Map<String, dynamic> json) => JobPreferencesIn(
        blockedEmployers: json['blocked_employers'] == null ? null : ((json['blocked_employers']) as List<dynamic>).map((e) => (e) as String).toList(),
        eligibleRegions: json['eligible_regions'] == null ? null : ((json['eligible_regions']) as List<dynamic>).map((e) => (e) as String).toList(),
        excludeTerms: json['exclude_terms'] == null ? null : ((json['exclude_terms']) as List<dynamic>).map((e) => (e) as String).toList(),
        includeTerms: json['include_terms'] == null ? null : ((json['include_terms']) as List<dynamic>).map((e) => (e) as String).toList(),
        jobSkills: json['job_skills'] == null ? null : ((json['job_skills']) as List<dynamic>).map((e) => Map<String, dynamic>.from((e) as Map)).toList(),
        notifyMinScore: json['notify_min_score'] == null ? null : ((json['notify_min_score']) as num).toInt(),
        roleFamilies: json['role_families'] == null ? null : ((json['role_families']) as List<dynamic>).map((e) => (e) as String).toList(),
        runTimes: json['run_times'] == null ? null : ((json['run_times']) as List<dynamic>).map((e) => (e) as String).toList(),
        salaryCurrency: json['salary_currency'] == null ? null : (json['salary_currency']) as String,
        salaryFloor: json['salary_floor'] == null ? null : ((json['salary_floor']) as num).toDouble(),
        salaryPeriod: json['salary_period'] == null ? null : (json['salary_period']) as String,
        scheduleEnabled: json['schedule_enabled'] == null ? null : (json['schedule_enabled']) as bool,
        scoreWeights: json['score_weights'] == null ? null : Map<String, dynamic>.from((json['score_weights']) as Map),
        seniority: json['seniority'] == null ? null : ((json['seniority']) as List<dynamic>).map((e) => (e) as String).toList(),
        timezone: json['timezone'] == null ? null : (json['timezone']) as String,
        userCountry: json['user_country'] == null ? null : (json['user_country']) as String,
        workTypes: json['work_types'] == null ? null : ((json['work_types']) as List<dynamic>).map((e) => (e) as String).toList(),
      );

  Map<String, dynamic> toJson() => {
        'blocked_employers': blockedEmployers,
        'eligible_regions': eligibleRegions,
        'exclude_terms': excludeTerms,
        'include_terms': includeTerms,
        'job_skills': jobSkills,
        'notify_min_score': notifyMinScore,
        'role_families': roleFamilies,
        'run_times': runTimes,
        'salary_currency': salaryCurrency,
        'salary_floor': salaryFloor,
        'salary_period': salaryPeriod,
        'schedule_enabled': scheduleEnabled,
        'score_weights': scoreWeights,
        'seniority': seniority,
        'timezone': timezone,
        'user_country': userCountry,
        'work_types': workTypes,
      };
}

class JobPreferencesOut {
  const JobPreferencesOut({required this.blockedEmployers, required this.discoveryPaused, required this.eligibleRegions, required this.excludeTerms, required this.includeTerms, required this.jobSkills, required this.learnedAdjustments, this.nextRuns, required this.notifyMinScore, required this.preparationPaused, required this.roleFamilies, required this.runTimes, this.salaryCurrency, this.salaryFloor, required this.salaryPeriod, required this.scheduleEnabled, this.scoreWeights, required this.seniority, required this.submissionsPaused, required this.timezone, this.userCountry, required this.workTypes});

  final List<dynamic> blockedEmployers;
  final bool discoveryPaused;
  final List<dynamic> eligibleRegions;
  final List<dynamic> excludeTerms;
  final List<dynamic> includeTerms;
  final List<dynamic> jobSkills;
  final Map<String, dynamic> learnedAdjustments;
  final List<String>? nextRuns;
  final int notifyMinScore;
  final bool preparationPaused;
  final List<dynamic> roleFamilies;
  final List<dynamic> runTimes;
  final String? salaryCurrency;
  final double? salaryFloor;
  final String salaryPeriod;
  final bool scheduleEnabled;
  final Map<String, dynamic>? scoreWeights;
  final List<dynamic> seniority;
  final bool submissionsPaused;
  final String timezone;
  final String? userCountry;
  final List<dynamic> workTypes;

  factory JobPreferencesOut.fromJson(Map<String, dynamic> json) => JobPreferencesOut(
        blockedEmployers: ((json['blocked_employers']) as List<dynamic>).map((e) => e).toList(),
        discoveryPaused: (json['discovery_paused']) as bool,
        eligibleRegions: ((json['eligible_regions']) as List<dynamic>).map((e) => e).toList(),
        excludeTerms: ((json['exclude_terms']) as List<dynamic>).map((e) => e).toList(),
        includeTerms: ((json['include_terms']) as List<dynamic>).map((e) => e).toList(),
        jobSkills: ((json['job_skills']) as List<dynamic>).map((e) => e).toList(),
        learnedAdjustments: Map<String, dynamic>.from((json['learned_adjustments']) as Map),
        nextRuns: json['next_runs'] == null ? null : ((json['next_runs']) as List<dynamic>).map((e) => (e) as String).toList(),
        notifyMinScore: ((json['notify_min_score']) as num).toInt(),
        preparationPaused: (json['preparation_paused']) as bool,
        roleFamilies: ((json['role_families']) as List<dynamic>).map((e) => e).toList(),
        runTimes: ((json['run_times']) as List<dynamic>).map((e) => e).toList(),
        salaryCurrency: json['salary_currency'] == null ? null : (json['salary_currency']) as String,
        salaryFloor: json['salary_floor'] == null ? null : ((json['salary_floor']) as num).toDouble(),
        salaryPeriod: (json['salary_period']) as String,
        scheduleEnabled: (json['schedule_enabled']) as bool,
        scoreWeights: json['score_weights'] == null ? null : Map<String, dynamic>.from((json['score_weights']) as Map),
        seniority: ((json['seniority']) as List<dynamic>).map((e) => e).toList(),
        submissionsPaused: (json['submissions_paused']) as bool,
        timezone: (json['timezone']) as String,
        userCountry: json['user_country'] == null ? null : (json['user_country']) as String,
        workTypes: ((json['work_types']) as List<dynamic>).map((e) => e).toList(),
      );

  Map<String, dynamic> toJson() => {
        'blocked_employers': blockedEmployers,
        'discovery_paused': discoveryPaused,
        'eligible_regions': eligibleRegions,
        'exclude_terms': excludeTerms,
        'include_terms': includeTerms,
        'job_skills': jobSkills,
        'learned_adjustments': learnedAdjustments,
        'next_runs': nextRuns,
        'notify_min_score': notifyMinScore,
        'preparation_paused': preparationPaused,
        'role_families': roleFamilies,
        'run_times': runTimes,
        'salary_currency': salaryCurrency,
        'salary_floor': salaryFloor,
        'salary_period': salaryPeriod,
        'schedule_enabled': scheduleEnabled,
        'score_weights': scoreWeights,
        'seniority': seniority,
        'submissions_paused': submissionsPaused,
        'timezone': timezone,
        'user_country': userCountry,
        'work_types': workTypes,
      };
}

class JobSourceOut {
  const JobSourceOut({required this.authorizationStatus, required this.capabilitiesJson, required this.connectorType, required this.displayName, required this.enabled, required this.healthStatus, required this.id, this.lastErrorAt, this.lastErrorCode, this.lastSuccessAt, required this.paused, required this.providerKey, required this.rateLimitPolicy, this.termsReviewNotes, required this.termsReviewStatus, this.termsReviewedAt, this.termsUrl});

  final String authorizationStatus;
  final Map<String, dynamic> capabilitiesJson;
  final String connectorType;
  final String displayName;
  final bool enabled;
  final String healthStatus;
  final String id;
  final String? lastErrorAt;
  final String? lastErrorCode;
  final String? lastSuccessAt;
  final bool paused;
  final String providerKey;
  final Map<String, dynamic> rateLimitPolicy;
  final String? termsReviewNotes;
  final String termsReviewStatus;
  final String? termsReviewedAt;
  final String? termsUrl;

  factory JobSourceOut.fromJson(Map<String, dynamic> json) => JobSourceOut(
        authorizationStatus: (json['authorization_status']) as String,
        capabilitiesJson: Map<String, dynamic>.from((json['capabilities_json']) as Map),
        connectorType: (json['connector_type']) as String,
        displayName: (json['display_name']) as String,
        enabled: (json['enabled']) as bool,
        healthStatus: (json['health_status']) as String,
        id: (json['id']) as String,
        lastErrorAt: json['last_error_at'] == null ? null : (json['last_error_at']) as String,
        lastErrorCode: json['last_error_code'] == null ? null : (json['last_error_code']) as String,
        lastSuccessAt: json['last_success_at'] == null ? null : (json['last_success_at']) as String,
        paused: (json['paused']) as bool,
        providerKey: (json['provider_key']) as String,
        rateLimitPolicy: Map<String, dynamic>.from((json['rate_limit_policy']) as Map),
        termsReviewNotes: json['terms_review_notes'] == null ? null : (json['terms_review_notes']) as String,
        termsReviewStatus: (json['terms_review_status']) as String,
        termsReviewedAt: json['terms_reviewed_at'] == null ? null : (json['terms_reviewed_at']) as String,
        termsUrl: json['terms_url'] == null ? null : (json['terms_url']) as String,
      );

  Map<String, dynamic> toJson() => {
        'authorization_status': authorizationStatus,
        'capabilities_json': capabilitiesJson,
        'connector_type': connectorType,
        'display_name': displayName,
        'enabled': enabled,
        'health_status': healthStatus,
        'id': id,
        'last_error_at': lastErrorAt,
        'last_error_code': lastErrorCode,
        'last_success_at': lastSuccessAt,
        'paused': paused,
        'provider_key': providerKey,
        'rate_limit_policy': rateLimitPolicy,
        'terms_review_notes': termsReviewNotes,
        'terms_review_status': termsReviewStatus,
        'terms_reviewed_at': termsReviewedAt,
        'terms_url': termsUrl,
      };
}

class JobSummaryOut {
  const JobSummaryOut({this.applicationState, required this.isNew, required this.listing, required this.match});

  final String? applicationState;
  final bool isNew;
  final JobListingOut listing;
  final JobMatchOut match;

  factory JobSummaryOut.fromJson(Map<String, dynamic> json) => JobSummaryOut(
        applicationState: json['application_state'] == null ? null : (json['application_state']) as String,
        isNew: (json['is_new']) as bool,
        listing: JobListingOut.fromJson((json['listing']) as Map<String, dynamic>),
        match: JobMatchOut.fromJson((json['match']) as Map<String, dynamic>),
      );

  Map<String, dynamic> toJson() => {
        'application_state': applicationState,
        'is_new': isNew,
        'listing': listing.toJson(),
        'match': match.toJson(),
      };
}

class JobsPauseIn {
  const JobsPauseIn({this.paused, required this.scope});

  final bool? paused;
  final String scope;

  factory JobsPauseIn.fromJson(Map<String, dynamic> json) => JobsPauseIn(
        paused: json['paused'] == null ? null : (json['paused']) as bool,
        scope: (json['scope']) as String,
      );

  Map<String, dynamic> toJson() => {
        'paused': paused,
        'scope': scope,
      };
}

class LinkExistingOut {
  const LinkExistingOut({this.applicationId, this.applicationState, required this.jobId, required this.refNumber});

  final String? applicationId;
  final String? applicationState;
  final String jobId;
  final int refNumber;

  factory LinkExistingOut.fromJson(Map<String, dynamic> json) => LinkExistingOut(
        applicationId: json['application_id'] == null ? null : (json['application_id']) as String,
        applicationState: json['application_state'] == null ? null : (json['application_state']) as String,
        jobId: (json['job_id']) as String,
        refNumber: ((json['ref_number']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'application_id': applicationId,
        'application_state': applicationState,
        'job_id': jobId,
        'ref_number': refNumber,
      };
}

class LinkFieldsIn {
  const LinkFieldsIn({this.compensationText, this.employer, this.employmentType, this.locationText, this.title});

  final String? compensationText;
  final String? employer;
  final String? employmentType;
  final String? locationText;
  final String? title;

  factory LinkFieldsIn.fromJson(Map<String, dynamic> json) => LinkFieldsIn(
        compensationText: json['compensation_text'] == null ? null : (json['compensation_text']) as String,
        employer: json['employer'] == null ? null : (json['employer']) as String,
        employmentType: json['employment_type'] == null ? null : (json['employment_type']) as String,
        locationText: json['location_text'] == null ? null : (json['location_text']) as String,
        title: json['title'] == null ? null : (json['title']) as String,
      );

  Map<String, dynamic> toJson() => {
        'compensation_text': compensationText,
        'employer': employer,
        'employment_type': employmentType,
        'location_text': locationText,
        'title': title,
      };
}

class LinkFieldsOut {
  const LinkFieldsOut({this.applyUrl, this.compensationText, required this.descriptionChars, required this.descriptionExcerpt, required this.employer, this.employmentType, this.locationText, required this.title});

  final String? applyUrl;
  final String? compensationText;
  final int descriptionChars;
  final String descriptionExcerpt;
  final String employer;
  final String? employmentType;
  final String? locationText;
  final String title;

  factory LinkFieldsOut.fromJson(Map<String, dynamic> json) => LinkFieldsOut(
        applyUrl: json['apply_url'] == null ? null : (json['apply_url']) as String,
        compensationText: json['compensation_text'] == null ? null : (json['compensation_text']) as String,
        descriptionChars: ((json['description_chars']) as num).toInt(),
        descriptionExcerpt: (json['description_excerpt']) as String,
        employer: (json['employer']) as String,
        employmentType: json['employment_type'] == null ? null : (json['employment_type']) as String,
        locationText: json['location_text'] == null ? null : (json['location_text']) as String,
        title: (json['title']) as String,
      );

  Map<String, dynamic> toJson() => {
        'apply_url': applyUrl,
        'compensation_text': compensationText,
        'description_chars': descriptionChars,
        'description_excerpt': descriptionExcerpt,
        'employer': employer,
        'employment_type': employmentType,
        'location_text': locationText,
        'title': title,
      };
}

class LinkHistoryOut {
  const LinkHistoryOut({this.applicationId, this.applicationState, this.employer, this.errorCode, required this.id, this.jobId, required this.status, this.title, required this.updatedAt, required this.url});

  final String? applicationId;
  final String? applicationState;
  final String? employer;
  final String? errorCode;
  final String id;
  final String? jobId;
  final String status;
  final String? title;
  final String updatedAt;
  final String url;

  factory LinkHistoryOut.fromJson(Map<String, dynamic> json) => LinkHistoryOut(
        applicationId: json['application_id'] == null ? null : (json['application_id']) as String,
        applicationState: json['application_state'] == null ? null : (json['application_state']) as String,
        employer: json['employer'] == null ? null : (json['employer']) as String,
        errorCode: json['error_code'] == null ? null : (json['error_code']) as String,
        id: (json['id']) as String,
        jobId: json['job_id'] == null ? null : (json['job_id']) as String,
        status: (json['status']) as String,
        title: json['title'] == null ? null : (json['title']) as String,
        updatedAt: (json['updated_at']) as String,
        url: (json['url']) as String,
      );

  Map<String, dynamic> toJson() => {
        'application_id': applicationId,
        'application_state': applicationState,
        'employer': employer,
        'error_code': errorCode,
        'id': id,
        'job_id': jobId,
        'status': status,
        'title': title,
        'updated_at': updatedAt,
        'url': url,
      };
}

class LinkImportIn {
  const LinkImportIn({this.acknowledgeRisk, this.overrides, this.prepare, this.text, required this.url});

  final bool? acknowledgeRisk;
  final LinkFieldsIn? overrides;
  final bool? prepare;
  final String? text;
  final String url;

  factory LinkImportIn.fromJson(Map<String, dynamic> json) => LinkImportIn(
        acknowledgeRisk: json['acknowledge_risk'] == null ? null : (json['acknowledge_risk']) as bool,
        overrides: json['overrides'] == null ? null : LinkFieldsIn.fromJson((json['overrides']) as Map<String, dynamic>),
        prepare: json['prepare'] == null ? null : (json['prepare']) as bool,
        text: json['text'] == null ? null : (json['text']) as String,
        url: (json['url']) as String,
      );

  Map<String, dynamic> toJson() => {
        'acknowledge_risk': acknowledgeRisk,
        'overrides': overrides?.toJson(),
        'prepare': prepare,
        'text': text,
        'url': url,
      };
}

class LinkImportOut {
  const LinkImportOut({this.applicationId, this.applicationState, required this.importId, required this.jobId, required this.message, required this.overridesApplied, required this.refNumber, required this.reused});

  final String? applicationId;
  final String? applicationState;
  final String importId;
  final String jobId;
  final String message;
  final bool overridesApplied;
  final int refNumber;
  final bool reused;

  factory LinkImportOut.fromJson(Map<String, dynamic> json) => LinkImportOut(
        applicationId: json['application_id'] == null ? null : (json['application_id']) as String,
        applicationState: json['application_state'] == null ? null : (json['application_state']) as String,
        importId: (json['import_id']) as String,
        jobId: (json['job_id']) as String,
        message: (json['message']) as String,
        overridesApplied: (json['overrides_applied']) as bool,
        refNumber: ((json['ref_number']) as num).toInt(),
        reused: (json['reused']) as bool,
      );

  Map<String, dynamic> toJson() => {
        'application_id': applicationId,
        'application_state': applicationState,
        'import_id': importId,
        'job_id': jobId,
        'message': message,
        'overrides_applied': overridesApplied,
        'ref_number': refNumber,
        'reused': reused,
      };
}

class LinkPreviewIn {
  const LinkPreviewIn({this.text, required this.url});

  final String? text;
  final String url;

  factory LinkPreviewIn.fromJson(Map<String, dynamic> json) => LinkPreviewIn(
        text: json['text'] == null ? null : (json['text']) as String,
        url: (json['url']) as String,
      );

  Map<String, dynamic> toJson() => {
        'text': text,
        'url': url,
      };
}

class LinkPreviewOut {
  const LinkPreviewOut({required this.canonicalUrl, this.eligibilityStatus, this.eligibilityText, this.existing, this.extractionMethod, this.fieldSources, this.fields, this.injectionSuspected, this.message, this.reason, this.remoteStatus, this.requirementsPreferred, this.requirementsRequired, this.riskFlags, this.riskLevel, this.skillsRequired, required this.status, required this.url});

  final String canonicalUrl;
  final String? eligibilityStatus;
  final String? eligibilityText;
  final LinkExistingOut? existing;
  final String? extractionMethod;
  final Map<String, dynamic>? fieldSources;
  final LinkFieldsOut? fields;
  final bool? injectionSuspected;
  final String? message;
  final String? reason;
  final String? remoteStatus;
  final List<String>? requirementsPreferred;
  final List<String>? requirementsRequired;
  final List<Map<String, dynamic>>? riskFlags;
  final String? riskLevel;
  final List<String>? skillsRequired;
  final String status;
  final String url;

  factory LinkPreviewOut.fromJson(Map<String, dynamic> json) => LinkPreviewOut(
        canonicalUrl: (json['canonical_url']) as String,
        eligibilityStatus: json['eligibility_status'] == null ? null : (json['eligibility_status']) as String,
        eligibilityText: json['eligibility_text'] == null ? null : (json['eligibility_text']) as String,
        existing: json['existing'] == null ? null : LinkExistingOut.fromJson((json['existing']) as Map<String, dynamic>),
        extractionMethod: json['extraction_method'] == null ? null : (json['extraction_method']) as String,
        fieldSources: json['field_sources'] == null ? null : Map<String, dynamic>.from((json['field_sources']) as Map),
        fields: json['fields'] == null ? null : LinkFieldsOut.fromJson((json['fields']) as Map<String, dynamic>),
        injectionSuspected: json['injection_suspected'] == null ? null : (json['injection_suspected']) as bool,
        message: json['message'] == null ? null : (json['message']) as String,
        reason: json['reason'] == null ? null : (json['reason']) as String,
        remoteStatus: json['remote_status'] == null ? null : (json['remote_status']) as String,
        requirementsPreferred: json['requirements_preferred'] == null ? null : ((json['requirements_preferred']) as List<dynamic>).map((e) => (e) as String).toList(),
        requirementsRequired: json['requirements_required'] == null ? null : ((json['requirements_required']) as List<dynamic>).map((e) => (e) as String).toList(),
        riskFlags: json['risk_flags'] == null ? null : ((json['risk_flags']) as List<dynamic>).map((e) => Map<String, dynamic>.from((e) as Map)).toList(),
        riskLevel: json['risk_level'] == null ? null : (json['risk_level']) as String,
        skillsRequired: json['skills_required'] == null ? null : ((json['skills_required']) as List<dynamic>).map((e) => (e) as String).toList(),
        status: (json['status']) as String,
        url: (json['url']) as String,
      );

  Map<String, dynamic> toJson() => {
        'canonical_url': canonicalUrl,
        'eligibility_status': eligibilityStatus,
        'eligibility_text': eligibilityText,
        'existing': existing?.toJson(),
        'extraction_method': extractionMethod,
        'field_sources': fieldSources,
        'fields': fields?.toJson(),
        'injection_suspected': injectionSuspected,
        'message': message,
        'reason': reason,
        'remote_status': remoteStatus,
        'requirements_preferred': requirementsPreferred,
        'requirements_required': requirementsRequired,
        'risk_flags': riskFlags,
        'risk_level': riskLevel,
        'skills_required': skillsRequired,
        'status': status,
        'url': url,
      };
}

class ListingSourceOut {
  const ListingSourceOut({this.externalId, required this.retrievedAt, required this.sourceExcerpt, this.sourceId, required this.sourceUrl});

  final String? externalId;
  final String retrievedAt;
  final String sourceExcerpt;
  final String? sourceId;
  final String sourceUrl;

  factory ListingSourceOut.fromJson(Map<String, dynamic> json) => ListingSourceOut(
        externalId: json['external_id'] == null ? null : (json['external_id']) as String,
        retrievedAt: (json['retrieved_at']) as String,
        sourceExcerpt: (json['source_excerpt']) as String,
        sourceId: json['source_id'] == null ? null : (json['source_id']) as String,
        sourceUrl: (json['source_url']) as String,
      );

  Map<String, dynamic> toJson() => {
        'external_id': externalId,
        'retrieved_at': retrievedAt,
        'source_excerpt': sourceExcerpt,
        'source_id': sourceId,
        'source_url': sourceUrl,
      };
}

class LoginIn {
  const LoginIn({this.client, required this.email, required this.password});

  final String? client;
  final String email;
  final String password;

  factory LoginIn.fromJson(Map<String, dynamic> json) => LoginIn(
        client: json['client'] == null ? null : (json['client']) as String,
        email: (json['email']) as String,
        password: (json['password']) as String,
      );

  Map<String, dynamic> toJson() => {
        'client': client,
        'email': email,
        'password': password,
      };
}

class MailAccountOut {
  const MailAccountOut({required this.createdAt, required this.displayName, required this.emailAddress, required this.id, required this.isDefault, this.lastError, this.lastVerifiedAt, required this.provider, this.smtpHost, this.smtpPort, this.smtpSecurity, required this.status});

  final String createdAt;
  final String displayName;
  final String emailAddress;
  final String id;
  final bool isDefault;
  final String? lastError;
  final String? lastVerifiedAt;
  final String provider;
  final String? smtpHost;
  final int? smtpPort;
  final String? smtpSecurity;
  final String status;

  factory MailAccountOut.fromJson(Map<String, dynamic> json) => MailAccountOut(
        createdAt: (json['created_at']) as String,
        displayName: (json['display_name']) as String,
        emailAddress: (json['email_address']) as String,
        id: (json['id']) as String,
        isDefault: (json['is_default']) as bool,
        lastError: json['last_error'] == null ? null : (json['last_error']) as String,
        lastVerifiedAt: json['last_verified_at'] == null ? null : (json['last_verified_at']) as String,
        provider: (json['provider']) as String,
        smtpHost: json['smtp_host'] == null ? null : (json['smtp_host']) as String,
        smtpPort: json['smtp_port'] == null ? null : ((json['smtp_port']) as num).toInt(),
        smtpSecurity: json['smtp_security'] == null ? null : (json['smtp_security']) as String,
        status: (json['status']) as String,
      );

  Map<String, dynamic> toJson() => {
        'created_at': createdAt,
        'display_name': displayName,
        'email_address': emailAddress,
        'id': id,
        'is_default': isDefault,
        'last_error': lastError,
        'last_verified_at': lastVerifiedAt,
        'provider': provider,
        'smtp_host': smtpHost,
        'smtp_port': smtpPort,
        'smtp_security': smtpSecurity,
        'status': status,
      };
}

class MailAccountsOut {
  const MailAccountsOut({required this.accounts, this.applicantEmail, required this.apps});

  final List<MailAccountOut> accounts;
  final String? applicantEmail;
  final Map<String, dynamic> apps;

  factory MailAccountsOut.fromJson(Map<String, dynamic> json) => MailAccountsOut(
        accounts: ((json['accounts']) as List<dynamic>).map((e) => MailAccountOut.fromJson((e) as Map<String, dynamic>)).toList(),
        applicantEmail: json['applicant_email'] == null ? null : (json['applicant_email']) as String,
        apps: Map<String, dynamic>.from((json['apps']) as Map),
      );

  Map<String, dynamic> toJson() => {
        'accounts': accounts.map((e) => e.toJson()).toList(),
        'applicant_email': applicantEmail,
        'apps': apps,
      };
}

class MailAppIn {
  const MailAppIn({required this.clientId, required this.clientSecret, this.tenant});

  final String clientId;
  final String clientSecret;
  final String? tenant;

  factory MailAppIn.fromJson(Map<String, dynamic> json) => MailAppIn(
        clientId: (json['client_id']) as String,
        clientSecret: (json['client_secret']) as String,
        tenant: json['tenant'] == null ? null : (json['tenant']) as String,
      );

  Map<String, dynamic> toJson() => {
        'client_id': clientId,
        'client_secret': clientSecret,
        'tenant': tenant,
      };
}

class MailAppOut {
  const MailAppOut({this.clientIdHint, required this.configured, this.tenant});

  final String? clientIdHint;
  final bool configured;
  final String? tenant;

  factory MailAppOut.fromJson(Map<String, dynamic> json) => MailAppOut(
        clientIdHint: json['client_id_hint'] == null ? null : (json['client_id_hint']) as String,
        configured: (json['configured']) as bool,
        tenant: json['tenant'] == null ? null : (json['tenant']) as String,
      );

  Map<String, dynamic> toJson() => {
        'client_id_hint': clientIdHint,
        'configured': configured,
        'tenant': tenant,
      };
}

class ManualJobIn {
  const ManualJobIn({this.employer, this.text, this.title, required this.url});

  final String? employer;
  final String? text;
  final String? title;
  final String url;

  factory ManualJobIn.fromJson(Map<String, dynamic> json) => ManualJobIn(
        employer: json['employer'] == null ? null : (json['employer']) as String,
        text: json['text'] == null ? null : (json['text']) as String,
        title: json['title'] == null ? null : (json['title']) as String,
        url: (json['url']) as String,
      );

  Map<String, dynamic> toJson() => {
        'employer': employer,
        'text': text,
        'title': title,
        'url': url,
      };
}

class ManualPublishIn {
  const ManualPublishIn({this.externalUrl});

  final String? externalUrl;

  factory ManualPublishIn.fromJson(Map<String, dynamic> json) => ManualPublishIn(
        externalUrl: json['external_url'] == null ? null : (json['external_url']) as String,
      );

  Map<String, dynamic> toJson() => {
        'external_url': externalUrl,
      };
}

class MarkSubmittedIn {
  const MarkSubmittedIn({this.reference});

  final String? reference;

  factory MarkSubmittedIn.fromJson(Map<String, dynamic> json) => MarkSubmittedIn(
        reference: json['reference'] == null ? null : (json['reference']) as String,
      );

  Map<String, dynamic> toJson() => {
        'reference': reference,
      };
}

class Message {
  const Message({required this.message});

  final String message;

  factory Message.fromJson(Map<String, dynamic> json) => Message(
        message: (json['message']) as String,
      );

  Map<String, dynamic> toJson() => {
        'message': message,
      };
}

class MessageInclusionIn {
  const MessageInclusionIn({required this.included});

  final bool included;

  factory MessageInclusionIn.fromJson(Map<String, dynamic> json) => MessageInclusionIn(
        included: (json['included']) as bool,
      );

  Map<String, dynamic> toJson() => {
        'included': included,
      };
}

class MessageOut {
  const MessageOut({required this.content, this.exclusionReason, required this.id, required this.includedInAnalysis, required this.injectionSuspected, required this.role, required this.sensitiveCategories, this.sourceTimestamp});

  final String content;
  final String? exclusionReason;
  final String id;
  final bool includedInAnalysis;
  final bool injectionSuspected;
  final String role;
  final List<dynamic> sensitiveCategories;
  final String? sourceTimestamp;

  factory MessageOut.fromJson(Map<String, dynamic> json) => MessageOut(
        content: (json['content']) as String,
        exclusionReason: json['exclusion_reason'] == null ? null : (json['exclusion_reason']) as String,
        id: (json['id']) as String,
        includedInAnalysis: (json['included_in_analysis']) as bool,
        injectionSuspected: (json['injection_suspected']) as bool,
        role: (json['role']) as String,
        sensitiveCategories: ((json['sensitive_categories']) as List<dynamic>).map((e) => e).toList(),
        sourceTimestamp: json['source_timestamp'] == null ? null : (json['source_timestamp']) as String,
      );

  Map<String, dynamic> toJson() => {
        'content': content,
        'exclusion_reason': exclusionReason,
        'id': id,
        'included_in_analysis': includedInAnalysis,
        'injection_suspected': injectionSuspected,
        'role': role,
        'sensitive_categories': sensitiveCategories,
        'source_timestamp': sourceTimestamp,
      };
}

class NotificationOut {
  const NotificationOut({required this.body, required this.createdAt, this.deepLink, required this.id, required this.itemStatus, this.readAt, this.resourceId, this.resourceType, required this.severity, required this.title, required this.type_});

  final String body;
  final String createdAt;
  final String? deepLink;
  final String id;
  final String itemStatus;
  final String? readAt;
  final String? resourceId;
  final String? resourceType;
  final String severity;
  final String title;
  final String type_;

  factory NotificationOut.fromJson(Map<String, dynamic> json) => NotificationOut(
        body: (json['body']) as String,
        createdAt: (json['created_at']) as String,
        deepLink: json['deep_link'] == null ? null : (json['deep_link']) as String,
        id: (json['id']) as String,
        itemStatus: (json['item_status']) as String,
        readAt: json['read_at'] == null ? null : (json['read_at']) as String,
        resourceId: json['resource_id'] == null ? null : (json['resource_id']) as String,
        resourceType: json['resource_type'] == null ? null : (json['resource_type']) as String,
        severity: (json['severity']) as String,
        title: (json['title']) as String,
        type_: (json['type']) as String,
      );

  Map<String, dynamic> toJson() => {
        'body': body,
        'created_at': createdAt,
        'deep_link': deepLink,
        'id': id,
        'item_status': itemStatus,
        'read_at': readAt,
        'resource_id': resourceId,
        'resource_type': resourceType,
        'severity': severity,
        'title': title,
        'type': type_,
      };
}

class OAuthStartOut {
  const OAuthStartOut({required this.authorizationUrl, required this.provider});

  final String authorizationUrl;
  final String provider;

  factory OAuthStartOut.fromJson(Map<String, dynamic> json) => OAuthStartOut(
        authorizationUrl: (json['authorization_url']) as String,
        provider: (json['provider']) as String,
      );

  Map<String, dynamic> toJson() => {
        'authorization_url': authorizationUrl,
        'provider': provider,
      };
}

class PackageOut {
  const PackageOut({required this.answersJson, required this.attachments, required this.checklist, required this.claimValidation, required this.coverLetterText, required this.createdAt, this.generationNotes, required this.id, required this.packageHash, required this.requirementMatrixJson, this.resumeAssetId, required this.resumeText, required this.revision, required this.riskFlags, required this.status, required this.unresolvedQuestions});

  final List<dynamic> answersJson;
  final List<dynamic> attachments;
  final List<dynamic> checklist;
  final List<dynamic> claimValidation;
  final String coverLetterText;
  final String createdAt;
  final String? generationNotes;
  final String id;
  final String packageHash;
  final List<dynamic> requirementMatrixJson;
  final String? resumeAssetId;
  final String resumeText;
  final int revision;
  final List<dynamic> riskFlags;
  final String status;
  final List<dynamic> unresolvedQuestions;

  factory PackageOut.fromJson(Map<String, dynamic> json) => PackageOut(
        answersJson: ((json['answers_json']) as List<dynamic>).map((e) => e).toList(),
        attachments: ((json['attachments']) as List<dynamic>).map((e) => e).toList(),
        checklist: ((json['checklist']) as List<dynamic>).map((e) => e).toList(),
        claimValidation: ((json['claim_validation']) as List<dynamic>).map((e) => e).toList(),
        coverLetterText: (json['cover_letter_text']) as String,
        createdAt: (json['created_at']) as String,
        generationNotes: json['generation_notes'] == null ? null : (json['generation_notes']) as String,
        id: (json['id']) as String,
        packageHash: (json['package_hash']) as String,
        requirementMatrixJson: ((json['requirement_matrix_json']) as List<dynamic>).map((e) => e).toList(),
        resumeAssetId: json['resume_asset_id'] == null ? null : (json['resume_asset_id']) as String,
        resumeText: (json['resume_text']) as String,
        revision: ((json['revision']) as num).toInt(),
        riskFlags: ((json['risk_flags']) as List<dynamic>).map((e) => e).toList(),
        status: (json['status']) as String,
        unresolvedQuestions: ((json['unresolved_questions']) as List<dynamic>).map((e) => e).toList(),
      );

  Map<String, dynamic> toJson() => {
        'answers_json': answersJson,
        'attachments': attachments,
        'checklist': checklist,
        'claim_validation': claimValidation,
        'cover_letter_text': coverLetterText,
        'created_at': createdAt,
        'generation_notes': generationNotes,
        'id': id,
        'package_hash': packageHash,
        'requirement_matrix_json': requirementMatrixJson,
        'resume_asset_id': resumeAssetId,
        'resume_text': resumeText,
        'revision': revision,
        'risk_flags': riskFlags,
        'status': status,
        'unresolved_questions': unresolvedQuestions,
      };
}

class PackagePatchIn {
  const PackagePatchIn({this.answers, this.coverLetterText, this.instruction, this.resumeText});

  final List<Map<String, dynamic>>? answers;
  final String? coverLetterText;
  final String? instruction;
  final String? resumeText;

  factory PackagePatchIn.fromJson(Map<String, dynamic> json) => PackagePatchIn(
        answers: json['answers'] == null ? null : ((json['answers']) as List<dynamic>).map((e) => Map<String, dynamic>.from((e) as Map)).toList(),
        coverLetterText: json['cover_letter_text'] == null ? null : (json['cover_letter_text']) as String,
        instruction: json['instruction'] == null ? null : (json['instruction']) as String,
        resumeText: json['resume_text'] == null ? null : (json['resume_text']) as String,
      );

  Map<String, dynamic> toJson() => {
        'answers': answers,
        'cover_letter_text': coverLetterText,
        'instruction': instruction,
        'resume_text': resumeText,
      };
}

class PauseIn {
  const PauseIn({this.paused, this.platform});

  final bool? paused;
  final String? platform;

  factory PauseIn.fromJson(Map<String, dynamic> json) => PauseIn(
        paused: json['paused'] == null ? null : (json['paused']) as bool,
        platform: json['platform'] == null ? null : (json['platform']) as String,
      );

  Map<String, dynamic> toJson() => {
        'paused': paused,
        'platform': platform,
      };
}

class PillarOut {
  const PillarOut({required this.category, required this.description, required this.id, required this.name, required this.rank, required this.status, required this.subjects});

  final String category;
  final String description;
  final String id;
  final String name;
  final int rank;
  final String status;
  final List<dynamic> subjects;

  factory PillarOut.fromJson(Map<String, dynamic> json) => PillarOut(
        category: (json['category']) as String,
        description: (json['description']) as String,
        id: (json['id']) as String,
        name: (json['name']) as String,
        rank: ((json['rank']) as num).toInt(),
        status: (json['status']) as String,
        subjects: ((json['subjects']) as List<dynamic>).map((e) => e).toList(),
      );

  Map<String, dynamic> toJson() => {
        'category': category,
        'description': description,
        'id': id,
        'name': name,
        'rank': rank,
        'status': status,
        'subjects': subjects,
      };
}

class PillarPatchIn {
  const PillarPatchIn({required this.action, this.description, this.name});

  final String action;
  final String? description;
  final String? name;

  factory PillarPatchIn.fromJson(Map<String, dynamic> json) => PillarPatchIn(
        action: (json['action']) as String,
        description: json['description'] == null ? null : (json['description']) as String,
        name: json['name'] == null ? null : (json['name']) as String,
      );

  Map<String, dynamic> toJson() => {
        'action': action,
        'description': description,
        'name': name,
      };
}

class PolicyIn {
  const PolicyIn({this.autoCategories, this.autoPillars, this.autoPlatforms, this.autoPublishEnabled, this.autoWindows, this.maxAutoRisk, this.mode, this.routineCategories});

  final List<String>? autoCategories;
  final List<String>? autoPillars;
  final List<String>? autoPlatforms;
  final bool? autoPublishEnabled;
  final List<Map<String, dynamic>>? autoWindows;
  final String? maxAutoRisk;
  final String? mode;
  final List<String>? routineCategories;

  factory PolicyIn.fromJson(Map<String, dynamic> json) => PolicyIn(
        autoCategories: json['auto_categories'] == null ? null : ((json['auto_categories']) as List<dynamic>).map((e) => (e) as String).toList(),
        autoPillars: json['auto_pillars'] == null ? null : ((json['auto_pillars']) as List<dynamic>).map((e) => (e) as String).toList(),
        autoPlatforms: json['auto_platforms'] == null ? null : ((json['auto_platforms']) as List<dynamic>).map((e) => (e) as String).toList(),
        autoPublishEnabled: json['auto_publish_enabled'] == null ? null : (json['auto_publish_enabled']) as bool,
        autoWindows: json['auto_windows'] == null ? null : ((json['auto_windows']) as List<dynamic>).map((e) => Map<String, dynamic>.from((e) as Map)).toList(),
        maxAutoRisk: json['max_auto_risk'] == null ? null : (json['max_auto_risk']) as String,
        mode: json['mode'] == null ? null : (json['mode']) as String,
        routineCategories: json['routine_categories'] == null ? null : ((json['routine_categories']) as List<dynamic>).map((e) => (e) as String).toList(),
      );

  Map<String, dynamic> toJson() => {
        'auto_categories': autoCategories,
        'auto_pillars': autoPillars,
        'auto_platforms': autoPlatforms,
        'auto_publish_enabled': autoPublishEnabled,
        'auto_windows': autoWindows,
        'max_auto_risk': maxAutoRisk,
        'mode': mode,
        'routine_categories': routineCategories,
      };
}

class PrepareIn {
  const PrepareIn({this.acknowledgeRisk, this.resumeAssetId});

  final bool? acknowledgeRisk;
  final String? resumeAssetId;

  factory PrepareIn.fromJson(Map<String, dynamic> json) => PrepareIn(
        acknowledgeRisk: json['acknowledge_risk'] == null ? null : (json['acknowledge_risk']) as bool,
        resumeAssetId: json['resume_asset_id'] == null ? null : (json['resume_asset_id']) as String,
      );

  Map<String, dynamic> toJson() => {
        'acknowledge_risk': acknowledgeRisk,
        'resume_asset_id': resumeAssetId,
      };
}

class PrivacyIn {
  const PrivacyIn({required this.privacyStatus, this.reason});

  final String privacyStatus;
  final String? reason;

  factory PrivacyIn.fromJson(Map<String, dynamic> json) => PrivacyIn(
        privacyStatus: (json['privacy_status']) as String,
        reason: json['reason'] == null ? null : (json['reason']) as String,
      );

  Map<String, dynamic> toJson() => {
        'privacy_status': privacyStatus,
        'reason': reason,
      };
}

class ProfileOut {
  const ProfileOut({required this.claims, required this.pillars, required this.summary, required this.user, required this.version, required this.versions});

  final List<ClaimOut> claims;
  final List<PillarOut> pillars;
  final String summary;
  final Map<String, dynamic> user;
  final int version;
  final List<ProfileVersionOut> versions;

  factory ProfileOut.fromJson(Map<String, dynamic> json) => ProfileOut(
        claims: ((json['claims']) as List<dynamic>).map((e) => ClaimOut.fromJson((e) as Map<String, dynamic>)).toList(),
        pillars: ((json['pillars']) as List<dynamic>).map((e) => PillarOut.fromJson((e) as Map<String, dynamic>)).toList(),
        summary: (json['summary']) as String,
        user: Map<String, dynamic>.from((json['user']) as Map),
        version: ((json['version']) as num).toInt(),
        versions: ((json['versions']) as List<dynamic>).map((e) => ProfileVersionOut.fromJson((e) as Map<String, dynamic>)).toList(),
      );

  Map<String, dynamic> toJson() => {
        'claims': claims.map((e) => e.toJson()).toList(),
        'pillars': pillars.map((e) => e.toJson()).toList(),
        'summary': summary,
        'user': user,
        'version': version,
        'versions': versions.map((e) => e.toJson()).toList(),
      };
}

class ProfileVersionOut {
  const ProfileVersionOut({required this.changeSummary, required this.changeType, required this.createdAt, required this.version});

  final String changeSummary;
  final String changeType;
  final String createdAt;
  final int version;

  factory ProfileVersionOut.fromJson(Map<String, dynamic> json) => ProfileVersionOut(
        changeSummary: (json['change_summary']) as String,
        changeType: (json['change_type']) as String,
        createdAt: (json['created_at']) as String,
        version: ((json['version']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'change_summary': changeSummary,
        'change_type': changeType,
        'created_at': createdAt,
        'version': version,
      };
}

class PublishingJobOut {
  const PublishingJobOut({required this.attemptCount, this.connectedAccountId, required this.createdAt, required this.draftId, this.externalPostId, this.externalUrl, required this.id, this.lastErrorCategory, this.lastErrorCode, this.lastErrorMessage, required this.platform, this.publishedAt, required this.revisionNumber, this.scheduledAt, required this.status, required this.trigger});

  final int attemptCount;
  final String? connectedAccountId;
  final String createdAt;
  final String draftId;
  final String? externalPostId;
  final String? externalUrl;
  final String id;
  final String? lastErrorCategory;
  final String? lastErrorCode;
  final String? lastErrorMessage;
  final String platform;
  final String? publishedAt;
  final int revisionNumber;
  final String? scheduledAt;
  final String status;
  final String trigger;

  factory PublishingJobOut.fromJson(Map<String, dynamic> json) => PublishingJobOut(
        attemptCount: ((json['attempt_count']) as num).toInt(),
        connectedAccountId: json['connected_account_id'] == null ? null : (json['connected_account_id']) as String,
        createdAt: (json['created_at']) as String,
        draftId: (json['draft_id']) as String,
        externalPostId: json['external_post_id'] == null ? null : (json['external_post_id']) as String,
        externalUrl: json['external_url'] == null ? null : (json['external_url']) as String,
        id: (json['id']) as String,
        lastErrorCategory: json['last_error_category'] == null ? null : (json['last_error_category']) as String,
        lastErrorCode: json['last_error_code'] == null ? null : (json['last_error_code']) as String,
        lastErrorMessage: json['last_error_message'] == null ? null : (json['last_error_message']) as String,
        platform: (json['platform']) as String,
        publishedAt: json['published_at'] == null ? null : (json['published_at']) as String,
        revisionNumber: ((json['revision_number']) as num).toInt(),
        scheduledAt: json['scheduled_at'] == null ? null : (json['scheduled_at']) as String,
        status: (json['status']) as String,
        trigger: (json['trigger']) as String,
      );

  Map<String, dynamic> toJson() => {
        'attempt_count': attemptCount,
        'connected_account_id': connectedAccountId,
        'created_at': createdAt,
        'draft_id': draftId,
        'external_post_id': externalPostId,
        'external_url': externalUrl,
        'id': id,
        'last_error_category': lastErrorCategory,
        'last_error_code': lastErrorCode,
        'last_error_message': lastErrorMessage,
        'platform': platform,
        'published_at': publishedAt,
        'revision_number': revisionNumber,
        'scheduled_at': scheduledAt,
        'status': status,
        'trigger': trigger,
      };
}

class PublishingWindow {
  const PublishingWindow({this.days, required this.end, required this.start});

  final List<String>? days;
  final String end;
  final String start;

  factory PublishingWindow.fromJson(Map<String, dynamic> json) => PublishingWindow(
        days: json['days'] == null ? null : ((json['days']) as List<dynamic>).map((e) => (e) as String).toList(),
        end: (json['end']) as String,
        start: (json['start']) as String,
      );

  Map<String, dynamic> toJson() => {
        'days': days,
        'end': end,
        'start': start,
      };
}

class RecipientCandidateOut {
  const RecipientCandidateOut({required this.email, required this.excerpt, required this.obfuscated, required this.signals, required this.source});

  final String email;
  final String excerpt;
  final bool obfuscated;
  final List<RecipientSignalOut> signals;
  final String source;

  factory RecipientCandidateOut.fromJson(Map<String, dynamic> json) => RecipientCandidateOut(
        email: (json['email']) as String,
        excerpt: (json['excerpt']) as String,
        obfuscated: (json['obfuscated']) as bool,
        signals: ((json['signals']) as List<dynamic>).map((e) => RecipientSignalOut.fromJson((e) as Map<String, dynamic>)).toList(),
        source: (json['source']) as String,
      );

  Map<String, dynamic> toJson() => {
        'email': email,
        'excerpt': excerpt,
        'obfuscated': obfuscated,
        'signals': signals.map((e) => e.toJson()).toList(),
        'source': source,
      };
}

class RecipientIn {
  const RecipientIn({this.emailSubject, this.recipientEmail});

  final String? emailSubject;
  final String? recipientEmail;

  factory RecipientIn.fromJson(Map<String, dynamic> json) => RecipientIn(
        emailSubject: json['email_subject'] == null ? null : (json['email_subject']) as String,
        recipientEmail: json['recipient_email'] == null ? null : (json['recipient_email']) as String,
      );

  Map<String, dynamic> toJson() => {
        'email_subject': emailSubject,
        'recipient_email': recipientEmail,
      };
}

class RecipientInfoOut {
  const RecipientInfoOut({required this.candidates, required this.editable, this.recipientEmail, this.recipientSource, required this.signals, this.suggested});

  final List<RecipientCandidateOut> candidates;
  final bool editable;
  final String? recipientEmail;
  final String? recipientSource;
  final List<RecipientSignalOut> signals;
  final String? suggested;

  factory RecipientInfoOut.fromJson(Map<String, dynamic> json) => RecipientInfoOut(
        candidates: ((json['candidates']) as List<dynamic>).map((e) => RecipientCandidateOut.fromJson((e) as Map<String, dynamic>)).toList(),
        editable: (json['editable']) as bool,
        recipientEmail: json['recipient_email'] == null ? null : (json['recipient_email']) as String,
        recipientSource: json['recipient_source'] == null ? null : (json['recipient_source']) as String,
        signals: ((json['signals']) as List<dynamic>).map((e) => RecipientSignalOut.fromJson((e) as Map<String, dynamic>)).toList(),
        suggested: json['suggested'] == null ? null : (json['suggested']) as String,
      );

  Map<String, dynamic> toJson() => {
        'candidates': candidates.map((e) => e.toJson()).toList(),
        'editable': editable,
        'recipient_email': recipientEmail,
        'recipient_source': recipientSource,
        'signals': signals.map((e) => e.toJson()).toList(),
        'suggested': suggested,
      };
}

class RecipientSignalOut {
  const RecipientSignalOut({required this.code, required this.detail, required this.severity});

  final String code;
  final String detail;
  final String severity;

  factory RecipientSignalOut.fromJson(Map<String, dynamic> json) => RecipientSignalOut(
        code: (json['code']) as String,
        detail: (json['detail']) as String,
        severity: (json['severity']) as String,
      );

  Map<String, dynamic> toJson() => {
        'code': code,
        'detail': detail,
        'severity': severity,
      };
}

class RefreshIn {
  const RefreshIn({this.refreshToken});

  final String? refreshToken;

  factory RefreshIn.fromJson(Map<String, dynamic> json) => RefreshIn(
        refreshToken: json['refresh_token'] == null ? null : (json['refresh_token']) as String,
      );

  Map<String, dynamic> toJson() => {
        'refresh_token': refreshToken,
      };
}

class RegenerateIn {
  const RegenerateIn({this.feedback, this.hookVariant});

  final String? feedback;
  final int? hookVariant;

  factory RegenerateIn.fromJson(Map<String, dynamic> json) => RegenerateIn(
        feedback: json['feedback'] == null ? null : (json['feedback']) as String,
        hookVariant: json['hook_variant'] == null ? null : ((json['hook_variant']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'feedback': feedback,
        'hook_variant': hookVariant,
      };
}

class RegisterIn {
  const RegisterIn({required this.displayName, required this.email, required this.password, this.timezone});

  final String displayName;
  final String email;
  final String password;
  final String? timezone;

  factory RegisterIn.fromJson(Map<String, dynamic> json) => RegisterIn(
        displayName: (json['display_name']) as String,
        email: (json['email']) as String,
        password: (json['password']) as String,
        timezone: json['timezone'] == null ? null : (json['timezone']) as String,
      );

  Map<String, dynamic> toJson() => {
        'display_name': displayName,
        'email': email,
        'password': password,
        'timezone': timezone,
      };
}

class RegisterOut {
  const RegisterOut({required this.createdAt, required this.defaultLength, this.devVerificationCode, required this.displayName, required this.email, required this.emailVerified, required this.excludedCategories, required this.excludedDays, required this.excludedKeywords, required this.id, required this.integrationSettings, required this.isAdmin, required this.notificationPreferences, required this.onboardingState, required this.postingFrequencyPerWeek, required this.preferredTone, this.professionalDescription, required this.publishingPreferences, required this.publishingWindows, required this.readingLevel, required this.researchExclusions, this.targetAudience, required this.themePreference, required this.timezone, this.topicScoreWeights});

  final String createdAt;
  final String defaultLength;
  final String? devVerificationCode;
  final String displayName;
  final String email;
  final bool emailVerified;
  final List<dynamic> excludedCategories;
  final List<dynamic> excludedDays;
  final List<dynamic> excludedKeywords;
  final String id;
  final Map<String, dynamic> integrationSettings;
  final bool isAdmin;
  final Map<String, dynamic> notificationPreferences;
  final Map<String, dynamic> onboardingState;
  final int postingFrequencyPerWeek;
  final String preferredTone;
  final String? professionalDescription;
  final Map<String, dynamic> publishingPreferences;
  final List<dynamic> publishingWindows;
  final String readingLevel;
  final List<dynamic> researchExclusions;
  final String? targetAudience;
  final String themePreference;
  final String timezone;
  final Map<String, dynamic>? topicScoreWeights;

  factory RegisterOut.fromJson(Map<String, dynamic> json) => RegisterOut(
        createdAt: (json['created_at']) as String,
        defaultLength: (json['default_length']) as String,
        devVerificationCode: json['dev_verification_code'] == null ? null : (json['dev_verification_code']) as String,
        displayName: (json['display_name']) as String,
        email: (json['email']) as String,
        emailVerified: (json['email_verified']) as bool,
        excludedCategories: ((json['excluded_categories']) as List<dynamic>).map((e) => e).toList(),
        excludedDays: ((json['excluded_days']) as List<dynamic>).map((e) => e).toList(),
        excludedKeywords: ((json['excluded_keywords']) as List<dynamic>).map((e) => e).toList(),
        id: (json['id']) as String,
        integrationSettings: Map<String, dynamic>.from((json['integration_settings']) as Map),
        isAdmin: (json['is_admin']) as bool,
        notificationPreferences: Map<String, dynamic>.from((json['notification_preferences']) as Map),
        onboardingState: Map<String, dynamic>.from((json['onboarding_state']) as Map),
        postingFrequencyPerWeek: ((json['posting_frequency_per_week']) as num).toInt(),
        preferredTone: (json['preferred_tone']) as String,
        professionalDescription: json['professional_description'] == null ? null : (json['professional_description']) as String,
        publishingPreferences: Map<String, dynamic>.from((json['publishing_preferences']) as Map),
        publishingWindows: ((json['publishing_windows']) as List<dynamic>).map((e) => e).toList(),
        readingLevel: (json['reading_level']) as String,
        researchExclusions: ((json['research_exclusions']) as List<dynamic>).map((e) => e).toList(),
        targetAudience: json['target_audience'] == null ? null : (json['target_audience']) as String,
        themePreference: (json['theme_preference']) as String,
        timezone: (json['timezone']) as String,
        topicScoreWeights: json['topic_score_weights'] == null ? null : Map<String, dynamic>.from((json['topic_score_weights']) as Map),
      );

  Map<String, dynamic> toJson() => {
        'created_at': createdAt,
        'default_length': defaultLength,
        'dev_verification_code': devVerificationCode,
        'display_name': displayName,
        'email': email,
        'email_verified': emailVerified,
        'excluded_categories': excludedCategories,
        'excluded_days': excludedDays,
        'excluded_keywords': excludedKeywords,
        'id': id,
        'integration_settings': integrationSettings,
        'is_admin': isAdmin,
        'notification_preferences': notificationPreferences,
        'onboarding_state': onboardingState,
        'posting_frequency_per_week': postingFrequencyPerWeek,
        'preferred_tone': preferredTone,
        'professional_description': professionalDescription,
        'publishing_preferences': publishingPreferences,
        'publishing_windows': publishingWindows,
        'reading_level': readingLevel,
        'research_exclusions': researchExclusions,
        'target_audience': targetAudience,
        'theme_preference': themePreference,
        'timezone': timezone,
        'topic_score_weights': topicScoreWeights,
      };
}

class RejectIn {
  const RejectIn({this.reason});

  final String? reason;

  factory RejectIn.fromJson(Map<String, dynamic> json) => RejectIn(
        reason: json['reason'] == null ? null : (json['reason']) as String,
      );

  Map<String, dynamic> toJson() => {
        'reason': reason,
      };
}

class ResendCodeIn {
  const ResendCodeIn({required this.email});

  final String email;

  factory ResendCodeIn.fromJson(Map<String, dynamic> json) => ResendCodeIn(
        email: (json['email']) as String,
      );

  Map<String, dynamic> toJson() => {
        'email': email,
      };
}

class ResendCodeOut {
  const ResendCodeOut({this.devVerificationCode, required this.message, this.retryAfterSeconds});

  final String? devVerificationCode;
  final String message;
  final int? retryAfterSeconds;

  factory ResendCodeOut.fromJson(Map<String, dynamic> json) => ResendCodeOut(
        devVerificationCode: json['dev_verification_code'] == null ? null : (json['dev_verification_code']) as String,
        message: (json['message']) as String,
        retryAfterSeconds: json['retry_after_seconds'] == null ? null : ((json['retry_after_seconds']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'dev_verification_code': devVerificationCode,
        'message': message,
        'retry_after_seconds': retryAfterSeconds,
      };
}

class ResetPasswordIn {
  const ResetPasswordIn({required this.newPassword, required this.token});

  final String newPassword;
  final String token;

  factory ResetPasswordIn.fromJson(Map<String, dynamic> json) => ResetPasswordIn(
        newPassword: (json['new_password']) as String,
        token: (json['token']) as String,
      );

  Map<String, dynamic> toJson() => {
        'new_password': newPassword,
        'token': token,
      };
}

class ResolveJobIn {
  const ResolveJobIn({this.externalUrl, required this.outcome});

  final String? externalUrl;
  final String outcome;

  factory ResolveJobIn.fromJson(Map<String, dynamic> json) => ResolveJobIn(
        externalUrl: json['external_url'] == null ? null : (json['external_url']) as String,
        outcome: (json['outcome']) as String,
      );

  Map<String, dynamic> toJson() => {
        'external_url': externalUrl,
        'outcome': outcome,
      };
}

class RevisionOut {
  const RevisionOut({this.changeNote, required this.changeSource, required this.content, required this.contentHash, required this.createdAt, required this.hook, required this.revisionNumber});

  final String? changeNote;
  final String changeSource;
  final String content;
  final String contentHash;
  final String createdAt;
  final String hook;
  final int revisionNumber;

  factory RevisionOut.fromJson(Map<String, dynamic> json) => RevisionOut(
        changeNote: json['change_note'] == null ? null : (json['change_note']) as String,
        changeSource: (json['change_source']) as String,
        content: (json['content']) as String,
        contentHash: (json['content_hash']) as String,
        createdAt: (json['created_at']) as String,
        hook: (json['hook']) as String,
        revisionNumber: ((json['revision_number']) as num).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'change_note': changeNote,
        'change_source': changeSource,
        'content': content,
        'content_hash': contentHash,
        'created_at': createdAt,
        'hook': hook,
        'revision_number': revisionNumber,
      };
}

class SavedSearchIn {
  const SavedSearchIn({this.active, this.filters, required this.name, required this.query});

  final bool? active;
  final Map<String, dynamic>? filters;
  final String name;
  final String query;

  factory SavedSearchIn.fromJson(Map<String, dynamic> json) => SavedSearchIn(
        active: json['active'] == null ? null : (json['active']) as bool,
        filters: json['filters'] == null ? null : Map<String, dynamic>.from((json['filters']) as Map),
        name: (json['name']) as String,
        query: (json['query']) as String,
      );

  Map<String, dynamic> toJson() => {
        'active': active,
        'filters': filters,
        'name': name,
        'query': query,
      };
}

class SavedSearchOut {
  const SavedSearchOut({required this.active, required this.createdAt, required this.filters, required this.id, required this.name, required this.query});

  final bool active;
  final String createdAt;
  final Map<String, dynamic> filters;
  final String id;
  final String name;
  final String query;

  factory SavedSearchOut.fromJson(Map<String, dynamic> json) => SavedSearchOut(
        active: (json['active']) as bool,
        createdAt: (json['created_at']) as String,
        filters: Map<String, dynamic>.from((json['filters']) as Map),
        id: (json['id']) as String,
        name: (json['name']) as String,
        query: (json['query']) as String,
      );

  Map<String, dynamic> toJson() => {
        'active': active,
        'created_at': createdAt,
        'filters': filters,
        'id': id,
        'name': name,
        'query': query,
      };
}

class ScheduleIn {
  const ScheduleIn({required this.connectedAccountId, this.scheduledAt});

  final String connectedAccountId;
  final String? scheduledAt;

  factory ScheduleIn.fromJson(Map<String, dynamic> json) => ScheduleIn(
        connectedAccountId: (json['connected_account_id']) as String,
        scheduledAt: json['scheduled_at'] == null ? null : (json['scheduled_at']) as String,
      );

  Map<String, dynamic> toJson() => {
        'connected_account_id': connectedAccountId,
        'scheduled_at': scheduledAt,
      };
}

class ScheduleOut {
  const ScheduleOut({required this.job, required this.warnings});

  final PublishingJobOut job;
  final List<String> warnings;

  factory ScheduleOut.fromJson(Map<String, dynamic> json) => ScheduleOut(
        job: PublishingJobOut.fromJson((json['job']) as Map<String, dynamic>),
        warnings: ((json['warnings']) as List<dynamic>).map((e) => (e) as String).toList(),
      );

  Map<String, dynamic> toJson() => {
        'job': job.toJson(),
        'warnings': warnings,
      };
}

class SearchRunIn {
  const SearchRunIn({this.terms});

  final List<String>? terms;

  factory SearchRunIn.fromJson(Map<String, dynamic> json) => SearchRunIn(
        terms: json['terms'] == null ? null : ((json['terms']) as List<dynamic>).map((e) => (e) as String).toList(),
      );

  Map<String, dynamic> toJson() => {
        'terms': terms,
      };
}

class SearchRunOut {
  const SearchRunOut({required this.attempts, this.completedAt, required this.createdAt, this.errorSummary, required this.id, required this.newCount, required this.resultCount, required this.runGroupId, required this.slotKey, this.sourceId, this.startedAt, required this.status, required this.triggerType});

  final int attempts;
  final String? completedAt;
  final String createdAt;
  final String? errorSummary;
  final String id;
  final int newCount;
  final int resultCount;
  final String runGroupId;
  final String slotKey;
  final String? sourceId;
  final String? startedAt;
  final String status;
  final String triggerType;

  factory SearchRunOut.fromJson(Map<String, dynamic> json) => SearchRunOut(
        attempts: ((json['attempts']) as num).toInt(),
        completedAt: json['completed_at'] == null ? null : (json['completed_at']) as String,
        createdAt: (json['created_at']) as String,
        errorSummary: json['error_summary'] == null ? null : (json['error_summary']) as String,
        id: (json['id']) as String,
        newCount: ((json['new_count']) as num).toInt(),
        resultCount: ((json['result_count']) as num).toInt(),
        runGroupId: (json['run_group_id']) as String,
        slotKey: (json['slot_key']) as String,
        sourceId: json['source_id'] == null ? null : (json['source_id']) as String,
        startedAt: json['started_at'] == null ? null : (json['started_at']) as String,
        status: (json['status']) as String,
        triggerType: (json['trigger_type']) as String,
      );

  Map<String, dynamic> toJson() => {
        'attempts': attempts,
        'completed_at': completedAt,
        'created_at': createdAt,
        'error_summary': errorSummary,
        'id': id,
        'new_count': newCount,
        'result_count': resultCount,
        'run_group_id': runGroupId,
        'slot_key': slotKey,
        'source_id': sourceId,
        'started_at': startedAt,
        'status': status,
        'trigger_type': triggerType,
      };
}

class SentEmailDetailOut {
  const SentEmailDetailOut({this.applicationId, required this.attachmentName, required this.attachmentSize, required this.body, required this.createdAt, this.employer, this.error, required this.fromAddress, required this.id, required this.messageId, this.origin, required this.provider, this.role, this.sentAt, required this.status, required this.subject, required this.toAddress});

  final String? applicationId;
  final String attachmentName;
  final int attachmentSize;
  final String body;
  final String createdAt;
  final String? employer;
  final String? error;
  final String fromAddress;
  final String id;
  final String messageId;
  final String? origin;
  final String provider;
  final String? role;
  final String? sentAt;
  final String status;
  final String subject;
  final String toAddress;

  factory SentEmailDetailOut.fromJson(Map<String, dynamic> json) => SentEmailDetailOut(
        applicationId: json['application_id'] == null ? null : (json['application_id']) as String,
        attachmentName: (json['attachment_name']) as String,
        attachmentSize: ((json['attachment_size']) as num).toInt(),
        body: (json['body']) as String,
        createdAt: (json['created_at']) as String,
        employer: json['employer'] == null ? null : (json['employer']) as String,
        error: json['error'] == null ? null : (json['error']) as String,
        fromAddress: (json['from_address']) as String,
        id: (json['id']) as String,
        messageId: (json['message_id']) as String,
        origin: json['origin'] == null ? null : (json['origin']) as String,
        provider: (json['provider']) as String,
        role: json['role'] == null ? null : (json['role']) as String,
        sentAt: json['sent_at'] == null ? null : (json['sent_at']) as String,
        status: (json['status']) as String,
        subject: (json['subject']) as String,
        toAddress: (json['to_address']) as String,
      );

  Map<String, dynamic> toJson() => {
        'application_id': applicationId,
        'attachment_name': attachmentName,
        'attachment_size': attachmentSize,
        'body': body,
        'created_at': createdAt,
        'employer': employer,
        'error': error,
        'from_address': fromAddress,
        'id': id,
        'message_id': messageId,
        'origin': origin,
        'provider': provider,
        'role': role,
        'sent_at': sentAt,
        'status': status,
        'subject': subject,
        'to_address': toAddress,
      };
}

class SentEmailOut {
  const SentEmailOut({this.applicationId, required this.attachmentName, required this.attachmentSize, required this.createdAt, this.employer, this.error, required this.fromAddress, required this.id, this.origin, required this.provider, this.role, this.sentAt, required this.status, required this.subject, required this.toAddress});

  final String? applicationId;
  final String attachmentName;
  final int attachmentSize;
  final String createdAt;
  final String? employer;
  final String? error;
  final String fromAddress;
  final String id;
  final String? origin;
  final String provider;
  final String? role;
  final String? sentAt;
  final String status;
  final String subject;
  final String toAddress;

  factory SentEmailOut.fromJson(Map<String, dynamic> json) => SentEmailOut(
        applicationId: json['application_id'] == null ? null : (json['application_id']) as String,
        attachmentName: (json['attachment_name']) as String,
        attachmentSize: ((json['attachment_size']) as num).toInt(),
        createdAt: (json['created_at']) as String,
        employer: json['employer'] == null ? null : (json['employer']) as String,
        error: json['error'] == null ? null : (json['error']) as String,
        fromAddress: (json['from_address']) as String,
        id: (json['id']) as String,
        origin: json['origin'] == null ? null : (json['origin']) as String,
        provider: (json['provider']) as String,
        role: json['role'] == null ? null : (json['role']) as String,
        sentAt: json['sent_at'] == null ? null : (json['sent_at']) as String,
        status: (json['status']) as String,
        subject: (json['subject']) as String,
        toAddress: (json['to_address']) as String,
      );

  Map<String, dynamic> toJson() => {
        'application_id': applicationId,
        'attachment_name': attachmentName,
        'attachment_size': attachmentSize,
        'created_at': createdAt,
        'employer': employer,
        'error': error,
        'from_address': fromAddress,
        'id': id,
        'origin': origin,
        'provider': provider,
        'role': role,
        'sent_at': sentAt,
        'status': status,
        'subject': subject,
        'to_address': toAddress,
      };
}

class SettingsIn {
  const SettingsIn({this.defaultLength, this.displayName, this.excludedCategories, this.excludedDays, this.excludedKeywords, this.integrationSettings, this.notificationPreferences, this.postingFrequencyPerWeek, this.preferredTone, this.professionalDescription, this.publishingPreferences, this.publishingWindows, this.readingLevel, this.researchExclusions, this.targetAudience, this.themePreference, this.timezone, this.topicScoreWeights});

  final String? defaultLength;
  final String? displayName;
  final List<String>? excludedCategories;
  final List<String>? excludedDays;
  final List<String>? excludedKeywords;
  final Map<String, dynamic>? integrationSettings;
  final Map<String, dynamic>? notificationPreferences;
  final int? postingFrequencyPerWeek;
  final String? preferredTone;
  final String? professionalDescription;
  final Map<String, dynamic>? publishingPreferences;
  final List<PublishingWindow>? publishingWindows;
  final String? readingLevel;
  final List<String>? researchExclusions;
  final String? targetAudience;
  final String? themePreference;
  final String? timezone;
  final Map<String, dynamic>? topicScoreWeights;

  factory SettingsIn.fromJson(Map<String, dynamic> json) => SettingsIn(
        defaultLength: json['default_length'] == null ? null : (json['default_length']) as String,
        displayName: json['display_name'] == null ? null : (json['display_name']) as String,
        excludedCategories: json['excluded_categories'] == null ? null : ((json['excluded_categories']) as List<dynamic>).map((e) => (e) as String).toList(),
        excludedDays: json['excluded_days'] == null ? null : ((json['excluded_days']) as List<dynamic>).map((e) => (e) as String).toList(),
        excludedKeywords: json['excluded_keywords'] == null ? null : ((json['excluded_keywords']) as List<dynamic>).map((e) => (e) as String).toList(),
        integrationSettings: json['integration_settings'] == null ? null : Map<String, dynamic>.from((json['integration_settings']) as Map),
        notificationPreferences: json['notification_preferences'] == null ? null : Map<String, dynamic>.from((json['notification_preferences']) as Map),
        postingFrequencyPerWeek: json['posting_frequency_per_week'] == null ? null : ((json['posting_frequency_per_week']) as num).toInt(),
        preferredTone: json['preferred_tone'] == null ? null : (json['preferred_tone']) as String,
        professionalDescription: json['professional_description'] == null ? null : (json['professional_description']) as String,
        publishingPreferences: json['publishing_preferences'] == null ? null : Map<String, dynamic>.from((json['publishing_preferences']) as Map),
        publishingWindows: json['publishing_windows'] == null ? null : ((json['publishing_windows']) as List<dynamic>).map((e) => PublishingWindow.fromJson((e) as Map<String, dynamic>)).toList(),
        readingLevel: json['reading_level'] == null ? null : (json['reading_level']) as String,
        researchExclusions: json['research_exclusions'] == null ? null : ((json['research_exclusions']) as List<dynamic>).map((e) => (e) as String).toList(),
        targetAudience: json['target_audience'] == null ? null : (json['target_audience']) as String,
        themePreference: json['theme_preference'] == null ? null : (json['theme_preference']) as String,
        timezone: json['timezone'] == null ? null : (json['timezone']) as String,
        topicScoreWeights: json['topic_score_weights'] == null ? null : Map<String, dynamic>.from((json['topic_score_weights']) as Map),
      );

  Map<String, dynamic> toJson() => {
        'default_length': defaultLength,
        'display_name': displayName,
        'excluded_categories': excludedCategories,
        'excluded_days': excludedDays,
        'excluded_keywords': excludedKeywords,
        'integration_settings': integrationSettings,
        'notification_preferences': notificationPreferences,
        'posting_frequency_per_week': postingFrequencyPerWeek,
        'preferred_tone': preferredTone,
        'professional_description': professionalDescription,
        'publishing_preferences': publishingPreferences,
        'publishing_windows': publishingWindows?.map((e) => e.toJson()).toList(),
        'reading_level': readingLevel,
        'research_exclusions': researchExclusions,
        'target_audience': targetAudience,
        'theme_preference': themePreference,
        'timezone': timezone,
        'topic_score_weights': topicScoreWeights,
      };
}

class SetupGuideOut {
  const SetupGuideOut({required this.gmail, required this.microsoft, required this.recommended, required this.smtp});

  final Map<String, dynamic> gmail;
  final Map<String, dynamic> microsoft;
  final String recommended;
  final Map<String, dynamic> smtp;

  factory SetupGuideOut.fromJson(Map<String, dynamic> json) => SetupGuideOut(
        gmail: Map<String, dynamic>.from((json['gmail']) as Map),
        microsoft: Map<String, dynamic>.from((json['microsoft']) as Map),
        recommended: (json['recommended']) as String,
        smtp: Map<String, dynamic>.from((json['smtp']) as Map),
      );

  Map<String, dynamic> toJson() => {
        'gmail': gmail,
        'microsoft': microsoft,
        'recommended': recommended,
        'smtp': smtp,
      };
}

class SmtpAccountIn {
  const SmtpAccountIn({this.displayName, required this.emailAddress, required this.host, required this.password, required this.port, required this.security, this.username});

  final String? displayName;
  final String emailAddress;
  final String host;
  final String password;
  final int port;
  final String security;
  final String? username;

  factory SmtpAccountIn.fromJson(Map<String, dynamic> json) => SmtpAccountIn(
        displayName: json['display_name'] == null ? null : (json['display_name']) as String,
        emailAddress: (json['email_address']) as String,
        host: (json['host']) as String,
        password: (json['password']) as String,
        port: ((json['port']) as num).toInt(),
        security: (json['security']) as String,
        username: json['username'] == null ? null : (json['username']) as String,
      );

  Map<String, dynamic> toJson() => {
        'display_name': displayName,
        'email_address': emailAddress,
        'host': host,
        'password': password,
        'port': port,
        'security': security,
        'username': username,
      };
}

class SourceEnableIn {
  const SourceEnableIn({required this.enabled});

  final bool enabled;

  factory SourceEnableIn.fromJson(Map<String, dynamic> json) => SourceEnableIn(
        enabled: (json['enabled']) as bool,
      );

  Map<String, dynamic> toJson() => {
        'enabled': enabled,
      };
}

class SourcePauseIn {
  const SourcePauseIn({this.paused});

  final bool? paused;

  factory SourcePauseIn.fromJson(Map<String, dynamic> json) => SourcePauseIn(
        paused: json['paused'] == null ? null : (json['paused']) as bool,
      );

  Map<String, dynamic> toJson() => {
        'paused': paused,
      };
}

class TermsReviewIn {
  const TermsReviewIn({required this.notes, required this.status});

  final String notes;
  final String status;

  factory TermsReviewIn.fromJson(Map<String, dynamic> json) => TermsReviewIn(
        notes: (json['notes']) as String,
        status: (json['status']) as String,
      );

  Map<String, dynamic> toJson() => {
        'notes': notes,
        'status': status,
      };
}

class TokenOut {
  const TokenOut({required this.accessToken, required this.expiresIn, required this.refreshToken, this.tokenType});

  final String accessToken;
  final int expiresIn;
  final String refreshToken;
  final String? tokenType;

  factory TokenOut.fromJson(Map<String, dynamic> json) => TokenOut(
        accessToken: (json['access_token']) as String,
        expiresIn: ((json['expires_in']) as num).toInt(),
        refreshToken: (json['refresh_token']) as String,
        tokenType: json['token_type'] == null ? null : (json['token_type']) as String,
      );

  Map<String, dynamic> toJson() => {
        'access_token': accessToken,
        'expires_in': expiresIn,
        'refresh_token': refreshToken,
        'token_type': tokenType,
      };
}

class TopicActionIn {
  const TopicActionIn({required this.action});

  final String action;

  factory TopicActionIn.fromJson(Map<String, dynamic> json) => TopicActionIn(
        action: (json['action']) as String,
      );

  Map<String, dynamic> toJson() => {
        'action': action,
      };
}

class TopicOut {
  const TopicOut({required this.angle, required this.angleType, required this.contentPillar, required this.createdAt, this.eventDate, required this.exclusionReasons, required this.id, required this.isBreaking, this.parentTopicId, required this.personalReferences, this.publicationDate, required this.researchStatus, required this.riskFlags, required this.score, required this.scoreBreakdown, required this.sourceReferences, required this.suggestedFormat, required this.targetAudience, required this.title, required this.uncertaintyFlags, required this.whyItMatters});

  final String angle;
  final String angleType;
  final String contentPillar;
  final String createdAt;
  final String? eventDate;
  final List<dynamic> exclusionReasons;
  final String id;
  final bool isBreaking;
  final String? parentTopicId;
  final List<dynamic> personalReferences;
  final String? publicationDate;
  final String researchStatus;
  final List<dynamic> riskFlags;
  final double score;
  final Map<String, dynamic> scoreBreakdown;
  final List<dynamic> sourceReferences;
  final String suggestedFormat;
  final String targetAudience;
  final String title;
  final List<dynamic> uncertaintyFlags;
  final String whyItMatters;

  factory TopicOut.fromJson(Map<String, dynamic> json) => TopicOut(
        angle: (json['angle']) as String,
        angleType: (json['angle_type']) as String,
        contentPillar: (json['content_pillar']) as String,
        createdAt: (json['created_at']) as String,
        eventDate: json['event_date'] == null ? null : (json['event_date']) as String,
        exclusionReasons: ((json['exclusion_reasons']) as List<dynamic>).map((e) => e).toList(),
        id: (json['id']) as String,
        isBreaking: (json['is_breaking']) as bool,
        parentTopicId: json['parent_topic_id'] == null ? null : (json['parent_topic_id']) as String,
        personalReferences: ((json['personal_references']) as List<dynamic>).map((e) => e).toList(),
        publicationDate: json['publication_date'] == null ? null : (json['publication_date']) as String,
        researchStatus: (json['research_status']) as String,
        riskFlags: ((json['risk_flags']) as List<dynamic>).map((e) => e).toList(),
        score: ((json['score']) as num).toDouble(),
        scoreBreakdown: Map<String, dynamic>.from((json['score_breakdown']) as Map),
        sourceReferences: ((json['source_references']) as List<dynamic>).map((e) => e).toList(),
        suggestedFormat: (json['suggested_format']) as String,
        targetAudience: (json['target_audience']) as String,
        title: (json['title']) as String,
        uncertaintyFlags: ((json['uncertainty_flags']) as List<dynamic>).map((e) => e).toList(),
        whyItMatters: (json['why_it_matters']) as String,
      );

  Map<String, dynamic> toJson() => {
        'angle': angle,
        'angle_type': angleType,
        'content_pillar': contentPillar,
        'created_at': createdAt,
        'event_date': eventDate,
        'exclusion_reasons': exclusionReasons,
        'id': id,
        'is_breaking': isBreaking,
        'parent_topic_id': parentTopicId,
        'personal_references': personalReferences,
        'publication_date': publicationDate,
        'research_status': researchStatus,
        'risk_flags': riskFlags,
        'score': score,
        'score_breakdown': scoreBreakdown,
        'source_references': sourceReferences,
        'suggested_format': suggestedFormat,
        'target_audience': targetAudience,
        'title': title,
        'uncertainty_flags': uncertaintyFlags,
        'why_it_matters': whyItMatters,
      };
}

class UserOut {
  const UserOut({required this.createdAt, required this.defaultLength, required this.displayName, required this.email, required this.emailVerified, required this.excludedCategories, required this.excludedDays, required this.excludedKeywords, required this.id, required this.integrationSettings, required this.isAdmin, required this.notificationPreferences, required this.onboardingState, required this.postingFrequencyPerWeek, required this.preferredTone, this.professionalDescription, required this.publishingPreferences, required this.publishingWindows, required this.readingLevel, required this.researchExclusions, this.targetAudience, required this.themePreference, required this.timezone, this.topicScoreWeights});

  final String createdAt;
  final String defaultLength;
  final String displayName;
  final String email;
  final bool emailVerified;
  final List<dynamic> excludedCategories;
  final List<dynamic> excludedDays;
  final List<dynamic> excludedKeywords;
  final String id;
  final Map<String, dynamic> integrationSettings;
  final bool isAdmin;
  final Map<String, dynamic> notificationPreferences;
  final Map<String, dynamic> onboardingState;
  final int postingFrequencyPerWeek;
  final String preferredTone;
  final String? professionalDescription;
  final Map<String, dynamic> publishingPreferences;
  final List<dynamic> publishingWindows;
  final String readingLevel;
  final List<dynamic> researchExclusions;
  final String? targetAudience;
  final String themePreference;
  final String timezone;
  final Map<String, dynamic>? topicScoreWeights;

  factory UserOut.fromJson(Map<String, dynamic> json) => UserOut(
        createdAt: (json['created_at']) as String,
        defaultLength: (json['default_length']) as String,
        displayName: (json['display_name']) as String,
        email: (json['email']) as String,
        emailVerified: (json['email_verified']) as bool,
        excludedCategories: ((json['excluded_categories']) as List<dynamic>).map((e) => e).toList(),
        excludedDays: ((json['excluded_days']) as List<dynamic>).map((e) => e).toList(),
        excludedKeywords: ((json['excluded_keywords']) as List<dynamic>).map((e) => e).toList(),
        id: (json['id']) as String,
        integrationSettings: Map<String, dynamic>.from((json['integration_settings']) as Map),
        isAdmin: (json['is_admin']) as bool,
        notificationPreferences: Map<String, dynamic>.from((json['notification_preferences']) as Map),
        onboardingState: Map<String, dynamic>.from((json['onboarding_state']) as Map),
        postingFrequencyPerWeek: ((json['posting_frequency_per_week']) as num).toInt(),
        preferredTone: (json['preferred_tone']) as String,
        professionalDescription: json['professional_description'] == null ? null : (json['professional_description']) as String,
        publishingPreferences: Map<String, dynamic>.from((json['publishing_preferences']) as Map),
        publishingWindows: ((json['publishing_windows']) as List<dynamic>).map((e) => e).toList(),
        readingLevel: (json['reading_level']) as String,
        researchExclusions: ((json['research_exclusions']) as List<dynamic>).map((e) => e).toList(),
        targetAudience: json['target_audience'] == null ? null : (json['target_audience']) as String,
        themePreference: (json['theme_preference']) as String,
        timezone: (json['timezone']) as String,
        topicScoreWeights: json['topic_score_weights'] == null ? null : Map<String, dynamic>.from((json['topic_score_weights']) as Map),
      );

  Map<String, dynamic> toJson() => {
        'created_at': createdAt,
        'default_length': defaultLength,
        'display_name': displayName,
        'email': email,
        'email_verified': emailVerified,
        'excluded_categories': excludedCategories,
        'excluded_days': excludedDays,
        'excluded_keywords': excludedKeywords,
        'id': id,
        'integration_settings': integrationSettings,
        'is_admin': isAdmin,
        'notification_preferences': notificationPreferences,
        'onboarding_state': onboardingState,
        'posting_frequency_per_week': postingFrequencyPerWeek,
        'preferred_tone': preferredTone,
        'professional_description': professionalDescription,
        'publishing_preferences': publishingPreferences,
        'publishing_windows': publishingWindows,
        'reading_level': readingLevel,
        'research_exclusions': researchExclusions,
        'target_audience': targetAudience,
        'theme_preference': themePreference,
        'timezone': timezone,
        'topic_score_weights': topicScoreWeights,
      };
}

class ValidationError {
  const ValidationError({this.ctx, this.input, required this.loc, required this.msg, required this.type_});

  final Map<String, dynamic>? ctx;
  final dynamic input;
  final List<dynamic> loc;
  final String msg;
  final String type_;

  factory ValidationError.fromJson(Map<String, dynamic> json) => ValidationError(
        ctx: json['ctx'] == null ? null : Map<String, dynamic>.from((json['ctx']) as Map),
        input: json['input'] == null ? null : json['input'],
        loc: ((json['loc']) as List<dynamic>).map((e) => e).toList(),
        msg: (json['msg']) as String,
        type_: (json['type']) as String,
      );

  Map<String, dynamic> toJson() => {
        'ctx': ctx,
        'input': input,
        'loc': loc,
        'msg': msg,
        'type': type_,
      };
}

class VerifyEmailIn {
  const VerifyEmailIn({this.client, required this.code, required this.email});

  final String? client;
  final String code;
  final String email;

  factory VerifyEmailIn.fromJson(Map<String, dynamic> json) => VerifyEmailIn(
        client: json['client'] == null ? null : (json['client']) as String,
        code: (json['code']) as String,
        email: (json['email']) as String,
      );

  Map<String, dynamic> toJson() => {
        'client': client,
        'code': code,
        'email': email,
      };
}
