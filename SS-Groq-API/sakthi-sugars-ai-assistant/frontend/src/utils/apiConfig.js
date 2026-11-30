/**
 * Resolve API base URL for both local development and port-forwarded/tunnel access.
 * Defaults to same-origin relative URLs ("") so Vite/Netlify /api proxy forwards requests
 * to FastAPI without requiring a second public tunnel or exposing localhost:8000.
 */
export const API_BASE_URL = import.meta.env.VITE_API_URL || "";

// Global fetch interceptor: ensures all outgoing API calls include ngrok-skip-browser-warning
// to prevent ngrok from serving the HTML interstitial warning page on GET requests.
if (typeof window !== "undefined" && window.fetch) {
  const originalFetch = window.fetch;
  window.fetch = function (input, init = {}) {
    const updatedInit = { ...init };
    if (!updatedInit.headers) {
      updatedInit.headers = { "ngrok-skip-browser-warning": "1" };
    } else if (updatedInit.headers instanceof Headers) {
      if (!updatedInit.headers.has("ngrok-skip-browser-warning")) {
        updatedInit.headers.set("ngrok-skip-browser-warning", "1");
      }
    } else if (Array.isArray(updatedInit.headers)) {
      updatedInit.headers = [...updatedInit.headers, ["ngrok-skip-browser-warning", "1"]];
    } else if (typeof updatedInit.headers === "object") {
      updatedInit.headers = {
        ...updatedInit.headers,
        "ngrok-skip-browser-warning": "1",
      };
    }
    return originalFetch(input, updatedInit);
  };
}
