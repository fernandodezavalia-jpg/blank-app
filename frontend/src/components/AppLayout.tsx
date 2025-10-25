import { AppBar, Box, Button, Toolbar, Typography } from '@mui/material';
import { useAuth } from '../services/authContext';

const AppLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();

  return (
    <Box sx={{ minHeight: '100vh', bgcolor: 'grey.100' }}>
      <AppBar position="static">
        <Toolbar sx={{ display: 'flex', justifyContent: 'space-between' }}>
          <Typography variant="h6">Control Contable</Typography>
          <Box display="flex" alignItems="center" gap={2}>
            <Typography variant="body2">{user?.fullName}</Typography>
            <Button color="inherit" onClick={logout} data-testid="logout-button">
              Salir
            </Button>
          </Box>
        </Toolbar>
      </AppBar>
      <Box component="main" sx={{ p: 4 }}>{children}</Box>
    </Box>
  );
};

export default AppLayout;
