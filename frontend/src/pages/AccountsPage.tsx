import { useEffect, useState } from 'react';
import {
  Card,
  CardContent,
  CircularProgress,
  Grid,
  TextField,
  Typography,
  Chip,
  Stack,
  Alert
} from '@mui/material';
import { fetchAccounts } from '../services/accountService';
import { Account } from '../types/account';

const AccountsPage = () => {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await fetchAccounts(search);
        setAccounts(data);
      } catch (err) {
        setError('No fue posible cargar el plan de cuentas');
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [search]);

  return (
    <Grid container spacing={3}>
      <Grid item xs={12} md={4}>
        <TextField
          label="Buscar cuenta"
          fullWidth
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </Grid>
      <Grid item xs={12}>
        {loading && (
          <Stack direction="row" justifyContent="center">
            <CircularProgress />
          </Stack>
        )}
        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}
        {!loading && !error && accounts.length === 0 && (
          <Alert severity="info">No se encontraron cuentas con el criterio indicado.</Alert>
        )}
        {!loading &&
          !error &&
          accounts.map((account) => (
            <Card key={account.id} sx={{ mb: 2 }}>
              <CardContent>
                <Typography variant="h6">
                  {account.code} - {account.name}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  Nivel {account.level} · Moneda {account.currency}
                </Typography>
                <Chip label={account.type} size="small" sx={{ mt: 1 }} />
              </CardContent>
            </Card>
          ))}
      </Grid>
    </Grid>
  );
};

export default AccountsPage;
