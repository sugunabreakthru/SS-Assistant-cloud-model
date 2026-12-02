/**
 * Resolve API base URL for both local development and port-forwarded/tunnel access.
 * Defaults to same-origin relative URLs ("") so Vite's /api proxy forwards requests
 * to FastAPI without requiring a second public tunnel or exposing localhost:8000.
 */
export const API_BASE_URL = import.meta.env.VITE_API_URL || "";

