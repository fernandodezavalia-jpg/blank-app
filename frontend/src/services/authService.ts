import axios from 'axios';
import { AuthUser } from '../types/auth';

const baseURL = typeof __API_URL__ !== 'undefined' ? __API_URL__ : import.meta.env.VITE_API_URL;

const api = axios.create({
  baseURL: baseURL || 'http://localhost:4000'
});

export interface TokenPair {
  accessToken: string;
  refreshToken: string;
  expiresIn: string;
}

export interface AuthResponse {
  tokens: TokenPair;
  user: AuthUser;
}

export const loginRequest = async (email: string, password: string): Promise<AuthResponse> => {
  const { data } = await api.post<AuthResponse>('/api/auth/login', { email, password });
  api.defaults.headers.common.Authorization = `Bearer ${data.tokens.accessToken}`;
  return data;
};

export const refreshTokens = async (refreshToken: string): Promise<TokenPair> => {
  const { data } = await api.post<TokenPair>('/api/auth/refresh', { refreshToken });
  api.defaults.headers.common.Authorization = `Bearer ${data.accessToken}`;
  return data;
};

export const setAccessToken = (token: string) => {
  api.defaults.headers.common.Authorization = `Bearer ${token}`;
};

export default api;
