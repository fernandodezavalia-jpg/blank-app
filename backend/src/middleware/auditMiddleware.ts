import { NextFunction, Response } from 'express';
import prisma from '../prismaClient';
import { AuthenticatedRequest } from './authMiddleware';

export const auditTrail = (entity: string, action: string) => {
  return async (req: AuthenticatedRequest, res: Response, next: NextFunction): Promise<void> => {
    res.on('finish', async () => {
      const metadata = {
        method: req.method,
        path: req.originalUrl,
        statusCode: res.statusCode,
        body: req.body,
        params: req.params
      };

      await prisma.auditLog.create({
        data: {
          entity,
          entityId: req.params.id ?? '-',
          action: `${action}:${res.statusCode}`,
          userId: req.user?.id,
          metadata
        }
      });
    });
    next();
  };
};
