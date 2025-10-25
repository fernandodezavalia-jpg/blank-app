import { Request, Response } from 'express';
import { authenticateUser, refreshTokens, revokeRefreshToken } from './auth.service';
import { loginSchema, refreshSchema } from './auth.validator';
import { logger } from '../../config/logger';
import prisma from '../../prismaClient';

export const login = async (req: Request, res: Response): Promise<void> => {
  const parsed = loginSchema.safeParse(req.body);
  if (!parsed.success) {
    res.status(400).json({ errors: parsed.error.flatten().fieldErrors });
    return;
  }
  try {
    const result = await authenticateUser(parsed.data);
    await prisma.auditLog.create({
      data: {
        entity: 'Auth',
        entityId: String(result.user.id),
        action: 'LOGIN',
        userId: result.user.id,
        metadata: { ip: req.ip }
      }
    });
    res.json(result);
  } catch (error) {
    logger.warn({ err: error }, 'Error de autenticación');
    res.status(401).json({ message: 'Credenciales inválidas' });
  }
};

export const refresh = async (req: Request, res: Response): Promise<void> => {
  const parsed = refreshSchema.safeParse(req.body);
  if (!parsed.success) {
    res.status(400).json({ errors: parsed.error.flatten().fieldErrors });
    return;
  }
  try {
    const tokens = await refreshTokens(parsed.data.refreshToken);
    res.json(tokens);
  } catch (error) {
    logger.warn({ err: error }, 'Error refrescando token');
    res.status(401).json({ message: 'Refresh token inválido' });
  }
};

export const logout = async (req: Request, res: Response): Promise<void> => {
  const parsed = refreshSchema.safeParse(req.body);
  if (!parsed.success) {
    res.status(400).json({ errors: parsed.error.flatten().fieldErrors });
    return;
  }
  await revokeRefreshToken(parsed.data.refreshToken);
  res.status(204).send();
};
