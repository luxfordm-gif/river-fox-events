import type { ReactNode } from "react";
import { SectionHeading } from "@/components/rfx/SectionHeading";

export type OccasionBlock = {
  title: string;
  body: ReactNode;
};

type OccasionBlocksProps = {
  sectionId?: string;
  headingId?: string;
  heading: ReactNode;
  blocks: OccasionBlock[];
};

/**
 * A heading and a grid of short text blocks, one per occasion (Milestones,
 * December 2026). Each title is the phrase people search for ("40th birthday
 * decorations", "baby shower decorations"), with a few lines of Laura's own
 * words under it. No photos: the page's tiles and strips carry those.
 *
 * Five blocks lay out as three across, then two wider ones, from desktop up;
 * two across on tablets; one on phones. Spacing and type are all tokens.
 */
const spanFor = (i: number, n: number) => {
  if (n !== 5) return "";
  if (i < 3) return "lg:col-span-2";
  // The fifth block sits alone on the last row on tablets, so it runs full width there.
  return i === 4 ? "md:col-span-2 lg:col-span-3" : "lg:col-span-3";
};

const OccasionBlocks = ({ sectionId, headingId = "occasions-heading", heading, blocks }: OccasionBlocksProps) => (
  <section id={sectionId} className="rfx-section white" aria-labelledby={headingId}>
    <div className="container-rfx">
      <div className="heading-to-content">
        <SectionHeading id={headingId}>{heading}</SectionHeading>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-6 cards-gap">
        {blocks.map((block, i) => (
          <article key={block.title} className={spanFor(i, blocks.length)}>
            <h3 className="t-h5 text-ink">{block.title}</h3>
            <p className="t-small text-ink-soft title-to-text">{block.body}</p>
          </article>
        ))}
      </div>
    </div>
  </section>
);

export default OccasionBlocks;
