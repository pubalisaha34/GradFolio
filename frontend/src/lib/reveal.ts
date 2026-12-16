/**
 * Call after picking an item on a list-and-details page.
 *
 * - Phones and tablets (below 1024px) show the list and the details as two
 *   separate screens, so the details screen starts at the top of the page.
 * - Between 1024px and 1280px the details are stacked under the list, so they
 *   are scrolled into view.
 * - On wide screens the details are already beside the list and nothing moves.
 */
export function revealDetail(elementId: string) {
  if (typeof window === "undefined") return;
  if (window.matchMedia("(max-width: 1023.98px)").matches) {
    window.scrollTo({ top: 0 });
    return;
  }
  if (!window.matchMedia("(max-width: 1279.98px)").matches) return;
  // Wait a moment so the newly selected details have rendered before scrolling to them.
  window.setTimeout(() => {
    document.getElementById(elementId)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 60);
}
