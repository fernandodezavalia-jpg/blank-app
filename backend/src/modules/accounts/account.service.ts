import prisma from '../../prismaClient';

export interface AccountFilter {
  search?: string;
  type?: string;
  isActive?: boolean;
}

type SeedAccount = {
  code: string;
  name: string;
  type: string;
  level: number;
  parentCode?: string;
};

export const listAccounts = async (filter: AccountFilter = {}) => {
  const { search, type, isActive } = filter;
  return prisma.account.findMany({
    where: {
      ...(search
        ? {
            OR: [
              { name: { contains: search, mode: 'insensitive' } },
              { code: { contains: search, mode: 'insensitive' } }
            ]
          }
        : {}),
      ...(type ? { type } : {}),
      ...(typeof isActive === 'boolean' ? { isActive } : {})
    },
    include: {
      parent: { select: { id: true, name: true, code: true } },
      children: { select: { id: true, name: true, code: true } }
    },
    orderBy: [{ code: 'asc' }]
  });
};

export const createAccount = async (data: {
  code: string;
  name: string;
  type: string;
  parentId?: number;
  isActive?: boolean;
  currency?: string;
}) => {
  const parent = data.parentId
    ? await prisma.account.findUnique({ where: { id: data.parentId } })
    : null;
  const level = parent ? parent.level + 1 : 1;
  return prisma.account.create({
    data: {
      ...data,
      level
    }
  });
};

export const updateAccount = async (
  id: number,
  data: Partial<{ name: string; isActive: boolean; currency: string }>
) => {
  return prisma.account.update({
    where: { id },
    data
  });
};

export const deleteAccount = async (id: number) => {
  const children = await prisma.account.findMany({ where: { parentId: id } });
  if (children.length > 0) {
    throw new Error('No se puede eliminar una cuenta con subcuentas activas');
  }
  return prisma.account.delete({ where: { id } });
};

export const getAccountById = async (id: number) => {
  return prisma.account.findUnique({
    where: { id },
    include: {
      parent: true,
      children: true
    }
  });
};

export const seedDefaultChartOfAccounts = async (): Promise<void> => {
  const defaultAccounts: SeedAccount[] = [
    { code: '1', name: 'ACTIVO', type: 'ASSET', level: 1 },
    { code: '1.1', name: 'Disponibilidades', type: 'ASSET', level: 2, parentCode: '1' },
    { code: '1.1.1', name: 'Caja', type: 'ASSET', level: 3, parentCode: '1.1' },
    { code: '2', name: 'PASIVO', type: 'LIABILITY', level: 1 },
    { code: '3', name: 'PATRIMONIO NETO', type: 'EQUITY', level: 1 },
    { code: '4', name: 'INGRESOS', type: 'INCOME', level: 1 },
    { code: '5', name: 'GASTOS', type: 'EXPENSE', level: 1 }
  ];

  for (const account of defaultAccounts) {
    const parent = account.parentCode
      ? await prisma.account.findUnique({ where: { code: account.parentCode } })
      : null;
    await prisma.account.upsert({
      where: { code: account.code },
      create: {
        code: account.code,
        name: account.name,
        type: account.type as any,
        level: parent ? parent.level + 1 : account.level,
        parentId: parent?.id
      },
      update: {
        name: account.name,
        type: account.type as any
      }
    });
  }
};
