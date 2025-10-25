import bcrypt from 'bcryptjs';
import { add } from 'date-fns';
import prisma from '../../prismaClient';
import { config } from '../../config/env';
import { generateAccessToken, generateRefreshToken, verifyRefreshToken } from '../../utils/jwt';

const HASH_ROUNDS = 12;

export interface Credentials {
  email: string;
  password: string;
}

export interface TokenPair {
  accessToken: string;
  refreshToken: string;
  expiresIn: string;
}

export interface UserProfile {
  id: number;
  email: string;
  fullName: string;
  role: string;
}

export const authenticateUser = async ({ email, password }: Credentials): Promise<{
  tokens: TokenPair;
  user: UserProfile;
}> => {
  const user = await prisma.user.findUnique({
    where: { email },
    include: { role: true }
  });
  if (!user) {
    throw new Error('Credenciales inválidas');
  }
  const isValid = await bcrypt.compare(password, user.passwordHash);
  if (!isValid) {
    throw new Error('Credenciales inválidas');
  }
  const payload = { sub: String(user.id), role: user.role.name, fullName: user.fullName };
  const accessToken = generateAccessToken(payload);
  const refreshToken = generateRefreshToken(payload);
  const refreshExpiry = add(new Date(), { days: 7 });
  await prisma.refreshToken.create({
    data: {
      token: refreshToken,
      userId: user.id,
      expiresAt: refreshExpiry
    }
  });
  return {
    tokens: {
      accessToken,
      refreshToken,
      expiresIn: config.jwt.accessTokenExpiresIn
    },
    user: {
      id: user.id,
      email: user.email,
      fullName: user.fullName,
      role: user.role.name
    }
  };
};

export const refreshTokens = async (token: string): Promise<TokenPair> => {
  const stored = await prisma.refreshToken.findUnique({ where: { token } });
  if (!stored || stored.expiresAt < new Date()) {
    throw new Error('Refresh token inválido');
  }
  const payload = verifyRefreshToken(token);
  const user = await prisma.user.findUnique({
    where: { id: Number(payload.sub) },
    include: { role: true }
  });
  if (!user) {
    throw new Error('Usuario no encontrado');
  }
  const newPayload = { sub: String(user.id), role: user.role.name, fullName: user.fullName };
  const accessToken = generateAccessToken(newPayload);
  const refreshToken = generateRefreshToken(newPayload);
  const refreshExpiry = add(new Date(), { days: 7 });

  await prisma.$transaction([
    prisma.refreshToken.delete({ where: { token } }),
    prisma.refreshToken.create({
      data: {
        token: refreshToken,
        userId: user.id,
        expiresAt: refreshExpiry
      }
    })
  ]);

  return {
    accessToken,
    refreshToken,
    expiresIn: config.jwt.accessTokenExpiresIn
  };
};

export const revokeRefreshToken = async (token: string): Promise<void> => {
  await prisma.refreshToken.deleteMany({ where: { token } });
};

export const seedDefaultUsers = async (): Promise<void> => {
  const roles = [
    { name: 'Admin', description: 'Administrador del sistema' },
    { name: 'Contador', description: 'Profesional contable' },
    { name: 'Operativo', description: 'Operador de carga' }
  ];
  for (const role of roles) {
    await prisma.role.upsert({
      where: { name: role.name },
      create: role,
      update: role
    });
  }

  const adminRole = await prisma.role.findUnique({ where: { name: 'Admin' } });
  if (!adminRole) return;

  const existingAdmin = await prisma.user.findFirst({ where: { email: 'admin@empresa.com' } });
  if (!existingAdmin) {
    const passwordHash = await bcrypt.hash('Admin123!', HASH_ROUNDS);
    await prisma.user.create({
      data: {
        email: 'admin@empresa.com',
        passwordHash,
        fullName: 'Administrador General',
        roleId: adminRole.id
      }
    });
  }
};
