import { config } from './config/env';
import { logger } from './config/logger';
import app, { bootstrap } from './app';

const start = async () => {
  try {
    await bootstrap();
    app.listen(config.port, () => {
      logger.info(`Servidor escuchando en puerto ${config.port}`);
    });
  } catch (error) {
    logger.error({ err: error }, 'No se pudo iniciar la aplicación');
    process.exit(1);
  }
};

start();
