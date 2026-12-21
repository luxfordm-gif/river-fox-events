import { useEffect, useState, type ReactNode } from "react";
import { SectionHeading } from "@/components/rfx/SectionHeading";
import { Viewer, type ViewerItem } from "@/components/rfx/PhotoViewer";

export type OccasionBlock = {
  /** Anchor name, e.g. "baby-showers". A link to `#baby-showers` opens that tab. */
  id: string;
  /** The searched phrase ("40th birthday decorations"), shown as the tab's h3. */
  title: string;
  /** A photo from the Our work gallery (one image, one alt). */
  photo: ViewerItem;
  body: ReactNode;
};

type OccasionBlocksProps = {
  sectionId?: string;
  headingId?: string;
  heading: ReactNode;
  blocks: OccasionBlock[];
};

/**
 * Occasion tabs (Milestones, rebuilt 2026-12-21 after the text-only version
 * was rejected). The occasions are a list on the left; the chosen one opens
 * with Laura's words and its real Our work photo fades in large on the right.
 * On phones the photo sits above the list. The list is also the page's
 * navigation to each occasion, and every title stays in the page for search.
 * Tapping the photo opens the shared full-screen viewer.
 */
const OccasionBlocks = ({ sectionId, headingId = "occasions-heading", heading, blocks }: OccasionBlocksProps) => {
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState<number | null>(null);
  const items = blocks.map((b) => ({ ...b.photo, title: b.title }));

  /* A link to #baby-showers (from anywhere on the page) opens that occasion. */
  useEffect(() => {
    const fromHash = () => {
      const i = blocks.findIndex((b) => `#${b.id}` === window.location.hash);
      if (i >= 0) setActive(i);
    };
    fromHash();
    window.addEventListener("hashchange", fromHash);
    return () => window.removeEventListener("hashchange", fromHash);
  }, [blocks]);

  return (
    <section id={sectionId} className="rfx-section white" aria-labelledby={headingId}>
      <div className="container-rfx">
        <div className="heading-to-content">
          <SectionHeading id={headingId} align="left">{heading}</SectionHeading>
        </div>
        <div className="occasion-tabs">
          <div className="occasion-stage">
            <div className="occasion-photo" data-track-photo={blocks[active].photo.source}>
              {blocks.map((b, i) => (
                <img
                  key={b.id}
                  src={b.photo.src}
                  srcSet={b.photo.srcSet}
                  sizes="(min-width: 1024px) 560px, 100vw"
                  alt={b.photo.alt}
                  loading={i === 0 ? "eager" : "lazy"}
                  decoding="async"
                  aria-hidden={i !== active}
                  className={i === active ? "is-on" : undefined}
                  style={b.photo.position ? { objectPosition: b.photo.position } : undefined}
                />
              ))}
              <button type="button" className="absolute inset-0" aria-label={`View larger: ${blocks[active].title}`} onClick={() => setOpen(active)} />
            </div>
          </div>
          <div className="occasion-list">
            {blocks.map((b, i) => (
              <div key={b.id} id={b.id} className="occasion-tab" data-active={i === active ? "true" : "false"}>
                <h3 className="t-h5">
                  <button type="button" aria-expanded={i === active} aria-controls={`${b.id}-body`} onClick={() => setActive(i)} className="occasion-tab__btn">
                    {b.title}
                  </button>
                </h3>
                <p id={`${b.id}-body`} className="occasion-body t-small text-ink-soft title-to-text">
                  {b.body}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
      {open !== null && <Viewer items={items} index={open} onIndex={setOpen} onClose={() => setOpen(null)} />}
    </section>
  );
};

export default OccasionBlocks;
