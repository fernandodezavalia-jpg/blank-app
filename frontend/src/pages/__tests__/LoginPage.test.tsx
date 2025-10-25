import type { ReactNode } from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';
import LoginPage from '../LoginPage';

const loginMock = vi.fn().mockResolvedValue(undefined);

vi.mock('../../services/authContext', () => ({
  AuthProvider: ({ children }: { children: ReactNode }) => <>{children}</>,
  useAuth: () => ({
    login: loginMock,
    logout: vi.fn(),
    user: null,
    isAuthenticated: false
  })
}));

describe('LoginPage', () => {
  beforeEach(() => {
    loginMock.mockClear();
  });

  it('envía credenciales al autenticarse', () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );

    const emailInput = screen.getByLabelText(/correo/i);
    fireEvent.change(emailInput, { target: { value: 'user@empresa.com' } });

    const passwordInput = screen.getByLabelText(/contraseña/i);
    fireEvent.change(passwordInput, { target: { value: 'Clave123!' } });

    const submitButton = screen.getByRole('button', { name: /ingresar/i });
    fireEvent.click(submitButton);

    expect(loginMock).toHaveBeenCalledWith('user@empresa.com', 'Clave123!');
  });
});
