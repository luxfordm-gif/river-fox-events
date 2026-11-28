import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { useLocation } from "react-router-dom";
import "@/styles/christmas.css";
import { christmasOn } from "@/lib/announcementBar";
import { trackEvent } from "@/lib/track";

import pine160 from "@/assets/christmas/pine-branch-fairy-lights-frosted-cone-160.webp";
import pine320 from "@/assets/christmas/pine-branch-fairy-lights-frosted-cone-320.webp";
import pine480 from "@/assets/christmas/pine-branch-fairy-lights-frosted-cone-480.webp";
import imgGeorgian from "@/assets/christmas/instagram/georgian-door-gold-champagne-garland.webp";
import imgPilates from "@/assets/christmas/instagram/pink-pilates-studio-garland-blush-red-baubles.webp";
import imgNavy from "@/assets/christmas/instagram/navy-door-jewel-bauble-arch-wreath.webp";
import imgReigate from "@/assets/christmas/instagram/reigate-restaurant-red-gold-garland-blue-doors.webp";
// MOCK-UP (Matt, 2026-11-24): a stand-in loop made from the Worplesdon porch
// photos. Swap in a short cut of Laura's Worplesdon time-lapse (2:3, 576x864,
// no sound, under 1MB) with the same file name pattern.
import promoVideo from "@/assets/christmas/video/worplesdon-porch-garland-standin-2x3.mp4";
import promoPoster from "@/assets/christmas/video/worplesdon-porch-garland-poster-2x3.webp";

const PAGE = "/christmas-door-garlands/";
/** Closing hides the card for the rest of the visit (this browser tab). */
const DISMISS_KEY = "rfx-xmas-promo-closed";
/** The old "closed for good" flag, cleared so everyone sees the card again. */
const OLD_DISMISS_KEY = "rfx-xmas-promo-dismissed";
/** Pages the card never shows on: the Christmas pages themselves. */
const XMAS_PAGES = ["/christmas-door-garlands", "/commercial-christmas-decorations"];
const DESKTOP = "(min-width: 768px)";

/** Which version a visitor saw, for the promo_* events: the video card or the phone photo bar. */
const variant = () => (window.matchMedia(DESKTOP).matches ? "video_card" : "photo_bar");

/* Phone bar only. Decorative: the card's link carries the meaning, so these alts stay empty. */
const DECK = [imgGeorgian, imgPilates, imgNavy, imgReigate];


/**
 * Floating "Christmas door garlands" card, pinned bottom-right (a slim bar
 * along the bottom on phones).
 *
 * MOCK-UP (Matt, 2026-11-24): on desktop, a card filled by a looping video
 * of a garland going up, the words over the video (like the Black Friday
 * card Matt shared). Phones keep the bar as it was (Matt, 2026-11-24): a
 * small deck of doorway photos that shuffles, on deep pine green with a lit
 * spruce branch on the right edge.
 *
 * On every page except the two Christmas pages (Matt, 2026-11-28; it was
 * home only). Shows about a second after the first page loads, once the
 * cookie banner (which uses the same corner) has been answered, then stays
 * as you move between pages. Closing it hides it for the rest of the visit
 * (sessionStorage), not for good (Matt, 2026-11-28). Not while the home
 * Christmas video hero is on screen (Matt, 2026-11-10). Uses the Christmas edition's colours by
 * carrying the .rfx-xmas class.
 */
