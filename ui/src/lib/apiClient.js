import axios from 'axios';

/**
 * Enterprise API Client wrapper utilizing Axios.
 * All requests through this client are automatically rooted at `/api/proxy/`.
 * 
 * Usage from within an agent feature (e.g., Client Analyzer):
 * 
 * import { createAgentClient } from '@/lib/apiClient';
 * const api = createAgentClient('agent-client-analyzer');
 * api.get('/tickets'); -> Automatically sends to /api/proxy/tickets with X-Agent-Name inserted.
 */

const baseClient = axios.create({
  baseURL: '',
  timeout: 100000,
  headers: {
    'Content-Type': 'application/json',
  }
});

const AUTH_USERNAME_STORAGE_KEY = 'auth_username';

function getStoredUsername() {
  if (typeof window === 'undefined') return '';
  return (
    window.sessionStorage.getItem(AUTH_USERNAME_STORAGE_KEY) ||
    window.localStorage.getItem(AUTH_USERNAME_STORAGE_KEY) ||
    ''
  );
}

// We can add global response interceptors here (e.g., for handling 401s globally)
baseClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      console.error("Authentication expired or unauthorized. Need to log in again.");
      // Could trigger a global auth event here
    }
    return Promise.reject(error);
  }
);

/**
 * Creates an agent-specific Axios instance.
 * @param {string} agentName - The targeted agent container (e.g., 'agent-client-analyzer')
 * @returns {import('axios').AxiosInstance}
 */
export const createAgentClient = (agentName) => {
  if (!agentName) {
    throw new Error("createAgentClient requires a valid agentName argument");
  }

  // Clone base client defaults and ensure all agent requests flow through /api/proxy.
  const agentClient = axios.create({
    ...baseClient.defaults,
    headers: {
      ...baseClient.defaults.headers,
    },
  });

  agentClient.interceptors.request.use((config) => {
    const currentUrl = typeof config.url === 'string' ? config.url : '';
    const isAbsoluteUrl = /^https?:\/\//i.test(currentUrl);
    const isAlreadyProxyPath = currentUrl.startsWith('/api/proxy') || currentUrl.startsWith('api/proxy');

    if (!isAbsoluteUrl && !isAlreadyProxyPath) {
      const normalizedPath = currentUrl.startsWith('/') ? currentUrl : `/${currentUrl}`;
      config.url = `/api/proxy${normalizedPath}`;
    }

    config.headers = config.headers || {};
    config.headers['X-Agent-Name'] = agentName;
    const username = getStoredUsername();
    if (username && !config.headers['X-User-Name']) {
      config.headers['X-User-Name'] = username;
    }
    return config;
  });

  // Re-attach interceptors to the new instance
  agentClient.interceptors.response.use(
    baseClient.interceptors.response.handlers[0].fulfilled,
    baseClient.interceptors.response.handlers[0].rejected
  );

  return agentClient;
};

export default baseClient;
