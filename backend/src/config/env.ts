import dotenv from 'dotenv';

dotenv.config();

export interface AppConfig {
  port: number;
  jwt: {
    accessTokenSecret: string;
    refreshTokenSecret: string;
    accessTokenExpiresIn: string;
    refreshTokenExpiresIn: string;
  };
  databaseUrl: string;
  auditRetentionDays: number;
}

const parseNumber = (value: string | undefined, fallback: number): number => {
  if (!value) return fallback;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
};

export const config: AppConfig = {
  port: parseNumber(process.env.PORT, 4000),
  jwt: {
    accessTokenSecret: process.env.JWT_ACCESS_SECRET || 'change-me-access',
    refreshTokenSecret: process.env.JWT_REFRESH_SECRET || 'change-me-refresh',
    accessTokenExpiresIn: process.env.JWT_ACCESS_EXP || '15m',
    refreshTokenExpiresIn: process.env.JWT_REFRESH_EXP || '7d'
  },
  databaseUrl: process.env.DATABASE_URL || 'postgresql://postgres:postgres@db:5432/erp',
  auditRetentionDays: parseNumber(process.env.AUDIT_RETENTION_DAYS, 365)
};
