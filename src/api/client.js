import axios from 'axios';

export const API_BASE = 'http://localhost:8000';

export const client = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
  timeout: 30000,
});
