import { Request, Response } from 'express';
import { auditTrail } from '../../middleware/auditMiddleware';
import { AuthenticatedRequest } from '../../middleware/authMiddleware';
import {
  createAccount,
  deleteAccount,
  getAccountById,
  listAccounts,
  updateAccount
} from './account.service';
import { accountCreateSchema, accountUpdateSchema } from './account.validator';

export const getAccounts = async (req: Request, res: Response): Promise<void> => {
  const { search, type, isActive } = req.query;
  const accounts = await listAccounts({
    search: search?.toString(),
    type: type?.toString(),
    isActive: typeof isActive === 'string' ? isActive === 'true' : undefined
  });
  res.json(accounts);
};

export const createAccountHandler = async (req: AuthenticatedRequest, res: Response): Promise<void> => {
  const parsed = accountCreateSchema.safeParse(req.body);
  if (!parsed.success) {
    res.status(400).json({ errors: parsed.error.flatten().fieldErrors });
    return;
  }
  const account = await createAccount(parsed.data);
  res.status(201).json(account);
};

export const updateAccountHandler = async (req: AuthenticatedRequest, res: Response): Promise<void> => {
  const parsed = accountUpdateSchema.safeParse({ ...req.body, id: Number(req.params.id) });
  if (!parsed.success) {
    res.status(400).json({ errors: parsed.error.flatten().fieldErrors });
    return;
  }
  const { id, ...payload } = parsed.data;
  const account = await updateAccount(id, payload);
  res.json(account);
};

export const deleteAccountHandler = async (req: AuthenticatedRequest, res: Response): Promise<void> => {
  try {
    await deleteAccount(Number(req.params.id));
    res.status(204).send();
  } catch (error) {
    res.status(400).json({ message: (error as Error).message });
  }
};

export const getAccountHandler = async (req: Request, res: Response): Promise<void> => {
  const account = await getAccountById(Number(req.params.id));
  if (!account) {
    res.status(404).json({ message: 'Cuenta no encontrada' });
    return;
  }
  res.json(account);
};

export const withAccountAudit = {
  create: auditTrail('Account', 'CREATE'),
  update: auditTrail('Account', 'UPDATE'),
  delete: auditTrail('Account', 'DELETE')
};
