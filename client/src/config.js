// Base URL of the Flask API. Set VITE_API_BASE_URL in client/.env to change it.
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5000').replace(
  /\/$/,
  '',
);
