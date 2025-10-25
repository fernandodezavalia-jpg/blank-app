import { useMemo } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { Box } from '@mui/material';
import LoginPage from './pages/LoginPage';
import AccountsPage from './pages/AccountsPage';
import { useAuth } from './services/authContext';
import AppLayout from './components/AppLayout';

const App = () => {
  const { isAuthenticated } = useAuth();

  const routes = useMemo(
    () => (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/accounts"
          element={
            isAuthenticated ? (
              <AppLayout>
                <AccountsPage />
              </AppLayout>
            ) : (
              <Navigate to="/login" replace />
            )
          }
        />
        <Route path="*" element={<Navigate to={isAuthenticated ? '/accounts' : '/login'} replace />} />
      </Routes>
    ),
    [isAuthenticated]
  );

  return <Box>{routes}</Box>;
};

export default App;
