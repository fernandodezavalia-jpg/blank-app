import prisma from '../src/prismaClient';
import {
  createAccount,
  deleteAccount,
  listAccounts,
  seedDefaultChartOfAccounts
} from '../src/modules/accounts/account.service';

jest.mock('../src/prismaClient', () => ({
  __esModule: true,
  default: require('./__mocks__/prismaClient').default
}));

const mockedPrisma = prisma as any;

describe('AccountService', () => {
  beforeEach(() => {
    Object.values(mockedPrisma).forEach((section: any) => {
      if (typeof section === 'object') {
        Object.values(section).forEach((fn: any) => {
          if (typeof fn === 'function' && 'mockReset' in fn) {
            fn.mockReset();
          }
        });
      }
    });
  });

  it('lista cuentas con filtros', async () => {
    mockedPrisma.account.findMany.mockResolvedValue([]);
    await listAccounts({ search: 'Caja', type: 'ASSET' });
    expect(mockedPrisma.account.findMany).toHaveBeenCalledWith(
      expect.objectContaining({
        where: expect.objectContaining({ type: 'ASSET' })
      })
    );
  });

  it('crea cuenta calculando nivel', async () => {
    mockedPrisma.account.findUnique.mockResolvedValue({ id: 1, level: 1 });
    mockedPrisma.account.create.mockResolvedValue({ id: 2, level: 2 });
    const account = await createAccount({
      code: '1.1',
      name: 'Caja',
      type: 'ASSET',
      parentId: 1
    });
    expect(account.level).toBe(2);
  });

  it('impide eliminar cuenta con hijas', async () => {
    mockedPrisma.account.findMany.mockResolvedValue([{ id: 2 }]);
    await expect(deleteAccount(1)).rejects.toThrow('No se puede eliminar una cuenta con subcuentas activas');
  });

  it('realiza seed del plan de cuentas', async () => {
    mockedPrisma.account.findUnique.mockResolvedValue(null);
    mockedPrisma.account.upsert.mockResolvedValue({});
    await seedDefaultChartOfAccounts();
    expect(mockedPrisma.account.upsert).toHaveBeenCalled();
  });
});
