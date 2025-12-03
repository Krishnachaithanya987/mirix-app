import axios from 'axios';

// --- THIS FILE IS A REFERENCE ---
// We are using the preload.js (window.mirixApi) instead.
// This is how you would do it in a standard web-app.
// ---------------------------------

const apiClient = axios.create({
  baseURL: 'http://127.0.0.1:8000/api/v1',
  headers: {
    'Content-Type': 'application/json',
  },
});

export const sendChat = (messageContent) => {
  return apiClient.post('/chat', { content: messageContent });
};

export const queryMemory = (query) => {
  return apiClient.post('/query-memory', { query: query });
};
