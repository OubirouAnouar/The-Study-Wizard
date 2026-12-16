const BASE = `${(import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')}/api/v1`;
const TOKEN_KEY = 'sw_token';

let token = localStorage.getItem(TOKEN_KEY);
let onUnauthorized = () => {};

export const getToken = () => token;
export function setToken(value) {
  token = value;
  if (value) localStorage.setItem(TOKEN_KEY, value);
  else localStorage.removeItem(TOKEN_KEY);
}
export const setUnauthorizedHandler = (fn) => {
  onUnauthorized = fn;
};

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

// Gateway errors look like { error: { code, message, request_id } }.
// Pydantic validation errors look like { detail: [...] }.
async function readError(res) {
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* body is not JSON */
  }
  if (data?.error?.message) return new ApiError(res.status, data.error.code, data.error.message);
  if (Array.isArray(data?.detail)) {
    return new ApiError(res.status, 'INVALID', data.detail.map((d) => d.msg).join(', '));
  }
  if (typeof data?.detail === 'string') return new ApiError(res.status, 'HTTP_ERROR', data.detail);
  return new ApiError(res.status, 'HTTP_ERROR', `Unexpected error (HTTP ${res.status}).`);
}

async function send(path, { method = 'GET', body, form } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload;
  if (form) {
    payload = form;
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(`${BASE}${path}`, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, 'NETWORK', 'Cannot reach the server. Check that the gateway is running on port 8000.');
  }
  if (!res.ok) {
    const err = await readError(res);
    if (res.status === 401 && token && path !== '/auth/login') onUnauthorized();
    throw err;
  }
  return res;
}

const json = async (path, opts) => {
  const res = await send(path, opts);
  return res.status === 204 ? null : res.json();
};

const pdfForm = (file) => {
  const fd = new FormData();
  fd.append('file', file);
  return fd;
};

const docsApi = (base) => ({
  list: async () => (await json(base)).items,
  upload: (file) => json(base, { method: 'POST', form: pdfForm(file) }),
  remove: (id) => json(`${base}/${id}`, { method: 'DELETE' }),
});

export const api = {
  register: (name, email, password) => json('/auth/register', { method: 'POST', body: { name, email, password } }),
  login: async (email, password) => {
    const res = await json('/auth/login', { method: 'POST', body: { email, password } });
    setToken(res.access_token);
    return res;
  },
  me: () => json('/auth/me'),
  university: docsApi('/university/documents'),
  mine: docsApi('/me/documents'),
  retryDocument: (id) => json(`/documents/${id}/retry`, { method: 'POST' }),
  conversations: {
    list: async () => (await json('/conversations')).items,
    create: (title) => json('/conversations', { method: 'POST', body: { title } }),
    remove: (id) => json(`/conversations/${id}`, { method: 'DELETE' }),
    messages: async (id) => (await json(`/conversations/${id}/messages`)).items,
    ask: (id, question, scope, documentId) =>
      json(`/conversations/${id}/messages`, { method: 'POST', body: { question, scope, ...(documentId ? { document_ids: [documentId] } : {}) } }),
  },
};

// The PDF route needs the JWT, so fetch it as a blob and open it at the cited page.
export async function openDocument(documentId, page) {
  const win = window.open('', '_blank');
  if (!win) throw new ApiError(0, 'POPUP', 'Your browser blocked the new tab. Allow pop-ups and try again.');
  try {
    const res = await send(`/documents/${documentId}/file`);
    const url = URL.createObjectURL(await res.blob());
    win.location.href = `${url}#page=${page}`;
  } catch (err) {
    win.close();
    throw err;
  }
}
