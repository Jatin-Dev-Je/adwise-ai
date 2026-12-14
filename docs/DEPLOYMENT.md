# Local deployment

The Windows PowerShell startup instructions are in the [README](../README.md).
The API and browser app listen on loopback ports 8000 and 3000. Open SQLite
data from the application and keep `runtime/` outside version control.

A local Docker Compose setup is provided. In an environment with Docker
available, run `docker compose up --build`. Database files use a named volume.
Docker execution has not been validated on this machine.

For a new PostgreSQL database, install the API requirements, set
`ADWISE_DATABASE_URL` on the server, and from `apps/api` use
`python -m alembic upgrade head`. The application creates local SQLite tables
during startup. Apply migrations before starting a new managed PostgreSQL
instance. Commercial hosting requires the security prerequisites in
[Security](SECURITY.md); no deployment has been configured.
