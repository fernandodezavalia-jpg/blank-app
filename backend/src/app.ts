import express from 'express';
import cors from 'cors';
import helmet from 'helmet';
import morgan from 'morgan';
import authRoutes from './modules/auth/auth.routes';
import accountRoutes from './modules/accounts/account.routes';
import { logger } from './config/logger';
import { seedDefaultUsers } from './modules/auth/auth.service';
import { seedDefaultChartOfAccounts } from './modules/accounts/account.service';

const app = express();

app.use(express.json());
app.use(cors());
app.use(helmet());
app.use(morgan('combined'));

app.get('/health', (_req, res) => {
  res.json({ status: 'ok' });
});

app.use('/api/auth', authRoutes);
app.use('/api/accounts', accountRoutes);

export const bootstrap = async () => {
  await seedDefaultUsers();
  await seedDefaultChartOfAccounts();
  logger.info('Seed inicial completado');
};

export default app;
