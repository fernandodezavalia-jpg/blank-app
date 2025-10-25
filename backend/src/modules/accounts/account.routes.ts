import { Router } from 'express';
import { authenticate, authorize } from '../../middleware/authMiddleware';
import {
  createAccountHandler,
  deleteAccountHandler,
  getAccountHandler,
  getAccounts,
  updateAccountHandler,
  withAccountAudit
} from './account.controller';

const router = Router();

router.get('/', authenticate, authorize(['Admin', 'Contador', 'Operativo']), getAccounts);
router.post(
  '/',
  authenticate,
  authorize(['Admin', 'Contador']),
  withAccountAudit.create,
  createAccountHandler
);
router.get('/:id', authenticate, authorize(['Admin', 'Contador', 'Operativo']), getAccountHandler);
router.put(
  '/:id',
  authenticate,
  authorize(['Admin', 'Contador']),
  withAccountAudit.update,
  updateAccountHandler
);
router.delete(
  '/:id',
  authenticate,
  authorize(['Admin']),
  withAccountAudit.delete,
  deleteAccountHandler
);

export default router;
