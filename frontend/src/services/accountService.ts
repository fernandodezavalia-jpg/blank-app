import api from './authService';
import { Account } from '../types/account';

export const fetchAccounts = async (search?: string): Promise<Account[]> => {
  const { data } = await api.get<Account[]>('/api/accounts', {
    params: { search }
  });
  return data;
};
