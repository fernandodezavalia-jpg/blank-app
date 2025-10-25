import { z } from 'zod';

export const accountCreateSchema = z.object({
  code: z.string().min(2).max(20),
  name: z.string().min(3).max(100),
  type: z.enum(['ASSET', 'LIABILITY', 'EQUITY', 'INCOME', 'EXPENSE', 'MEMORANDUM']),
  parentId: z.number().int().positive().optional(),
  isActive: z.boolean().optional(),
  currency: z.string().length(3).optional()
});

export const accountUpdateSchema = accountCreateSchema.partial().extend({
  id: z.number().int().positive()
});
