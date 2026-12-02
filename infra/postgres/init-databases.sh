#!/bin/bash
# Crea una base de datos por servicio (cada servicio es dueño de la suya).
# En AWS cada una puede ser su propia instancia de RDS.
set -e
for db in datasets training models; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<SQL
SELECT 'CREATE DATABASE $db' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$db')\gexec
SQL
done
