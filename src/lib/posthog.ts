/**
 * PostHog: session recordings, heatmaps and the same events GA4 gets
 * (Matt, 2026-12-21).
 *
 * It sits behind the same cookie banner as everything else: nothing loads,
 * stores or records until the visitor clicks Agree (hasConsent), and the
 * PostHog code is a separate download that only comes after that.
 *
 *  - Live site only. Previews and local builds never record.
 *  - Skips devices marked internal with ?rf_internal=1 (same flag as GA4).
 *  - Every form field is masked in recordings: what a visitor types is never
 *    recorded, same promise as the GA4 events in track.ts.
 *  - Our events (trackEvent in track.ts) are also sent here, so funnels such
 *    as form_start to generate_lead can be built in PostHog.
 *
 * The project token is public by design (it is only able to send data in).
 * It belongs to the River Fox PostHog project, NOT the Elf post one: they are
 * kept apart on purpose.
 */

import type { PostHog } from "posthog-js";
import { LIVE_HOST, hasConsent } from "./track";

/** River Fox project token (PostHog > Project settings). Placeholder until the
 *  River Fox project exists: while it is empty, PostHog never starts. */
export const POSTHOG_KEY = "";
/** The EU cloud, where Matt's PostHog account lives. */
export const POSTHOG_HOST = "https://eu.i.posthog.com";
export const POSTHOG_UI_HOST = "https://eu.posthog.com";

let loading: Promise<PostHog | null> | null = null;

/** Not the live site, a device marked internal, or no token yet. */
function shouldRun(): boolean {
  if (typeof window === "undefined" || !POSTHOG_KEY) return false;
  if (window.location.hostname !== LIVE_HOST) return false;
  try {
    if (localStorage.getItem("rf_internal") === "1") return false;
  } catch {
    // localStorage blocked: carry on, the consent check below fails anyway.
  }
  return hasConsent();
}

/** Start PostHog if the visitor has agreed. Safe to call any number of times:
 *  the code is fetched once. Resolves to null when it isn't allowed to run. */
export function startPostHog(): Promise<PostHog | null> {
  if (!shouldRun()) return Promise.resolve(null);
  if (loading) return loading;
  loading = import("posthog-js").then(({ default: posthog }) => {
    posthog.init(POSTHOG_KEY, {
      api_host: POSTHOG_HOST,
      ui_host: POSTHOG_UI_HOST,
      // Anonymous visitors: no person profile is built for them.
      person_profiles: "identified_only",
      // Pages are a single-page app, so count route changes as page views.
      capture_pageview: "history_change",
      capture_pageleave: true,
      // Heatmaps and click maps.
      enable_heatmaps: true,
      session_recording: {
        // Never record what is typed or picked in any field.
        maskAllInputs: true,
      },
    });
    // Tells River Fox visits apart if the project is ever shared.
    posthog.register({ site: LIVE_HOST });
    return posthog;
  });
  return loading;
}

/** Send one event to PostHog, if it is running. Called by trackEvent, which
 *  has already checked consent. Never throws. */
export function captureEvent(name: string, params: Record<string, unknown>): void {
  if (!loading) return;
  loading.then((ph) => ph?.capture(name, params)).catch(() => {});
}
