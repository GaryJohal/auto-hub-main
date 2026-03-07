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
  baseURL: '/api/proxy',
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  }
});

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

  // We clone the base client and inject the X-Agent-Name header
  const agentClient = axios.create({
    ...baseClient.defaults,
    headers: {
      ...baseClient.defaults.headers,
      common: {
        ...baseClient.defaults.headers?.common,
        'X-Agent-Name': agentName
      }
    }
  });

  // Re-attach interceptors to the new instance
  agentClient.interceptors.response.use(
    baseClient.interceptors.response.handlers[0].fulfilled,
    baseClient.interceptors.response.handlers[0].rejected
  );

  return agentClient;
};

export default baseClient;
