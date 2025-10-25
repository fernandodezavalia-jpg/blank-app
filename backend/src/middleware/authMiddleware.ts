import { Request, Response, NextFunction } from 'express';
import prisma from '../prismaClient';
import { verifyAccessToken } from '../utils/jwt';
import { logger } from '../config/logger';

export interface AuthenticatedRequest extends Request {
  user?: {
    id: number;
    role: string;
    fullName: string;
  };
}

export const authenticate = async (
  req: AuthenticatedRequest,
  res: Response,
  next: NextFunction
): Promise<void> => {
  const header = req.headers.authorization;
  if (!header) {
    res.status(401).json({ message: 'Token requerido' });
    return;
  }
  const token = header.replace('Bearer ', '');
  try {
    const payload = verifyAccessToken(token);
    const user = await prisma.user.findUnique({
      where: { id: Number(payload.sub) },
      include: { role: true }
    });
    if (!user) {
      res.status(401).json({ message: 'Usuario no encontrado' });
      return;
    }
    req.user = { id: user.id, role: user.role.name, fullName: user.fullName };
    next();
  } catch (error) {
    logger.warn({ err: error }, 'Token inválido');
    res.status(401).json({ message: 'Token inválido' });
  }
};

export const authorize = (roles: string[]) => {
  return (req: AuthenticatedRequest, res: Response, next: NextFunction): void => {
    if (!req.user || !roles.includes(req.user.role)) {
      res.status(403).json({ message: 'Permisos insuficientes' });
      return;
    }
    next();
  };
};
