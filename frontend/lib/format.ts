/** Formats a book's publication date as "Ny" (years since) for a competitor table, or "—". */
export function formatPubAge(publicationDate: string | null | undefined): string {
  if (!publicationDate) return "—";
  const published = new Date(publicationDate).getTime();
  if (Number.isNaN(published)) return "—";
  const years = Math.max(0, Math.round(((Date.now() - published) / 31557600000) * 10) / 10);
  return `${years}y`;
}
