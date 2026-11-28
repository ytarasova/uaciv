export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

/**
 * A web address from data that may become a link or a frame's address: a URL object for an absolute http(s) address,
 * else null. `javascript:`, `data:`, relative and malformed addresses never pass.
 */
export function parseSafeUrl(raw) {
  const trimmed = String(raw || "").trim();
  if (!trimmed) return null;
  let u;
  try {
    u = new URL(trimmed);
  } catch {
    return null;
  }
  if (u.protocol !== "https:" && u.protocol !== "http:") return null;
  return u;
}
