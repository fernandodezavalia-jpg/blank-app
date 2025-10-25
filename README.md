# Plataforma Contable Empresarial

Arquitectura modular para la gestión contable, fiscal y de tesorería preparada para auditorías y trazabilidad completa.

## 📐 Diagrama de Arquitectura

El diagrama se encuentra en [`docs/architecture.md`](docs/architecture.md) e ilustra la separación Frontend/Backend, la capa de auditoría y la integración con PostgreSQL mediante Prisma.

## 📁 Estructura de Carpetas

```
├── backend
│   ├── package.json
│   ├── prisma
│   │   └── schema.prisma
│   ├── src
│   │   ├── app.ts
│   │   ├── config
│   │   ├── docs
│   │   │   └── openapi.yaml
│   │   ├── middleware
│   │   ├── modules
│   │   │   ├── accounts
│   │   │   └── auth
│   │   └── prismaClient.ts
│   └── tests
├── frontend
│   ├── package.json
│   ├── src
│   │   ├── components
│   │   ├── pages
│   │   ├── services
│   │   └── types
├── infra
│   ├── db
│   │   └── init.sql
│   └── docker
│       ├── docker-compose.yml
│       ├── node.Dockerfile
│       └── react.Dockerfile
└── docs
    └── architecture.md
```

## 🚀 Puesta en Marcha con Docker

1. **Configurar variables de entorno (opcional)**
   - Copiar `.env.example` (si se crea) o definir variables al ejecutar `docker-compose`.
2. **Levantar el stack**
   ```bash
   cd infra/docker
   docker compose up --build
   ```
3. **Servicios disponibles**
   - Backend: `http://localhost:4000`
   - Frontend: `http://localhost:5173`
   - Base de datos PostgreSQL: `localhost:5432`

El backend ejecuta automáticamente las semillas iniciales (roles, usuario Admin, plan de cuentas base) al iniciar.

## 🧩 Módulos Iniciales

### Autenticación
- Login con email/contraseña (bcrypt, JWT y refresh tokens).
- Roles: Admin, Contador, Operativo.
- Auditoría de eventos de login y logout.

### Plan de Cuentas
- CRUD protegido por roles.
- Validaciones con Zod.
- Auditoría automática de operaciones.
- Seed de plan de cuentas estándar.

## 📜 Scripts NPM

### Backend
- `npm run dev --prefix backend`: servidor Express con recarga.
- `npm run build --prefix backend`: compilación TypeScript.
- `npm run test --prefix backend`: pruebas unitarias (Jest).
- `npm run migrate --prefix backend`: aplicar migraciones Prisma.

### Frontend
- `npm run dev --prefix frontend`: Vite + React.
- `npm run build --prefix frontend`: build de producción.
- `npm run test --prefix frontend`: pruebas unitarias (Vitest + React Testing Library).

## 🧪 Pruebas

- **Backend**: pruebas unitarias de los servicios de autenticación y plan de cuentas con mocks de Prisma y bcrypt.
- **Frontend**: pruebas de interacción de la pantalla de login.

## 🔐 Seguridad y Cumplimiento

- Hash de contraseñas con `bcryptjs`.
- JWT + Refresh tokens almacenados en tabla dedicada.
- Auditoría persistente de operaciones (`AuditLog`).
- Semillas iniciales para asegurar la existencia de roles y cuentas base.

## 📄 Documentación API

Swagger/OpenAPI disponible en [`backend/src/docs/openapi.yaml`](backend/src/docs/openapi.yaml). Puede exponerse a través de herramientas como `swagger-ui-express` o API Gateway.

## 📈 Escalabilidad & Gobernanza de Datos

- Prisma como ORM tipado permite migraciones controladas y versionadas.
- Docker Compose facilita replicar entornos y escalar servicios de forma independiente.
- Log de auditoría configurable vía variable `AUDIT_RETENTION_DAYS` para políticas de retención.
- Base preparada para extender módulos (facturación, cuentas por cobrar/pagar, tesorería, reportes IFRS/NIIF, etc.).

## 📦 Despliegue Manual (sin Docker)

1. **Base de datos**: crear base PostgreSQL y ejecutar `infra/db/init.sql`.
2. **Backend**:
   ```bash
   cd backend
   npm install
   npx prisma migrate deploy
   npm run dev
   ```
3. **Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
4. Configurar `VITE_API_URL` apuntando al backend (`http://localhost:4000`).

## ✅ Próximos Pasos Recomendados

- Añadir CI/CD (GitHub Actions) con lint + tests + prisma migrations.
- Extender módulos de facturación, cuentas por cobrar/pagar y cash flow.
- Instrumentar monitoreo (Prometheus/Grafana) y logging estructurado centralizado.
- Implementar políticas de retención y anonimización para RGPD/LPDP.
