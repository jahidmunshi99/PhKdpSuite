export function ComingSoon({ title, blurb }: { title: string; blurb: string }) {
  return (
    <>
      <div>
        <div className="font-display font-extrabold text-[28px]">{title}</div>
        <div className="text-sub text-sm mt-0.5">{blurb}</div>
      </div>
      <div className="bg-panel border border-dashed border-line rounded-xl px-6 py-10 text-center flex flex-col items-center gap-2">
        <div className="text-sm font-semibold text-sub">Not built yet</div>
        <div className="text-sub text-sm max-w-md">
          The design for this screen is on the approved Studio Grid canvas (see docs/ui-ux-design.md) —
          it just hasn&apos;t been wired up to the backend as a real page yet. Keyword Research is the
          first one built; this one is next.
        </div>
      </div>
    </>
  );
}
