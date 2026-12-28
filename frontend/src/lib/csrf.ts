export function getCsrfToken(): string {
  if (typeof document === "undefined") return "";
  const m = document.cookie.match(/(^| )csrftoken=([^;]+)/);
  return m ? decodeURIComponent(m[2]) : "";
}
