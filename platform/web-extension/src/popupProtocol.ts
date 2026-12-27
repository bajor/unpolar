/**
 * Typed Popup <-> Background IPC messages and rendered view-model types (Task 039).
 * Holds zero domain policy; all status values and revisions originate from native `GetSiteStatus`.
 */

import type {
  ConsentStatus,
  EffectiveStateRevision,
  ModelReadiness,
  RevisionConflictReason,
  SafariAccessState,
  SiteStatus,
} from "@unpolar/shared-contracts";

export interface PopupRenderedSite {
  readonly siteId: string;
  readonly name: string;
  readonly reads: readonly string[];
  readonly isCurrentTab: boolean;
  readonly status: SiteStatus;
  readonly statusText: string;
  readonly activeQuestions: number;
  readonly isNew: boolean;
  readonly safariAccess: SafariAccessState;
  readonly needsSafariGuidance: boolean;
}

export type CurrentPageState = "supported" | "unsupported" | "unknown";

export interface PopupStatePayload {
  readonly catalogEmpty: boolean;
  readonly currentSiteId: string | null;
  readonly currentPageState: CurrentPageState;
  readonly effectiveRevision: EffectiveStateRevision;
  readonly consentStatus: ConsentStatus;
  readonly globalFilteringEnabled: boolean;
  readonly modelReadiness: ModelReadiness;
  readonly sites: readonly PopupRenderedSite[];
  readonly newSiteIds: readonly string[];
  readonly safariAccessGuidance: string;
}

export type PopupRequest =
  | {
      readonly type: "PopupGetState";
      readonly requestId: string;
      readonly tabId?: number | undefined;
      readonly tabUrl?: string | undefined;
    }
  | {
      readonly type: "PopupSetSiteFiltering";
      readonly requestId: string;
      readonly siteId: string;
      readonly enabled: boolean;
      readonly expectedRevision: number;
      readonly tabId?: number | undefined;
      readonly tabUrl?: string | undefined;
    }
  | {
      readonly type: "PopupSetFiltering";
      readonly requestId: string;
      readonly enabled: boolean;
      readonly expectedRevision: number;
      readonly tabId?: number | undefined;
      readonly tabUrl?: string | undefined;
    }
  | {
      readonly type: "PopupMarkSeen";
      readonly requestId: string;
      readonly siteIds: readonly string[];
    };

export type PopupStateReply =
  | {
      readonly type: "PopupStateReply";
      readonly ok: true;
      readonly requestId: string;
      readonly state: PopupStatePayload;
    }
  | {
      readonly type: "PopupStateReply";
      readonly ok: false;
      readonly requestId: string;
      readonly errorCode: string;
    };

export type PopupCommandReply =
  | {
      readonly type: "PopupCommandReply";
      readonly ok: true;
      readonly requestId: string;
      readonly committed: boolean;
      readonly committedRevision: number;
      readonly conflictReason: RevisionConflictReason | null;
      readonly conflictMessage: string | null;
      readonly state: PopupStatePayload | null;
    }
  | {
      readonly type: "PopupCommandReply";
      readonly ok: false;
      readonly requestId: string;
      readonly errorCode: string;
    };

export type PopupMarkSeenReply =
  | {
      readonly type: "PopupMarkSeenReply";
      readonly ok: true;
      readonly requestId: string;
      readonly markedSiteIds: readonly string[];
    }
  | {
      readonly type: "PopupMarkSeenReply";
      readonly ok: false;
      readonly requestId: string;
      readonly errorCode: string;
    };

export type PopupResponse = PopupStateReply | PopupCommandReply | PopupMarkSeenReply;

function isOptionalTabFields(rec: Readonly<Record<string, unknown>>): boolean {
  const tabId = rec["tabId"];
  const tabUrl = rec["tabUrl"];
  return (
    (tabId === undefined || (typeof tabId === "number" && Number.isSafeInteger(tabId))) &&
    (tabUrl === undefined || typeof tabUrl === "string")
  );
}

function isNonNegativeInt(v: unknown): boolean {
  return typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
}

/** Narrow an unknown runtime message to a validated `PopupRequest`. */
export function isPopupRequest(raw: unknown): raw is PopupRequest {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) return false;
  const rec = raw as Readonly<Record<string, unknown>>;
  if (typeof rec["requestId"] !== "string" || rec["requestId"].length === 0) return false;
  switch (rec["type"]) {
    case "PopupGetState":
      return isOptionalTabFields(rec);
    case "PopupSetSiteFiltering":
      return (
        typeof rec["siteId"] === "string" &&
        rec["siteId"].length > 0 &&
        typeof rec["enabled"] === "boolean" &&
        isNonNegativeInt(rec["expectedRevision"]) &&
        isOptionalTabFields(rec)
      );
    case "PopupSetFiltering":
      return (
        typeof rec["enabled"] === "boolean" &&
        isNonNegativeInt(rec["expectedRevision"]) &&
        isOptionalTabFields(rec)
      );
    case "PopupMarkSeen":
      return (
        Array.isArray(rec["siteIds"]) && rec["siteIds"].every((item) => typeof item === "string")
      );
    default:
      return false;
  }
}
