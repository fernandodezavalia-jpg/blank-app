import { z } from 'zod';

export const loginSchema = z.object({
  email: z.string().email({ message: 'Correo inválido' }),
  password: z.string().min(8, { message: 'Contraseña mínima de 8 caracteres' })
});

export const refreshSchema = z.object({
  refreshToken: z.string().min(10)
});
