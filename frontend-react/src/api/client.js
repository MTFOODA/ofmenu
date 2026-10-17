/**
 * src/api/client.js
 * ---------------------------------------------------------------------------
 * Central API client — a 1:1 React port of the legacy js/api.js behaviour.
 *
 * All data flows: React → Flask API → PostgreSQL → Flask API → React.
 * No application state is stored in localStorage/sessionStorage; auth is the
 * Flask session cookie (HTTP-only), sent automatically with credentials:'include'.
 *
 * Requests use a RELATIVE '/api' base so they are always same-origin
 * (Vite dev server proxies them to Flask :5000; in production Flask can serve
 * the built assets itself).
 */

export const API_BASE = '/api';

const STATUS_MESSAGES = {
  400: 'Invalid request.',
  401: 'Invalid username or password.',
  403: 'Account is disabled or unauthorized.',
  404: 'API endpoint not found.',
  405: 'API method not allowed.',
  500: 'Server error. Please check the backend logs.'
};

function looksLikeApiResponse(data) {
  // Flask jsonify always returns an object. Different endpoints legitimately
  // use different top-level keys (ok / error / admins / stats / restaurants /
  // users / orders / ...). Only reject non-objects (null / arrays / primitives).
  return data !== null && typeof data === 'object' && !Array.isArray(data);
}

export async function apiRequest(path, options = {}) {
  const config = {
    method: options.method || 'GET',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {})
    }
  };
  if (options.body !== undefined) {
    config.body = JSON.stringify(options.body);
  }

  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, config);
  } catch (networkError) {
    const error = new Error(
      'Cannot connect to the server. Please check your connection and try again.'
    );
    error.isNetworkError = true;
    error.cause = networkError;
    throw error;
  }

  let data = null;
  let nonJsonBody = false;
  try {
    data = await response.json();
  } catch {
    nonJsonBody = true; // e.g. a non-API HTML response
    data = {};
  }

  if (!response.ok || nonJsonBody || !looksLikeApiResponse(data)) {
    const error = new Error(
      data.error || data.message || STATUS_MESSAGES[response.status] || 'Request failed'
    );
    error.status = response.status;
    error.data = data;
    throw error;
  }

  return data;
}

/** Multipart file upload (FormData) for menu item images. */
export async function apiUpload(path, formData) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: 'POST',
      credentials: 'include',
      body: formData
    });
  } catch (networkError) {
    const error = new Error(
      'Cannot connect to the server. Please check your connection and try again.'
    );
    error.isNetworkError = true;
    error.cause = networkError;
    throw error;
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = { error: 'Unexpected server response.' };
  }
  if (!response.ok || !data || typeof data !== 'object') {
    throw new Error(data.error || 'Upload failed');
  }
  return data;
}
