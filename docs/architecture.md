# Arquitectura de la Plataforma Contable

```mermaid
flowchart LR
  subgraph Cliente
    UI[React + Material UI]
  end

  subgraph BFF[API Backend - Node.js/Express]
    AuthSvc[Autenticación y Tokens]
    AccountsSvc[Plan de Cuentas]
    Audit[Auditoría y Logs]
    PrismaLayer[Prisma ORM]
  end

  subgraph DB[(PostgreSQL)]
    Users[(Usuarios & Roles)]
    Accounts[(Plan de Cuentas)]
    Journal[(Asientos)]
    AuditLogs[(Auditoría)]
  end

  subgraph Infra[Infraestructura]
    DockerCompose[Docker Compose]
    Nginx[(Reverse Proxy opcional)]
    Monitoring[(Prometheus/Grafana futura)]
  end

  UI -->|HTTPS / JWT| AuthSvc
  UI -->|REST JSON| AccountsSvc
  AuthSvc --> PrismaLayer
  AccountsSvc --> PrismaLayer
  PrismaLayer --> DB
  AuthSvc --> Audit
  AccountsSvc --> Audit
  DockerCompose --> UI
  DockerCompose --> BFF
  DockerCompose --> DB
```

## Patrones Clave

- **Seguridad**: JWT + Refresh Tokens, roles (Admin, Contador, Operativo), middleware de autorización y trazabilidad.
- **Observabilidad**: Auditoría persistente en tabla `AuditLog`.
- **Escalabilidad**: Separación frontend/backend, contenedorización y preparación para despliegues orquestados.
- **Cumplimiento**: Validaciones de datos con Zod, seed inicial con roles y plan de cuentas estándar.
