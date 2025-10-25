export interface Account {
  id: number;
  code: string;
  name: string;
  type: 'ASSET' | 'LIABILITY' | 'EQUITY' | 'INCOME' | 'EXPENSE' | 'MEMORANDUM';
  parentId?: number | null;
  level: number;
  isActive: boolean;
  currency: string;
}
