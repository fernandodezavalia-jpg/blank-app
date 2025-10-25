import bcrypt from 'bcryptjs';
import prisma from '../src/prismaClient';
import { authenticateUser, refreshTokens } from '../src/modules/auth/auth.service';

jest.mock('../src/prismaClient', () => ({
  __esModule: true,
  default: require('./__mocks__/prismaClient').default
}));
jest.mock('bcryptjs');

const mockedPrisma = prisma as any;
const mockedBcrypt = bcrypt as jest.Mocked<typeof bcrypt>;

describe('AuthService', () => {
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
    mockedBcrypt.compare.mockReset();
  });

  it('autentica usuario y genera tokens', async () => {
    mockedBcrypt.compare.mockResolvedValue(true);
    mockedPrisma.user.findUnique.mockResolvedValue({
      id: 1,
      email: 'admin@empresa.com',
      passwordHash: 'hash',
      fullName: 'Admin',
      role: { name: 'Admin' }
    });
    mockedPrisma.refreshToken.create.mockResolvedValue({});

    const { tokens, user } = await authenticateUser({
      email: 'admin@empresa.com',
      password: 'Admin123!'
    });

    expect(tokens.accessToken).toBeDefined();
    expect(tokens.refreshToken).toBeDefined();
    expect(user.role).toBe('Admin');
  });

  it('rechaza refresh tokens inválidos', async () => {
    mockedPrisma.refreshToken.findUnique.mockResolvedValue({
      token: 'old',
      expiresAt: new Date(Date.now() - 1000)
    });

    await expect(refreshTokens('old')).rejects.toThrow('Refresh token inválido');
  });
});