const ChristmasPromo = () => {
  const { pathname } = useLocation();
  const onXmasPage = XMAS_PAGES.some((p) => pathname.startsWith(p));
  const [ready, setReady] = useState(false);
  const [closed, setClosed] = useState(true);
  const [heroInView, setHeroInView] = useState(false);
  const [front, setFront] = useState(0);
  const videoRef = useRef<HTMLVideoElement>(null);
  const show = ready && !closed && !onXmasPage && !heroInView;

  // Once per visit: has it been closed in this tab? Then appear about a
  // second after load, or, if the cookie banner (same corner) is still
  // waiting for an answer, as soon as it has been answered.
  useEffect(() => {
    // Gone with the rest of the Christmas campaign (3 January 2027).
    if (!christmasOn()) return;
    try {
      localStorage.removeItem(OLD_DISMISS_KEY);
      if (sessionStorage.getItem(DISMISS_KEY)) return;
    } catch {
      /* storage blocked: still fine to show */
    }
    setClosed(false);
    const consentAnswered = () => {
      try {
        const c = localStorage.getItem("rfx-consent");
        return c === "granted" || c === "denied";
      } catch {
        return true;
      }
    };
    let t = 0;
    const tryShow = () => {
      if (consentAnswered()) setReady(true);
      else t = window.setTimeout(tryShow, 600);
    };
    t = window.setTimeout(tryShow, 1100);
    return () => window.clearTimeout(t);
  }, []);

  // While the home page's Christmas video hero is on screen the card would
  // only repeat it, so it waits until the hero has scrolled away. Looked up
  // on every page change, since the card stays mounted across pages.
  useEffect(() => {
    setHeroInView(false);
    let io: IntersectionObserver | null = null;
    let raf = 0;
    const watch = (tries: number) => {
      const hero = document.getElementById("christmas-hero");
      if (hero) {
        setHeroInView(true);
        io = new IntersectionObserver(([e]) => setHeroInView(e.isIntersecting));
        io.observe(hero);
      } else if (tries > 0 && pathname === "/") {
        // the home page's code may still be arriving
        raf = window.requestAnimationFrame(() => watch(tries - 1));
      }
    };
    watch(120);
    return () => {
      window.cancelAnimationFrame(raf);
      io?.disconnect();
    };
  }, [pathname]);

  // Counted once per page view, so clicks can be read against views.
  useEffect(() => {
    if (show) trackEvent("promo_view", { location: "promo", variant: variant() });
  }, [show, pathname]);

  // The video only downloads and plays once the card is on screen, and stays
  // on its poster (the finished door) with reduced motion.
  useEffect(() => {
    const v = videoRef.current;
    if (!v) return;
    if (!show) {
      v.pause();
      return;
    }
    // Desktop only: phones show the photo deck and never fetch the video.
    if (!window.matchMedia(DESKTOP).matches) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    v.play().catch(() => {
      /* autoplay refused: the poster stays, which is fine */
    });
  }, [show]);

  // Phone bar: every few seconds the front photo slides out and tucks in at the back.
  useEffect(() => {
    if (!show) return;
    if (window.matchMedia(DESKTOP).matches) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const t = window.setInterval(() => setFront((f) => (f + 1) % DECK.length), 3200);
    return () => window.clearInterval(t);
  }, [show]);

  const onPromoClick = () =>
    trackEvent("promo_click", { location: "promo", variant: variant(), transport_type: "beacon" });

  const dismiss = () => {
    trackEvent("promo_close", { location: "promo", variant: variant() });
    setClosed(true);
    try {
      sessionStorage.setItem(DISMISS_KEY, "1");
    } catch {
      /* not remembered, that's all */
    }
  };

  return (
    <aside
      className={`rfx-xmas xmas-promo${show ? " is-shown" : ""}`}
      aria-label="Christmas door garlands"
      aria-hidden={show ? undefined : true}
    >
      <button type="button" className="xmas-promo__close" onClick={dismiss} aria-label="Close" tabIndex={show ? 0 : -1}>
        <X size={16} strokeWidth={1.8} />
      </button>

      {/* Phone bar: decorative branch, clipped by the card's rounded corners. */}
      <span className="xmas-promo__pine" aria-hidden="true">
        <img
          src={pine320}
          srcSet={`${pine160} 160w, ${pine320} 320w, ${pine480} 480w`}
          sizes="150px"
          alt=""
          width={320}
          height={428}
          loading="lazy"
          decoding="async"
        />
      </span>
      <div className="xmas-promo__deck" aria-hidden="true">
        {DECK.map((src, i) => {
          const pos = (i - front + DECK.length) % DECK.length; // 0 = front
          return (
            <img
              key={src}
              src={src}
              alt=""
              className="xmas-promo__card"
              data-pos={pos}
              width={560}
              height={700}
              loading="lazy"
              fetchPriority="low"
              decoding="async"
            />
          );
        })}
      </div>

      {/* Desktop card: the video fills it. Decorative: the link carries the meaning. */}
      <div className="xmas-promo__media" aria-hidden="true">
        <video
          ref={videoRef}
          src={promoVideo}
          poster={promoPoster}
          muted
          loop
          playsInline
          preload="none"
          width={576}
          height={864}
        />
      </div>

      {/* Desktop card: centred, with a solid button. */}
      <div className="xmas-promo__body hidden md:flex">
        <p className="t-overline text-ink-soft">Now booking</p>
        <h2 className="xmas-promo__title xmas-promo__title--card t-h5">
          <span className="xmas-promo__line">Get your Christmas</span>
          <br />
          <em className="t-accent">garlands.</em>
        </h2>
        {/* Opens the top of the Christmas page, not its form (Matt, 2026-11-08). */}
        <a href={PAGE} className="btn-solid-rf accent xmas-promo__cta" tabIndex={show ? 0 : -1} onClick={onPromoClick}>
          Find out more <span>→</span>
        </a>
      </div>

      {/* Phone bar: lighter, a text link instead of a chunky button (Matt,
          2026-11-04). */}
      <div className="xmas-promo__body md:hidden">
        <h2 className="xmas-promo__title t-h5">A little Christmas magic.</h2>
        <a href={PAGE} className="btn-link-rf xmas-promo__link" tabIndex={show ? 0 : -1} onClick={onPromoClick}>
          Explore garlands <span className="arr">→</span>
        </a>
      </div>
    </aside>
  );
};

export default ChristmasPromo;
